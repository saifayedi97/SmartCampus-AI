"""Rule-based multilingual NLU: language detection, intent and profile-slot extraction.

This is the always-available "fast path". When an LLM is configured, the agent
also asks it for the same JSON structure and merges both (see agent/graph.py).
"""

import re
from dataclasses import dataclass, field

from app.ai.text import (
    EN_MARKERS,
    FR_MARKERS,
    MSA_MARKERS,
    TN_ARABIC_MARKERS,
    TN_LATIN_MARKERS,
    basic_normalize,
    concepts,
    script_ratio,
    tokens,
)

LANGUAGES = ("fr", "tn_arabizi", "tn_arabic", "ar", "en")

INTEREST_CONCEPTS = (
    "math", "physique", "informatique", "ia", "data", "reseaux", "electronique", "robotique", "energie",
    "mecanique", "civil", "industriel", "chimie", "architecture", "business",
)
CYCLE_CONCEPTS = ("prepa", "licence", "ingenieur", "master")


@dataclass
class LanguageResult:
    language: str
    code_switching: bool
    scores: dict[str, float]


@dataclass
class NLUResult:
    language: str
    code_switching: bool
    language_confidence: float
    intent: str
    concepts: list[str]
    slots: dict = field(default_factory=dict)


_ARABIZI_DIGIT = re.compile(r"[a-z]+[2357689][a-z]*|[2357689][a-z]+", re.IGNORECASE)


def detect_language(text: str) -> LanguageResult:
    ar_ratio, la_ratio = script_ratio(text)
    toks = tokens(text)
    tok_set = set(toks)
    n = max(len(toks), 1)

    scores = {lang: 0.0 for lang in LANGUAGES}
    if ar_ratio > 0:
        tn_ar = len(tok_set & TN_ARABIC_MARKERS)
        msa = len(tok_set & MSA_MARKERS)
        arabic_weight = ar_ratio
        scores["tn_arabic"] = arabic_weight * (0.5 + 0.45 * min(1.0, tn_ar / 1.5)) - 0.1 * msa
        scores["ar"] = arabic_weight * (0.48 + 0.4 * min(1.0, msa / 1.5)) - 0.05 * tn_ar
    if la_ratio > 0:
        arabizi_digits = len(_ARABIZI_DIGIT.findall(text))
        tn_lat = len(tok_set & TN_LATIN_MARKERS) + arabizi_digits
        fr = len(tok_set & FR_MARKERS)
        en = len(tok_set & EN_MARKERS)
        scores["tn_arabizi"] = la_ratio * min(1.0, tn_lat / max(1.0, n * 0.25))
        scores["fr"] = la_ratio * (0.15 + min(1.0, fr / max(1.0, n * 0.2)))
        scores["en"] = la_ratio * min(1.0, en / max(1.0, n * 0.25)) * 0.95
        if tn_lat >= 1 and tn_lat >= fr * 0.5:
            scores["tn_arabizi"] += 0.25

    language = max(scores, key=lambda k: scores[k])
    if max(scores.values()) <= 0:
        language = "fr"
    ranked = sorted(scores.values(), reverse=True)
    code_switching = (ar_ratio > 0.15 and la_ratio > 0.15) or (
        ranked[1] > 0.3 and ranked[1] > 0.5 * ranked[0]
    )
    return LanguageResult(language=language, code_switching=code_switching, scores={k: round(v, 3) for k, v in scores.items()})


# ---------------------------------------------------------------------------
# Intent detection
# ---------------------------------------------------------------------------
INTENTS = (
    "greeting", "thanks", "ask_programs", "ask_program_info", "ask_fees", "ask_admission", "ask_careers",
    "orientation", "profile_info", "compare", "preregister", "qcm", "appointment", "human", "affirm", "deny", "other",
)


