"""SmartCampus AI agent — LangGraph orchestration.

    perceive ──► plan ──► one tool node ──► compose ──► END

* perceive : language detection (FR / Derja / Arabizi / code-switching), intent, profile slots
             (rules + optional LLM), merged into the conversation memory.
* plan     : chooses the next action dynamically (ask a question, explain via RAG, compare,
             recommend, run the pre-registration / appointment flows, or hand over to a human).
* tools    : ask_profile, recommend, rag_answer, list_programs, compare, prereg, qcm_info,
             appointment, escalate, smalltalk.
* compose  : assembles the answer in the user's language (LLM rewrite when available).

The DB session is passed through ``config["configurable"]["db"]``.
"""

import copy
import re
import time
from typing import Any, TypedDict

from langchain_core.runnables import RunnableConfig
from langgraph.graph import END, StateGraph
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.agent.tools import (
    CYCLE_OF_CONCEPT,
    best_sentences,
    fee_line,
    salient_coverage,
    official_fee,
    program_line,
    published_programs,
    resolve_programs,
)
from app.ai import llm
from app.ai.nlu import analyze, merge_nlu
from app.ai.text import basic_normalize
from app.ai.orientation import INTEREST_LABELS, recommend, score_program
from app.ai.rag import search
from app.ai.responses import FACT_LABELS, SUBJECT_LABELS, lang_key, suggestions, t
from app.core.config import settings
from app.core.errors import AppError
from app.core.security import create_access_token, create_login_link
from app.models.catalog import Institution, Program
from app.models.users import Conversation, Interview, PreRegistration, Recommendation, User, VisitorSession
from app.services.workflow import (
    available_slots,
    book_slot,
    create_pre_registration,
    get_or_create_candidate,
    open_human_task,
)

RAG_MIN_SCORE = 0.22
PEDAGOGY_LABELS = {"pratique": "pratique, par projets", "theorique": "théorique et intensive", "equilibre": "équilibrée"}
_EMAIL_RE = re.compile(r"^[\w.+-]+@[\w-]+\.[\w.-]+$")


class AgentState(TypedDict, total=False):
    message: str
    conversation_id: int
    user_id: int | None
    memory: dict
    language: str
    code_switching: bool
    intent: str
    concepts: list[str]
    slots: dict
    new_facts: dict
    used_llm: bool
    action: str
    draft: list[str]
    context: str
    sources: list[dict]
    cards: list[dict]
    suggestions: list[str]
    ui: dict
    path: list[str]
    reply: str


def _db(config: RunnableConfig) -> Session:
    return config["configurable"]["db"]


def _profile(state: AgentState) -> dict:
    return state["memory"].setdefault("profile", {})


# ---------------------------------------------------------------------------
# perceive
# ---------------------------------------------------------------------------
_BARE_NUMBER = re.compile(r"(?<![^\W\d_])(\d{1,2}(?:[.,]\d{1,2})?)(?![^\W\d_])")
_DECLINE = re.compile(r"ma na3r|man3rach|ma na3rach|ma3raftech|je (ne )?sais pas|aucune idee|pas encore|mazelt|ma3andich|ما نعرفش|مانعرفش|مازلت|i don'?t know|not yet")
_FOLLOW_UP = re.compile(r"^(w|wel|w el|we|et|et pour|et la|et le|et en|and|what about|و|وال|وفي)\b|^(w|و)\S")

# Subjects whose grade is asked, by bac section.
GRADE_SUBJECTS = {
    "MATH": ["math", "physique", "info"],
    "SCIENCES": ["math", "physique", "sciences"],
    "INFO": ["math", "info"],
    "TECHNIQUE": ["math", "physique", "technique"],
    "ECO": ["eco", "math"],
    "LETTRES": ["francais", "anglais"],
}