def detect_intent(text: str, found: list[str]) -> str:
    norm = basic_normalize(text)
    c = set(found)
    word_count = len(tokens(text))
    is_question = "?" in text or "؟" in text or "question" in c
    specific = c & set(INTEREST_CONCEPTS + CYCLE_CONCEPTS + ("isb",))

    if "humain" in c:
        return "human"
    if "merci" in c and word_count <= 6 and not is_question:
        return "thanks"
    if "inscription" in c and not ({"prix", "admission"} & c):
        return "preregister"
    if "rdv" in c:
        return "appointment"
    if "qcm" in c:
        return "qcm"
    if "comparer" in c and (len(c & set(CYCLE_CONCEPTS + INTEREST_CONCEPTS + ("isb",))) >= 1):
        return "compare"
    if ("aimer" in c or "bac" in c or "etudiant" in c) and c & set(INTEREST_CONCEPTS) and not is_question and not c & {"prix", "savoir", "debouches"}:
        return "profile_info"
    if "formations" in c and (is_question or "salut" in c) and not specific - {"isb", "iit"}:
        return "ask_programs"
    if "duree" in c and is_question:
        return "ask_program_info"
    if "prix" in c or "bourse" in c:
        return "ask_fees"
    if "admission" in c:
        return "ask_admission"
    if "debouches" in c:
        return "ask_careers"
    if "orientation" in c:
        return "orientation"
    if re.search(r"\b(liste|toutes?|quelles?|les)\s+(les\s+)?(formations|parcours|filieres|programmes)\b", norm) or norm in {
        "les parcours iit / isb", "les parcours iit isb", "formations", "parcours"
    } or any(w in norm for w in ("chnowa les formations", "chnia el formations", "شنية الشعب", "شنوة الشعب", "what programs")):
        return "ask_programs"
    profile_like = c & set(INTEREST_CONCEPTS + ("bac", "etudiant", "aimer", "pratique", "theorique", "court", "progressive"))
    has_profile_fact = bool(profile_like) and (
        "aimer" in c or "bac" in c or "etudiant" in c or re.search(r"\b\d{1,2}([.,]\d+)?\s*(/\s*20)?\b", norm)
        or (word_count >= 4 and not is_question)
    )
    if c & set(CYCLE_CONCEPTS + ("isb", "iit")) and (is_question or word_count <= 6) and not has_profile_fact:
        return "ask_program_info"
    if has_profile_fact:
        return "profile_info"
    if "salut" in c and word_count <= 4:
        return "greeting"
    if "merci" in c and word_count <= 6:
        return "thanks"
    if "oui" in c and word_count <= 3:
        return "affirm"
    if "non" in c and word_count <= 3:
        return "deny"
    if c & set(CYCLE_CONCEPTS + INTEREST_CONCEPTS + ("isb", "iit", "duree")):
        return "ask_program_info"
    if "salut" in c:
        return "greeting"
    return "other"


# ---------------------------------------------------------------------------
# Profile slot extraction
# ---------------------------------------------------------------------------
_GRADE_RE = re.compile(r"(?:moyenne|moy|average|m3adel|ma3del|mo3adel|معدل|المعدل|note|عندي|3andi|j'ai|avec)\s*(?:de\s*)?(?:[^\d\s]+\s+){0,2}?(\d{1,2}(?:[.,]\d{1,2})?)", re.I)
_GRADE_20_RE = re.compile(r"\b(\d{1,2}(?:[.,]\d{1,2})?)\s*/\s*20\b")
# Grades per subject ("math 15", "15 fel math", "jebt 14.5 fi info", "رياضيات 16")
SUBJECT_PATTERNS = {
    "math": r"maths?|mathematiques?|riadh?iy+at|ryadh?iy+et|رياضيات|الرياضيات",
    "physique": r"physiques?|phys|fizya|fiziya|fizi9a|فيزياء|الفيزياء",
    "info": r"info|informatique|algo|algorithmique|programmation|إعلامية|الإعلامية|اعلامية|الاعلامية",
    "sciences": r"svt|sciences? naturelles|علوم الحياة",
    "eco": r"eco|economie|gestion|اقتصاد|الاقتصاد|تصرف|التصرف",
    "technique": r"technique|tech|تقنية|التقنية",
    "francais": r"francais|فرنسية|الفرنسية",
    "anglais": r"anglais|english|انقليزية|الانجليزية|الأنجليزية|الإنجليزية",
}
# A grade is a number not glued to letters (in Arabizi, digits are letters: n7eb, 9adeh).
_NUM = r"(?<![^\W\d_])(\d{1,2}(?:[.,]\d{1,2})?)(?![^\W\d_])"
_SUBJ_ANY = "|".join(f"(?:{v})" for v in SUBJECT_PATTERNS.values())
# "math 15", "math: 15", "maths = 15/20", "info jebt 17"
_SUBJ_THEN_NUM = re.compile(rf"(?<![\w])({_SUBJ_ANY})\b(\s*[:=-]?\s*(?:(?:j'ai|3andi|jebt|jbt|عندي|جبت)\s*)?){_NUM}(?:\s*/\s*20)?", re.I)
# "15 fel math", "16/20 en maths", "12 في الفيزياء"
_NUM_THEN_SUBJ = re.compile(rf"{_NUM}\s*(?:/\s*20)?\s*(?:(?:fel|fil|fl|fi|f|en|in|bel|في|ف)\s*)?(?:el\s|al\s|la\s|le\s|l'|ال)?\s*({_SUBJ_ANY})\b", re.I)
_AVG_AFTER = re.compile(rf"{_NUM}\s*(?:/\s*20)?\s*(?:de |d'|ta3|mta3)?\s*(?:moyenne|m3adel|ma3del|mo3adel|معدل)", re.I)
_AVERAGE_WORD = re.compile(r"moyenne|moy\b|m3adel|ma3del|mo3adel|معدل|average|bac\s+b", re.I)


def _subject_of(word: str) -> str | None:
    for subject, pattern in SUBJECT_PATTERNS.items():
        if re.fullmatch(pattern, word.strip(), re.I):
            return subject
    return None


def extract_grades(text: str) -> tuple[dict[str, float], list[tuple[int, int]]]:
    """Subject grades out of 20 and the text spans they used (so the overall average is not confused with them)."""
    norm = basic_normalize(text)
    grades: dict[str, float] = {}
    spans: list[tuple[int, int]] = []
    for m in _NUM_THEN_SUBJ.finditer(norm):
        subject, value = _subject_of(m.group(2)), float(m.group(1).replace(",", "."))
        if subject and 0 <= value <= 20 and subject not in grades:
            grades[subject] = value
            spans.append(m.span())
    for m in _SUBJ_THEN_NUM.finditer(norm):
        if any(a <= m.start(3) < b for a, b in spans):
            continue
        subject, value = _subject_of(m.group(1)), float(m.group(3).replace(",", "."))
        if subject and 0 <= value <= 20 and subject not in grades:
            grades[subject] = value
            spans.append(m.span())
    return grades, spans


# "nheb nsajel fi licence X" names the programme to enrol in, not the candidate's current level.
_ENROL_WORDS = re.compile(r"sajel|tsajel|inscri|candidat|postul|تسجيل|نسجل|نتسجل|register|apply")
_EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
_PHONE_RE = re.compile(r"(?:\+?216\s?)?\b[2-9]\d(?:[\s.-]?\d{3}){2}\b")
_NEGATION_WINDOW = ("pas", "mouch", "mich", "موش", "ma", "ne", "n'", "not", "don't", "ما", "nekreh", "nkrah", "deteste")


def _negated_concepts(text: str) -> set[str]:
    """Concepts appearing right after a negation word ("je n'aime pas la physique", "mouch theorique")."""
    norm = basic_normalize(text)
    out: set[str] = set()
    for m in re.finditer(r"\b(pas|mouch|mich|موش|not|nkrah|nekreh|deteste|نكره|ma\s+\w+ch)\s+((?:[\w']+\s*){1,3})", norm):
        for c in concepts(m.group(2)):
            if c in INTEREST_CONCEPTS or c in ("theorique", "pratique"):
                out.add(c)
    return out