def perceive(state: AgentState, config: RunnableConfig) -> AgentState:
    text = state["message"]
    nlu = analyze(text)
    llm_out = llm.llm_nlu(text) if llm.llm_enabled() else None
    used_llm = bool(llm_out)
    language, intent, slots = merge_nlu(nlu, llm_out)

    memory = state["memory"]
    slots = dict(slots)
    # A bare answer is read in the light of the question the agent just asked ("16" after "how much in maths?").
    last_q = memory.pop("last_question", None)
    numbers = [float(n.replace(",", ".")) for n in _BARE_NUMBER.findall(text)]
    numbers = [n for n in numbers if 0 <= n <= 20]
    if last_q == "grades" and numbers and "grades" not in slots:
        subjects = [x for x in memory.get("grade_subjects", []) if x not in (memory.get("profile", {}).get("grades") or {})]
        slots["grades"] = dict(zip(subjects, numbers))
        if len(numbers) > len(subjects) and "average" not in slots:
            slots["average"] = numbers[len(subjects)]
        intent = "profile_info"
    elif last_q == "average" and numbers and "average" not in slots:
        slots["average"] = numbers[0]
        intent = "profile_info"
    elif last_q and slots and intent in ("other", "affirm", "deny"):
        intent = "profile_info"
    # Grades matter for the orientation: if the candidate answered something else, ask once more (never more).
    if last_q == "grades" and "grades" not in slots and not memory.get("grades_retry") and not _DECLINE.search(basic_normalize(text)):
        memory["grades_retry"] = True
        if "grades" in memory.get("asked", []):
            memory["asked"].remove("grades")
    # Follow-up question ("w el prepa ?", "et pour la licence ?") keeps the topic of the previous question.
    if intent in ("other", "ask_program_info") and memory.get("last_topic") and _FOLLOW_UP.match(basic_normalize(text)):
        intent = memory["last_topic"]
    if intent in ("ask_fees", "ask_admission", "ask_careers"):
        memory["last_topic"] = intent
    elif intent not in ("other", "ask_program_info"):
        memory.pop("last_topic", None)

    # Short or language-neutral replies ("1", a name, an e-mail) keep the conversation language.
    if nlu.language_confidence < 0.45 and memory.get("languages"):
        language = memory["languages"][-1]
    profile = memory.setdefault("profile", {})
    new_facts: dict = {}
    for key, value in slots.items():
        if key in ("email", "phone"):
            continue
        if key == "grades":
            merged = {**(profile.get("grades") or {}), **value}
            if merged != profile.get("grades"):
                new_facts["grades"] = value
                profile["grades"] = merged
            continue
        if key in ("interests", "dislikes", "considered", "constraints"):
            merged = list(dict.fromkeys((profile.get(key) or []) + value))
            if key == "interests":
                merged = [i for i in merged if i not in set(slots.get("dislikes") or [])]
            if merged != profile.get(key):
                new_facts[key] = [v for v in value if v not in (profile.get(key) or [])]
                profile[key] = merged
        elif profile.get(key) != value:
            profile[key] = value
            new_facts[key] = value
    if "dislikes" in profile and "interests" in profile:
        profile["interests"] = [i for i in profile["interests"] if i not in profile["dislikes"]]
    # A lycéen hesitating between prépa and licence is at bac level even if not stated.
    if "level" not in profile and set(profile.get("considered") or []) & {"prepa", "licence"}:
        profile["level"] = "BAC"

    langs = memory.setdefault("languages", [])
    langs.append(language)
    memory["languages"] = langs[-20:]
    return {
        "language": language, "code_switching": nlu.code_switching, "intent": intent, "concepts": nlu.concepts,
        "slots": slots, "new_facts": new_facts, "used_llm": used_llm, "path": ["perceive"], "draft": [],
        "sources": [], "cards": [], "suggestions": [], "ui": {},
    }


# ---------------------------------------------------------------------------
# plan
# ---------------------------------------------------------------------------
def _profile_ready(profile: dict, asked: list[str]) -> bool:
    """Recommend only with a real picture of the candidate. A bac student must have given (or declined)
    the bac section, grades in the key subjects and the overall average before any recommendation;
    after enough questions we stop interrogating and recommend with what we have."""
    level = profile.get("level")
    if level in (None, "BAC", "BAC_OBTAINED"):
        needed = ["level", "interests", "bac_section", "grades", "average"]
        known = [k for k in needed if profile.get(k) or k in asked]
        has_preference = bool(profile.get("pedagogy") or profile.get("career_goal") or "pedagogy" in asked)
        return (len(known) == len(needed) and has_preference) or len(asked) >= 7
    if not profile.get("interests"):
        return len(asked) >= 5
    has_preference = bool(profile.get("pedagogy") or profile.get("career_goal"))
    return has_preference or len(asked) >= 3