def extract_slots(text: str, found: list[str]) -> dict:
    """Extract candidate-profile facts from one message. Only returns what is present."""
    norm = basic_normalize(text)
    c = set(found)
    slots: dict = {}
    negated = _negated_concepts(text)

    # Education level
    if "master" in c and re.search(r"(j'ai|3andi|عندي|titulaire|diplome)", norm):
        slots["level"] = "MASTER"
    elif "licence" in c and not _ENROL_WORDS.search(norm) and re.search(r"(j'ai (une |ma )?licence|3andi licence|عندي ليسانس|titulaire|diplome|en licence|fi licence|nakra licence|nekra licence|etudiant en licence|l3|l2|licence en cours)", norm):
        slots["level"] = "LICENCE"
    elif "prepa" in c and re.search(r"(je suis en prepa|en prepa|fi prepa|nakra prepa|nekra prepa|fini (la )?prepa|ma prepa)", norm):
        slots["level"] = "PREPA"
    elif "bac" in c or "section_math" in c or "section_sciences" in c or "section_eco" in c:
        if re.search(r"(j'ai eu|j'ai obtenu|bachelier|5dhit|khdhit|5thit|خذيت|نجحت|najja7t|nje7t|reussi)", norm):
            slots["level"] = "BAC_OBTAINED"
        else:
            slots["level"] = "BAC"
    elif re.search(r"\b(l[123]|licence [123]|master [12]|m[12])\b", norm):
        slots["level"] = "MASTER" if re.search(r"\b(m[12]|master [12])\b", norm) else "LICENCE"
    elif re.search(r"\b(lyceen|lyceenne|terminale|4eme annee|4 eme|rabe3a|الرابعة ثانوي)\b", norm):
        slots["level"] = "BAC"

    # Bac section
    for concept, section in (
        ("section_math", "MATH"), ("section_informatique", "INFO"), ("section_sciences", "SCIENCES"),
        ("section_technique", "TECHNIQUE"), ("section_eco", "ECO"), ("section_lettres", "LETTRES"),
    ):
        if concept in c:
            slots["bac_section"] = section
            break

    # Grades per subject, then the overall average (never a number already used by a subject grade)
    grades, spans = extract_grades(text)
    if grades:
        slots["grades"] = grades
    m = None
    for rx in (_AVG_AFTER, _GRADE_20_RE, _GRADE_RE):  # "12,5 de moyenne" / "14/20" / "moyenne 14"
        m = next((x for x in rx.finditer(norm) if not any(a <= x.start(1) < b for a, b in spans)), None)
        if m and rx is not _AVG_AFTER and grades and not _AVERAGE_WORD.search(norm):
            m = None  # "3andi 15 fel math": no overall average in this message
        if m:
            break
    if m:
        try:
            value = float(m.group(1).replace(",", "."))
            if 5 <= value <= 20:
                slots["average"] = value
        except ValueError:
            pass

    # Interests (positive) and dislikes
    interests = [x for x in found if x in INTEREST_CONCEPTS and x not in negated]
    # "bac math" style mentions are sections, not interests, unless the user also expresses a liking.
    if slots.get("bac_section") == "MATH" and "aimer" not in c and found.count("math") <= 1:
        interests = [i for i in interests if i != "math"]
    # A subject named with its grade ("math 9, physique 11") is a result, not a stated interest.
    if grades and "aimer" not in c:
        graded = {"math": "math", "physique": "physique", "info": "informatique", "eco": "business"}
        interests = [i for i in interests if i not in {graded.get(k) for k in grades}]
    if interests:
        slots["interests"] = interests
    dislikes = sorted(x for x in negated if x in INTEREST_CONCEPTS)
    if dislikes:
        slots["dislikes"] = dislikes

    # Preferences
    if "pratique" in c or "theorique" in negated:
        slots["pedagogy"] = "pratique"
    elif "theorique" in c:
        slots["pedagogy"] = "theorique"
    if "progressive" in c:
        slots["progressive"] = True
    if "court" in c:
        slots["short_studies"] = True
    if "anglais" in c:
        slots["english"] = True

    # Cycles being considered ("hésite entre Prépa et Licence")
    considered = [x for x in found if x in CYCLE_CONCEPTS or x == "isb"]
    if considered and ("orientation" in c or "comparer" in c or "hesite" in norm):
        slots["considered"] = considered

    # Career goal (free text heuristics)
    goal = re.search(
        r"(?:je veux devenir|devenir|je vise|nheb nwalli|n7eb nwalli|nheb nkoun|n7eb nkoun|نحب نولي|نحب نكون|i want to be(?:come)?)\s+([^.,;!?]{3,60})",
        norm,
    )
    if goal:
        slots["career_goal"] = re.split(r"\s(?:mais|et|w|ama|amma|but|and|اما|و)\s", goal.group(1))[0].strip()
    elif "ingenieur" in c and re.search(r"(vise|veux|nheb|n7eb|نحب|objectif|devenir|want)", norm):
        slots["career_goal"] = "ingénieur"

    # Constraints
    constraints = []
    if "prix" in c and re.search(r"(budget|trop cher|pas les moyens|bourse|منحة|ghali|غالي)", norm):
        constraints.append("budget")
    if re.search(r"(travaille|nekhdem|nkhdem|نخدم|alternance|emploi du temps)", norm):
        constraints.append("travail")
    if constraints:
        slots["constraints"] = constraints

    # Contact details (used by the pre-registration flow)
    email = _EMAIL_RE.search(text)
    if email:
        slots["email"] = email.group(0)
    phone = _PHONE_RE.search(text)
    if phone and not email:
        slots["phone"] = re.sub(r"[\s.-]", "", phone.group(0))
    return slots