def plan(state: AgentState, config: RunnableConfig) -> AgentState:
    memory, intent, text = state["memory"], state["intent"], state["message"]
    pending = memory.get("pending")
    is_question = "?" in text or intent in ("ask_fees", "ask_admission", "ask_careers", "ask_programs")

    if intent == "human":
        action = "escalate"
    elif pending and not (is_question and pending.get("step") not in ("email", "phone", "full_name")):
        action = "appointment" if pending["flow"] == "appointment" else "prereg"
    elif intent == "preregister" or (intent == "affirm" and memory.get("offer") == "prereg"):
        action = "prereg"
    elif intent == "appointment":
        action = "appointment"
    elif intent == "qcm":
        action = "qcm_info"
    elif intent == "compare":
        action = "compare"
    elif intent == "ask_programs":
        action = "list_programs"
    elif intent in ("ask_fees", "ask_admission", "ask_careers", "ask_program_info", "other"):
        action = "rag_answer" if (state["concepts"] or len(text.split()) > 3) else "smalltalk"
    elif intent in ("orientation", "profile_info"):
        action = "recommend" if _profile_ready(_profile(state), memory.get("asked", [])) else "ask_profile"
    elif intent == "affirm" and memory.get("last_action") == "recommend":
        action = "prereg"
    else:
        action = "smalltalk"
    return {"action": action, "path": state["path"] + ["plan"]}


# ---------------------------------------------------------------------------
# tool nodes
# ---------------------------------------------------------------------------
def _facts_text(new_facts: dict) -> str:
    parts = []
    if "level" in new_facts:
        parts.append(FACT_LABELS["level"].get(new_facts["level"], new_facts["level"]))
    if "bac_section" in new_facts:
        parts.append(f"bac {new_facts['bac_section'].lower()}")
    if new_facts.get("grades"):
        parts.append(", ".join(f"{SUBJECT_LABELS['fr'].get(k, k)} {v:g}/20" for k, v in new_facts["grades"].items()))
    if "average" in new_facts:
        parts.append(f"moyenne {new_facts['average']:g}/20")
    if new_facts.get("interests"):
        parts.append("intérêt pour " + ", ".join(INTEREST_LABELS.get(i, i) for i in new_facts["interests"]))
    if new_facts.get("dislikes"):
        parts.append("pas attiré(e) par " + ", ".join(INTEREST_LABELS.get(i, i) for i in new_facts["dislikes"]))
    if "pedagogy" in new_facts:
        parts.append(f"préférence {new_facts['pedagogy']}")
    if new_facts.get("progressive"):
        parts.append("parcours progressif")
    if "career_goal" in new_facts:
        parts.append(f"objectif : {new_facts['career_goal']}")
    if new_facts.get("considered"):
        parts.append("hésitation entre " + " / ".join(c.title() for c in new_facts["considered"]))
    return ", ".join(parts)


def ask_profile(state: AgentState, config: RunnableConfig) -> AgentState:
    memory, lang = state["memory"], state["language"]
    profile = _profile(state)
    asked = memory.setdefault("asked", [])
    draft = []
    facts = _facts_text(state.get("new_facts", {}))
    if facts:
        draft.append(t("profile_ack", lang, facts=facts))
    order = ["level", "interests"]
    if profile.get("level") in (None, "BAC", "BAC_OBTAINED"):
        order += ["bac_section", "grades", "average"]
    if set(profile.get("considered") or []) and profile.get("interests"):
        order += ["career_goal", "pedagogy"]  # hesitation: ask the discriminating questions first
    order += ["pedagogy", "career_goal"]
    if set(profile.get("considered") or []) & {"prepa"} or profile.get("career_goal"):
        order.append("average")
    question = next((slot for slot in order if not profile.get(slot) and slot not in asked), None)
    if question is None:
        return recommend_node(state, config)
    asked.append(question)
    memory["last_question"] = question
    if question == "grades":
        subjects = GRADE_SUBJECTS.get(profile.get("bac_section") or "", ["math", "physique", "info"])
        memory["grade_subjects"] = subjects
        names = [SUBJECT_LABELS.get(lang_key(lang), SUBJECT_LABELS["fr"]).get(x, x) for x in subjects]
        draft.append(t("ask_grades", lang, subjects=t("list_join", lang, head=", ".join(names[:-1]), last=names[-1]) if len(names) > 1 else names[0]))
    else:
        draft.append(t(f"ask_{question}", lang))
    return {"draft": draft, "path": state["path"] + ["ask_profile"], "suggestions": []}


def recommend_node(state: AgentState, config: RunnableConfig) -> AgentState:
    db, memory, lang = _db(config), state["memory"], state["language"]
    profile = _profile(state)
    matches = recommend(db, profile, limit=3)
    draft = []
    facts = _facts_text(state.get("new_facts", {}))
    if facts:
        draft.append(t("profile_ack", lang, facts=facts))
    if not matches:
        draft.append(t("rag_none", lang))
        return {"draft": draft, "path": state["path"] + ["recommend"]}
    draft.append(t("recommend_intro", lang))
    cards = []
    db.execute(delete(Recommendation).where(Recommendation.conversation_id == state["conversation_id"], Recommendation.status == "PROPOSED"))
    for rank, m in enumerate(matches, start=1):
        program = db.get(Program, m.program_id)
        fee = official_fee(db, program)
        why = "; ".join(m.reasons[:2]) or "Profil compatible avec les pré-requis."
        draft.append(f"{rank}. {m.title} ({m.institution}, {m.duration_years} ans) — compatibilité {m.score:.0f} %\n   Pourquoi : {why}")
        card = {**m.as_dict(), "rank": rank, "fee": f"{float(fee.amount_tnd):.0f} DT/an" if fee else None}
        cards.append(card)
        db.add(
            Recommendation(
                conversation_id=state["conversation_id"], user_id=state.get("user_id"), program_id=m.program_id,
                rank=rank, score=m.score, justification=why, details_json=card,
            )
        )
    draft.append(t("recommend_outro", lang))
    memory["shortlist"] = [m.program_id for m in matches]
    memory["offer"] = "prereg"
    db.flush()
    sources = [{"title": f"Fiche formation — {c['title']}", "url": c["source_url"], "category": "catalogue", "program_id": c["program_id"]} for c in cards]
    return {
        "draft": draft, "cards": cards, "sources": sources, "suggestions": suggestions("after_reco", lang),
        "path": state["path"] + ["recommend"], "action": "recommend",
    }


def rag_answer(state: AgentState, config: RunnableConfig) -> AgentState:
    db, lang, text, intent = _db(config), state["language"], state["message"], state["intent"]
    memory = state["memory"]
    mentioned = resolve_programs(db, text)
    program_ids = [p.id for p in mentioned] or memory.get("shortlist")
    draft: list[str] = []

    # 1) Structured facts first (official catalogue tables are the most reliable source).
    if mentioned and intent == "ask_fees":
        draft.append("Frais de scolarité officiels :")
        draft += [fee_line(db, p) for p in mentioned]
    elif mentioned and intent == "ask_admission":
        draft += [f"• {p.title} — pré-requis : {p.admission_requirements}" for p in mentioned]
    elif mentioned and intent == "ask_careers":
        draft += [f"• {p.title} — débouchés : {p.career_outcomes}" for p in mentioned if p.career_outcomes]
    elif intent == "ask_fees" and not mentioned:
        draft.append("Frais de scolarité officiels (année en cours) :")
        draft += [fee_line(db, p) for p, _ in published_programs(db)]

    # 2) Retrieval over the official corpus.
    chunks = search(db, text, program_ids=program_ids)
    good = [c for c in chunks if c.score >= RAG_MIN_SCORE]
    if good and not draft and salient_coverage(text, good) < 0.5:
        good = []  # retrieved passages do not talk about what was asked: do not answer off-topic
    context = "\n\n".join(f"[{c.title}] {c.content}" for c in good)
    sources = [c.as_source() for c in good[:3]]

    # Official structured facts (fees, requirements...) are only rephrased in compose, under the figure guard.
    # For open questions the LLM answers from the retrieved passages, without citing a figure absent from them.
    llm_answer = llm.answer_from_context(text, lang, context) if (good and not draft and llm.llm_enabled()) else None
    if llm_answer and not llm.grounded(llm_answer, context):
        llm_answer = None
    if llm_answer:
        return {
            "draft": [llm_answer], "sources": sources, "context": "", "used_llm": True,
            "path": state["path"] + ["rag_answer"], "ui": {"llm_final": True},
        }

    if good:
        # Structured catalogue facts already answer fees/admission/careers: quotes only for open questions.
        sentences = [] if draft else best_sentences(text, good, max_sentences=3)
        if sentences or draft:
            draft.insert(0, t("rag_intro", lang))
            draft += [f"« {s} » [{ch.title}]" for s, ch in sentences]
    if not draft:
        task = open_human_task(
            db, kind="QUESTION_UNANSWERED", conversation_id=state["conversation_id"], user_id=state.get("user_id"),
            reason=f"Question sans réponse dans le corpus : « {text[:300]} »",
        )
        draft.append(t("rag_none", lang))
        return {"draft": draft, "sources": [], "path": state["path"] + ["rag_answer", "escalate"], "ui": {"ticket_id": task.id}}
    return {"draft": draft, "sources": sources, "context": context, "path": state["path"] + ["rag_answer"]}