def analyze(text: str) -> NLUResult:
    lang = detect_language(text)
    found = concepts(text)
    intent = detect_intent(text, found)
    slots = extract_slots(text, found)
    if intent == "other" and any(k in slots for k in ("level", "bac_section", "average", "interests", "pedagogy", "career_goal")):
        intent = "profile_info"
    return NLUResult(language=lang.language, code_switching=lang.code_switching, language_confidence=max(lang.scores.values()), intent=intent, concepts=found, slots=slots)


# Below this rule confidence the LLM's language label is preferred (code-switching, rare spellings).
LLM_LANGUAGE_THRESHOLD = 0.6


def merge_nlu(rules: NLUResult, llm_out: dict | None) -> tuple[str, str, dict]:
    """Hybrid NLU used by the agent: rules first, the (fine-tuned) LLM fills gaps.

    * language : the LLM decides only when the rules are unsure;
    * intent   : the LLM decides only when the rules found none ("other");
    * slots    : the LLM adds slots the rules missed and extends list slots, never overwrites a rule slot.
    """
    language, intent, slots = rules.language, rules.intent, dict(rules.slots)
    if not isinstance(llm_out, dict):
        return language, intent, slots
    if llm_out.get("language") in LANGUAGES and rules.language_confidence < LLM_LANGUAGE_THRESHOLD:
        language = llm_out["language"]
    # Evaluation (eval/comparison.md, dev set): letting the LLM refine "profile_info"/"ask_program_info" only broke
    # correct rule decisions (e.g. "je veux devenir data scientist" -> preregister). It now decides only when the
    # rules found no intent at all.
    if llm_out.get("intent") in INTENTS and intent == "other":
        intent = llm_out["intent"]
    llm_slots = llm_out.get("slots")
    for key, value in (llm_slots.items() if isinstance(llm_slots, dict) else []):
        value = _valid_slot(key, value)
        if value is None:
            continue
        if key in LIST_SLOTS:
            slots[key] = list(dict.fromkeys((slots.get(key) or []) + value))
        elif key not in slots:
            slots[key] = value
    return language, intent, slots


LIST_SLOTS = ("interests", "dislikes", "considered")
ENUM_SLOTS = {
    "level": {"BAC", "BAC_OBTAINED", "PREPA", "LICENCE", "MASTER"},
    "bac_section": {"MATH", "SCIENCES", "INFO", "TECHNIQUE", "ECO", "LETTRES"},
    "pedagogy": {"pratique", "theorique"},
}
ALLOWED_LIST_VALUES = {
    "interests": {"math", "physique", "informatique", "ia", "data", "reseaux", "electronique", "robotique", "energie",
                  "mecanique", "civil", "industriel", "chimie", "architecture", "business"},
    "considered": {"prepa", "licence", "ingenieur", "master", "isb"},
}
ALLOWED_LIST_VALUES["dislikes"] = ALLOWED_LIST_VALUES["interests"]


def _valid_slot(key: str, value):
    """Keep only well-typed values from the vocabulary of the NLU prompt (a small LLM may drift)."""
    if value in (None, "", [], "null"):
        return None
    if key in LIST_SLOTS:
        if not isinstance(value, list):
            return None
        kept = [v for v in value if isinstance(v, str) and v in ALLOWED_LIST_VALUES[key]]
        return kept or None
    if key in ENUM_SLOTS:
        return value if value in ENUM_SLOTS[key] else None
    if key == "average":
        return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) and 0 < value <= 20 else None
    if key == "career_goal":
        return value.strip()[:120] if isinstance(value, str) and value.strip() else None
    return None  # unknown keys are ignored