def list_programs(state: AgentState, config: RunnableConfig) -> AgentState:
    db, lang = _db(config), state["language"]
    rows = published_programs(db)
    by_cycle: dict[str, list[str]] = {}
    for p, inst in rows:
        by_cycle.setdefault(p.cycle, []).append(program_line(p, inst))
    labels = {"LICENCE": "Licences", "PREPA": "Cycle préparatoire", "INGENIEUR": "Cycle ingénieur", "MASTER": "Mastères", "ARCHITECTURE": "Architecture", "ISB": "ISB — Business", "ISB_MASTER": "ISB — Masters"}
    draft = [t("programs_intro", lang)]
    for cycle, lines in by_cycle.items():
        draft.append(f"{labels.get(cycle, cycle)} :\n" + "\n".join(lines))
    draft.append(t("programs_outro", lang))
    return {"draft": draft, "path": state["path"] + ["list_programs"], "suggestions": suggestions("start", lang)[1:]}


def compare(state: AgentState, config: RunnableConfig) -> AgentState:
    db, lang, memory = _db(config), state["language"], state["memory"]
    programs = resolve_programs(db, state["message"])
    cycles = list(dict.fromkeys(CYCLE_OF_CONCEPT[c] for c in state["concepts"] if c in CYCLE_OF_CONCEPT))
    if len(cycles) >= 2 and len({p.cycle for p in programs}) < 2:
        programs = []
    if len(programs) < 2:
        # Cycles named generically ("prépa vs licence"): pick the best program of each cycle for this profile.
        if len(cycles) >= 2:
            programs = []
            for cyc in dict.fromkeys(cycles):
                cands = [p for p, _ in published_programs(db) if p.cycle == cyc]
                if cands:
                    inst = {p.id: i for p, i in published_programs(db)}
                    cands.sort(key=lambda p: score_program(p, inst[p.id], _profile(state)).score, reverse=True)
                    programs.append(cands[0])
        elif memory.get("shortlist"):
            programs = [db.get(Program, pid) for pid in memory["shortlist"]]
    if len(programs) < 2:
        return rag_answer(state, config)
    profile = _profile(state)
    draft = [t("compare_intro", lang)]
    cards = []
    for p in programs[:3]:
        inst = db.get(Institution, p.institution_id).code
        fee = official_fee(db, p)
        m = score_program(p, inst, profile)
        draft.append(
            f"■ {p.title} ({inst})\n   Durée : {p.duration_years} ans · Pédagogie : {PEDAGOGY_LABELS.get(p.pedagogy, p.pedagogy)} · Frais : "
            f"{f'{float(fee.amount_tnd):.0f} DT/an' if fee else 'n.c.'}\n   Accès : {p.admission_requirements}\n"
            f"   Débouchés : {p.career_outcomes or '—'}"
            + (f"\n   Compatibilité avec votre profil : {m.score:.0f} %" if profile.get("interests") else "")
        )
        cards.append({**m.as_dict(), "fee": f"{float(fee.amount_tnd):.0f} DT/an" if fee else None})
    guide = [c for c in search(db, state["message"], k=3) if c.category == "corpus" and c.score >= RAG_MIN_SCORE]
    extra_sources = []
    if guide:
        tips = best_sentences(state["message"] + " " + " ".join(p.title for p in programs), guide[:1], max_sentences=2)
        if tips:
            draft.append("Repères : " + " ".join(f"« {s} »" for s, _ in tips) + f" [{guide[0].title}]")
            extra_sources.append(guide[0].as_source())
    memory["shortlist"] = [p.id for p in programs[:3]]
    memory["offer"] = "prereg"
    return {
        "draft": draft, "cards": cards, "path": state["path"] + ["compare"], "suggestions": suggestions("after_reco", lang),
        "sources": [{"title": f"Fiche formation — {p.title}", "url": p.source_url, "category": "catalogue", "program_id": p.id} for p in programs[:3]] + extra_sources,
    }


def _link_user(db: Session, state: AgentState, user: User) -> None:
    conv = db.get(Conversation, state["conversation_id"])
    if conv:
        conv.user_id = user.id
        if conv.visitor_session_id:
            vs = db.get(VisitorSession, conv.visitor_session_id)
            if vs:
                vs.linked_user_id = user.id
    db.execute(
        Recommendation.__table__.update().where(Recommendation.conversation_id == state["conversation_id"]).values(user_id=user.id)
    )


def prereg(state: AgentState, config: RunnableConfig) -> AgentState:
    db, lang, memory, text = _db(config), state["language"], state["memory"], state["message"]
    path = state["path"] + ["prereg"]
    pending = memory.get("pending") or {}
    current_user = db.get(User, state["user_id"]) if state.get("user_id") else None

    if not pending:
        programs = resolve_programs(db, text, restrict_ids=memory.get("shortlist"))
        if len(programs) != 1 and memory.get("shortlist") and state["intent"] == "affirm":
            programs = [db.get(Program, memory["shortlist"][0])]
        if len(programs) != 1:
            if memory.get("shortlist"):
                memory["pending"] = {"flow": "prereg", "step": "program", "data": {}}
                lines = [f"{i}. {db.get(Program, pid).title}" for i, pid in enumerate(memory["shortlist"], start=1)]
                return {"draft": [t("prereg_need_program", lang), *lines], "path": path}
            memory["offer"] = None
            return {"draft": [t("prereg_need_program", lang)], "path": path, "suggestions": suggestions("start", lang)[:2]}
        program = programs[0]
        pending = {"flow": "prereg", "program_id": program.id, "data": {}}
        draft = [t("prereg_start", lang, program=program.title)]
        if current_user:
            pending["data"] = {"full_name": current_user.full_name, "email": current_user.email, "phone": current_user.phone}
            pending["step"] = "consent"
        else:
            pending["step"] = "full_name"
        memory["pending"] = pending
        draft.append(t(f"ask_{pending['step']}" if pending["step"] != "consent" else "ask_consent", lang))
        return {"draft": draft, "path": path, "suggestions": suggestions("consent", lang) if pending["step"] == "consent" else []}

    step, data = pending.get("step"), pending.setdefault("data", {})
    if step == "program":
        programs = resolve_programs(db, text, restrict_ids=memory.get("shortlist"))
        if len(programs) != 1:
            return {"draft": [t("prereg_need_program", lang)], "path": path}
        program = programs[0]
        pending.update(program_id=program.id)
        if current_user:
            pending["data"] = {"full_name": current_user.full_name, "email": current_user.email, "phone": current_user.phone}
            pending["step"] = "consent"
            return {"draft": [t("prereg_start", lang, program=program.title), t("ask_consent", lang)], "path": path, "suggestions": suggestions("consent", lang)}
        pending["step"] = "full_name"
        return {"draft": [t("prereg_start", lang, program=program.title), t("ask_full_name", lang)], "path": path}
    if step == "full_name":
        name = re.sub(r"^(je m'appelle|mon nom est|ismi|esmi|اسمي|my name is)\s+", "", text.strip(), flags=re.I)
        data["full_name"] = name[:150].title()
        pending["step"] = "email"
        return {"draft": [t("ask_email", lang)], "path": path}
    if step == "email":
        email = (state["slots"].get("email") or text.strip()).lower()
        if not _EMAIL_RE.match(email):
            return {"draft": [t("invalid_email", lang)], "path": path}
        existing = db.scalar(select(User).where(User.email == email))
        if existing and (not current_user or current_user.id != existing.id):
            memory["pending"] = None
            return {"draft": [t("prereg_login_required", lang)], "path": path, "ui": {"type": "login_required", "email": email}}
        data["email"] = email
        pending["step"] = "phone"
        return {"draft": [t("ask_phone", lang)], "path": path}
    if step == "phone":
        data["phone"] = (state["slots"].get("phone") or re.sub(r"[^\d+]", "", text))[:40]
        pending["step"] = "consent"
        return {"draft": [t("ask_consent", lang)], "path": path, "suggestions": suggestions("consent", lang)}
    if step == "consent":
        if state["intent"] == "deny":
            memory["pending"] = None
            return {"draft": [t("prereg_declined", lang)], "path": path}
        if state["intent"] != "affirm":
            return {"draft": [t("ask_consent", lang)], "path": path, "suggestions": suggestions("consent", lang)}
        program = db.get(Program, pending["program_id"])
        if current_user:
            user, temp_password = current_user, None
        else:
            user, temp_password, _ = get_or_create_candidate(db, data.get("full_name", "Candidat"), data["email"], data.get("phone", ""))
        _link_user(db, state, user)
        try:
            pr, qcm = create_pre_registration(
                db, user=user, program=program, profile=_profile(state), consent=True,
                conversation_id=state["conversation_id"], temp_password=temp_password,
            )
        except AppError as exc:
            memory["pending"] = None
            return {"draft": [exc.detail], "path": path}
        memory["pending"] = None
        memory["offer"] = None
        memory["pre_registration_id"] = pr.id
        ui = {
            "type": "prereg_done", "pre_registration_id": pr.id, "qcm_id": qcm.id,
            "auth_token": create_access_token(user, via="link" if temp_password else None),
            "login_url": create_login_link(user), "account_created": bool(temp_password), "email": user.email,
        }
        return {
            "draft": [
                t("prereg_done", lang, id=pr.id, program=program.title, email=user.email),
                *([t("account_created", lang, email=user.email)] if temp_password else []),
                t("qcm_ready", lang, program=program.title, n=len(qcm.questions_json)),
            ],
            "path": path, "ui": ui, "user_id": user.id,
        }
    memory["pending"] = None
    return {"draft": [t("fallback", lang)], "path": path}


def _active_prereg(db: Session, state: AgentState) -> PreRegistration | None:
    pid = state["memory"].get("pre_registration_id")
    if pid:
        return db.get(PreRegistration, pid)
    if state.get("user_id"):
        return db.scalar(
            select(PreRegistration)
            .where(PreRegistration.user_id == state["user_id"], PreRegistration.status.notin_(("REJECTED", "ABANDONED", "ENROLLED")))
            .order_by(PreRegistration.id.desc())
        )
    return None


def qcm_info(state: AgentState, config: RunnableConfig) -> AgentState:
    db, lang = _db(config), state["language"]
    pr = _active_prereg(db, state)
    if not pr:
        state["memory"]["offer"] = "prereg"
        return {"draft": [t("qcm_need_prereg", lang)], "path": state["path"] + ["qcm_info"], "suggestions": suggestions("consent", lang)}
    qcm = db.scalar(select(Interview).where(Interview.pre_registration_id == pr.id))
    program = db.get(Program, pr.program_id)
    if qcm and qcm.status == "SUBMITTED":
        return {"draft": [f"✅ QCM déjà passé — score {float(qcm.score or 0):.0f}/100. {qcm.report_json.get('summary', '')}"], "path": state["path"] + ["qcm_info"]}
    return {
        "draft": [t("qcm_ready", lang, program=program.title, n=len(qcm.questions_json) if qcm else 0)],
        "path": state["path"] + ["qcm_info"], "ui": {"type": "qcm", "qcm_id": qcm.id if qcm else None},
    }


def appointment(state: AgentState, config: RunnableConfig) -> AgentState:
    db, lang, memory = _db(config), state["language"], state["memory"]
    path = state["path"] + ["appointment"]
    pending = memory.get("pending")
    pr = _active_prereg(db, state)
    if not pr:
        memory["offer"] = "prereg"
        return {"draft": [t("appt_need_prereg", lang)], "path": path}
    if pr.status == "SUBMITTED":
        qcm = db.scalar(select(Interview).where(Interview.pre_registration_id == pr.id))
        return {"draft": [t("appt_need_qcm", lang)], "path": path, "ui": {"type": "qcm", "qcm_id": qcm.id if qcm else None}}
    user = db.get(User, pr.user_id)

    if pending and pending.get("flow") == "appointment":
        m = re.search(r"\b(\d{1,2})\b", state["message"])
        ids = pending.get("slots", [])
        if not m or not (1 <= int(m.group(1)) <= len(ids)):
            return {"draft": [t("appt_invalid", lang)], "path": path}
        try:
            appt = book_slot(db, user, ids[int(m.group(1)) - 1], pr)
        except AppError as exc:
            memory["pending"] = None
            return {"draft": [exc.detail], "path": path}
        memory["pending"] = None
        from app.models.users import AppointmentSlot  # local import to keep module header light

        slot = db.get(AppointmentSlot, appt.slot_id)
        return {
            "draft": [t("appt_confirmed", lang, when=slot.starts_at.strftime("%d/%m/%Y %H:%M"), location=slot.location)],
            "path": path, "ui": {"type": "appointment", "appointment_id": appt.id},
        }

    if pr.status == "INTERVIEW_SCHEDULED":
        return {"draft": ["Votre entretien est déjà planifié : consultez-le dans votre espace candidat."], "path": path}
    slots = available_slots(db, limit=5)
    if not slots:
        program = db.get(Program, pr.program_id)
        open_human_task(
            db, kind="ESCALATION", pre_registration_id=pr.id, user_id=user.id, assigned_role="INTERVIEWER",
            institution_code=db.get(Institution, program.institution_id).code, reason="Aucun créneau d'entretien disponible pour un candidat prêt.",
        )
        return {"draft": [t("appt_none", lang)], "path": path}
    memory["pending"] = {"flow": "appointment", "slots": [s.id for s in slots]}
    lines = [f"{i}. {s.starts_at.strftime('%a %d/%m/%Y %H:%M')} — {s.location}" for i, s in enumerate(slots, start=1)]
    return {"draft": [t("appt_propose", lang), *lines], "path": path, "suggestions": [str(i) for i in range(1, len(slots) + 1)]}


def escalate(state: AgentState, config: RunnableConfig) -> AgentState:
    db, lang, memory = _db(config), state["language"], state["memory"]
    inst = None
    if memory.get("shortlist"):
        p = db.get(Program, memory["shortlist"][0])
        inst = db.get(Institution, p.institution_id).code if p else None
    task = open_human_task(
        db, kind="ESCALATION", conversation_id=state["conversation_id"], user_id=state.get("user_id"), institution_code=inst,
        reason=f"Le candidat demande un conseiller humain. Dernier message : « {state['message'][:300]} »",
    )
    memory["pending"] = None
    return {"draft": [t("human_escalated", lang, id=task.id)], "path": state["path"] + ["escalate"], "ui": {"ticket_id": task.id}}


def smalltalk(state: AgentState, config: RunnableConfig) -> AgentState:
    lang, intent = state["language"], state["intent"]
    if intent == "greeting":
        return {"draft": [t("greeting", lang)], "suggestions": suggestions("start", lang), "path": state["path"] + ["smalltalk"]}
    if intent in ("thanks", "deny"):
        return {"draft": [t("thanks", lang)], "path": state["path"] + ["smalltalk"]}
    return {"draft": [t("fallback", lang)], "suggestions": suggestions("start", lang), "path": state["path"] + ["smalltalk"]}


# ---------------------------------------------------------------------------
# compose
# ---------------------------------------------------------------------------
def compose(state: AgentState, config: RunnableConfig) -> AgentState:
    draft = "\n".join(x for x in state.get("draft", []) if x)
    reply = draft
    used_llm = state.get("used_llm", False)
    action = state.get("action")
    # The LLM rewrites conversational turns in the user's dialect; it is not used to rewrite forms,
    # lists of slots or confirmations, where exact wording/numbers matter.
    if llm.llm_enabled() and settings.llm_rewrite and not state.get("ui", {}).get("llm_final") and action in ("ask_profile", "recommend", "smalltalk", "compare", "rag_answer"):
        rewritten = llm.rewrite_in_language(draft, state["language"], state["message"], state.get("context", ""))
        if rewritten:
            reply, used_llm = rewritten, True
    state["memory"]["last_action"] = action
    return {"reply": reply, "used_llm": used_llm, "path": state["path"] + ["compose"]}


ACTION_NODES = {
    "ask_profile": ask_profile,
    "recommend": recommend_node,
    "rag_answer": rag_answer,
    "list_programs": list_programs,
    "compare": compare,
    "prereg": prereg,
    "qcm_info": qcm_info,
    "appointment": appointment,
    "escalate": escalate,
    "smalltalk": smalltalk,
}


def build_graph():
    graph = StateGraph(AgentState)
    graph.add_node("perceive", perceive)
    graph.add_node("plan", plan)
    for name, fn in ACTION_NODES.items():
        graph.add_node(name, fn)
        graph.add_edge(name, "compose")
    graph.add_node("compose", compose)
    graph.set_entry_point("perceive")
    graph.add_edge("perceive", "plan")
    graph.add_conditional_edges("plan", lambda s: s["action"], {name: name for name in ACTION_NODES})
    graph.add_edge("compose", END)
    return graph.compile()


AGENT = build_graph()


def run_agent(db: Session, *, conversation: Conversation, message: str, user_id: int | None) -> dict[str, Any]:
    started = time.perf_counter()
    memory = copy.deepcopy(conversation.state_json or {})
    state: AgentState = {"message": message, "conversation_id": conversation.id, "user_id": user_id, "memory": memory}
    result = AGENT.invoke(state, config={"configurable": {"db": db}})
    result["latency_ms"] = int((time.perf_counter() - started) * 1000)
    return result
