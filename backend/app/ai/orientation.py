"""Explainable orientation scorer.

Computes a compatibility score (0-100) for every published program from the
candidate profile built during the conversation, and returns a ranked shortlist
with the reasons (advantages, prerequisites, points of attention). The agent never
imposes a choice: it presents 2-3 options and leaves the decision to the candidate
(and to the academic responsible, who can confirm or adjust).
"""

from dataclasses import dataclass, field

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.text import concepts, tokens
from app.models.catalog import Institution, Program

LEVEL_ACCESS = {
    # level -> cycles the candidate can apply to
    "BAC": {"LICENCE", "PREPA", "ARCHITECTURE", "ISB"},
    "BAC_OBTAINED": {"LICENCE", "PREPA", "ARCHITECTURE", "ISB"},
    "PREPA": {"INGENIEUR"},
    "LICENCE": {"INGENIEUR", "MASTER", "ISB_MASTER"},
    "MASTER": {"INGENIEUR", "MASTER", "ISB_MASTER"},
}
INTEREST_LABELS = {
    "math": "mathématiques", "physique": "physique", "informatique": "informatique", "ia": "intelligence artificielle",
    "data": "data", "reseaux": "réseaux & cybersécurité", "electronique": "électronique & systèmes embarqués",
    "robotique": "robotique & mécatronique", "energie": "énergies renouvelables", "mecanique": "mécanique",
    "civil": "génie civil", "industriel": "génie industriel", "chimie": "chimie & procédés",
    "architecture": "architecture & design", "business": "business & management",
}
# Related interests give partial credit (e.g. someone who loves AI will like a data program).
RELATED = {
    "ia": {"data", "informatique"}, "data": {"ia", "informatique", "math"}, "informatique": {"ia", "data", "reseaux"},
    "reseaux": {"informatique"}, "electronique": {"robotique", "energie", "physique"}, "robotique": {"electronique", "mecanique"},
    "energie": {"electronique", "physique"}, "mecanique": {"robotique", "physique", "industriel"},
    "industriel": {"mecanique", "business"}, "chimie": {"physique"}, "math": {"physique"}, "physique": {"math"},
    "civil": {"architecture", "physique"}, "architecture": {"civil"}, "business": {"industriel"},
}


@dataclass
class ProgramMatch:
    program_id: int
    code: str
    title: str
    institution: str
    cycle: str
    duration_years: int
    score: float
    reasons: list[str] = field(default_factory=list)
    advantages: list[str] = field(default_factory=list)
    attention: list[str] = field(default_factory=list)
    prerequisites: str = ""
    source_url: str = ""

    def as_dict(self) -> dict:
        return self.__dict__.copy()


def profile_completeness(profile: dict) -> float:
    keys = ("level", "interests", "bac_section", "pedagogy", "career_goal")
    return sum(1 for k in keys if profile.get(k)) / len(keys)


def _access_ok(level: str | None, cycle: str) -> bool:
    if not level:
        return True
    return cycle in LEVEL_ACCESS.get(level, set()) or cycle == "ISB" and level in {"BAC", "BAC_OBTAINED"}


def score_program(program: Program, institution_code: str, profile: dict) -> ProgramMatch:
    interests: list[str] = profile.get("interests") or []
    dislikes: set[str] = set(profile.get("dislikes") or [])
    tags = set(program.tags_json or [])
    level = profile.get("level")
    section = profile.get("bac_section")
    pedagogy = profile.get("pedagogy")
    considered = set(profile.get("considered") or [])
    match = ProgramMatch(
        program_id=program.id, code=program.code, title=program.title, institution=institution_code,
        cycle=program.cycle, duration_years=program.duration_years, score=0.0,
        prerequisites=program.admission_requirements, source_url=program.source_url,
    )

    # 1) Interests (0-50)
    if interests:
        direct = [i for i in interests if i in tags]
        related = [i for i in interests if i not in tags and RELATED.get(i, set()) & tags]
        weights = [1.0 / (1 + idx * 0.35) for idx in range(len(interests))]  # first-mentioned interests weigh more
        total_w = sum(weights)
        got = sum(w for i, w in zip(interests, weights) if i in direct) + 0.45 * sum(
            w for i, w in zip(interests, weights) if i in related
        )
        interest_score = 50 * got / total_w
        if direct:
            match.reasons.append("Correspond à vos centres d'intérêt : " + ", ".join(INTEREST_LABELS.get(i, i) for i in direct))
        elif related:
            match.reasons.append("Proche de vos intérêts : " + ", ".join(INTEREST_LABELS.get(i, i) for i in related))
    else:
        interest_score = 20
    if dislikes & tags:
        interest_score -= 20
        match.attention.append("Contient des matières que vous dites ne pas aimer : " + ", ".join(INTEREST_LABELS.get(d, d) for d in dislikes & tags))

    # 2) Level / access (0-20, hard filter)
    if not _access_ok(level, program.cycle):
        match.score = 0
        match.attention.append("Niveau actuel non compatible avec les conditions d'accès.")
        return match
    access_score = 20 if level else 12

    # 3) Bac section (0-15)
    entry = set(program.entry_levels_json or [])
    section_score = 8
    if section:
        if f"BAC_{section}" in entry:
            section_score = 15
            match.reasons.append(f"Votre bac {section.lower()} fait partie des sections admises.")
        elif any(e.startswith("BAC_") for e in entry):
            section_score = 0
            match.attention.append(f"Bac {section.lower()} non listé parmi les sections prioritaires : dossier à étudier.")

    # 4) Pedagogy and path preferences (0-15)
    pedagogy_score = 7
    if pedagogy == "pratique":
        if program.pedagogy == "pratique":
            pedagogy_score = 15
            match.reasons.append("Pédagogie pratique par projets, comme vous le souhaitez.")
        elif program.pedagogy == "theorique":
            pedagogy_score = -10
            match.attention.append("Formation intensive et théorique (rythme soutenu).")
    elif pedagogy == "theorique" and program.pedagogy == "theorique":
        pedagogy_score = 15
    if profile.get("progressive") and program.cycle == "LICENCE":
        pedagogy_score += 6
        match.reasons.append("Parcours progressif avec passerelle vers le cycle ingénieur IIT.")
    if profile.get("short_studies") and program.duration_years <= 3:
        pedagogy_score += 4

    # 5) Goal & explicit hesitation (bonus)
    bonus = 0.0
    goal = (profile.get("career_goal") or "").lower()
    if "ingen" in goal or "ingén" in goal:
        if program.cycle in {"PREPA", "INGENIEUR"}:
            bonus += 6
            match.reasons.append("Mène directement au diplôme d'ingénieur.")
        elif program.cycle == "LICENCE" and "informatique" in tags:
            bonus += 3
    if goal:
        goal_tags = set(concepts(goal)) & tags
        if goal_tags:
            bonus += 8
            match.reasons.append("En lien avec votre objectif : " + goal)
        if {t for t in tokens(goal) if len(t) > 4} & set(tokens(program.title)):
            bonus += 12
        # the target job appears among the programme's official career outcomes
        goal_words = {t[:7] for t in tokens(goal) if len(t) > 4}
        if goal_words & {t[:7] for t in tokens(program.career_outcomes or "") if len(t) > 4}:
            bonus += 10
            match.reasons.append(f"Le métier visé ({goal}) fait partie des débouchés de cette formation.")
    cycle_concept = {"PREPA": "prepa", "LICENCE": "licence", "INGENIEUR": "ingenieur", "MASTER": "master", "ISB": "isb"}.get(program.cycle)
    if cycle_concept in considered:
        bonus += 5

    # 6) Grade signal for selective tracks
    avg = profile.get("average")
    if avg is not None and program.cycle == "PREPA":
        if avg >= 14:
            bonus += 4
            match.advantages.append(f"Votre moyenne ({avg}/20) est un atout pour le rythme de la prépa.")
        elif avg < 11:
            bonus -= 6
            match.attention.append("La prépa demande un très bon niveau en maths/physique : prévoir un accompagnement.")

    # 7) Grades per subject: what the candidate can realistically succeed in
    grades = profile.get("grades") or {}
    math_g, phys_g, info_g, eco_g = (grades.get(k) for k in ("math", "physique", "info", "eco"))
    if program.cycle == "PREPA":
        if math_g is not None:
            if math_g >= 14:
                bonus += 6
                match.reasons.append(f"Bonne note en maths ({math_g:g}/20), un atout pour la prépa.")
            elif math_g < 11:
                bonus -= 12
                match.attention.append(f"La prépa demande un bon niveau en maths ({math_g:g}/20 annoncé) : la licence est plus progressive.")
        if phys_g is not None:
            if phys_g >= 13:
                bonus += 3
            elif phys_g < 10:
                bonus -= 6
                match.attention.append(f"Physique à renforcer ({phys_g:g}/20) pour suivre le rythme de la prépa.")
    if tags & {"informatique", "ia", "data", "reseaux"}:
        if info_g is not None and info_g >= 14:
            bonus += 4
            match.reasons.append(f"Votre note en informatique ({info_g:g}/20) correspond à cette formation.")
        if math_g is not None and math_g < 10 and "data" in tags:
            bonus -= 5
            match.attention.append(f"L'IA et la data utilisent beaucoup de maths ({math_g:g}/20 annoncé).")
    if tags & {"business"} and eco_g is not None and eco_g >= 13:
        bonus += 4
        match.reasons.append(f"Bonne note en économie-gestion ({eco_g:g}/20).")

    raw = interest_score + access_score + section_score + pedagogy_score + bonus
    match.score = round(max(0.0, min(100.0, raw * 100 / 125)), 1)

    # Program-level advantages
    if program.cycle == "LICENCE":
        match.advantages.append("Diplôme en 3 ans, professionnalisant, avec passerelle vers le cycle ingénieur.")
    elif program.cycle == "PREPA":
        match.advantages.append("Formation scientifique solide, accès au cycle ingénieur IIT (accrédité EUR-ACE / EURO-INF).")
    elif program.cycle == "INGENIEUR":
        match.advantages.append("Diplôme d'ingénieur accrédité, stages et projets avec les entreprises partenaires.")
    elif program.cycle == "ISB":
        match.advantages.append("Formation business internationale du groupe NAU.")
    if program.career_outcomes:
        match.advantages.append("Débouchés : " + program.career_outcomes)
    return match


def recommend(db: Session, profile: dict, limit: int = 3, institution_code: str | None = None) -> list[ProgramMatch]:
    stmt = select(Program, Institution.code).join(Institution).where(Program.is_published.is_(True))
    if institution_code:
        stmt = stmt.where(Institution.code == institution_code)
    matches = [score_program(p, code, profile) for p, code in db.execute(stmt).all()]
    matches = [m for m in matches if m.score > 0]
    matches.sort(key=lambda m: m.score, reverse=True)
    shortlist = matches[:limit]
    # When the candidate hesitates between cycles (e.g. Prépa vs Licence), show the best option of each.
    cycle_of = {"prepa": "PREPA", "licence": "LICENCE", "ingenieur": "INGENIEUR", "master": "MASTER", "isb": "ISB"}
    for concept in profile.get("considered") or []:
        cycle = cycle_of.get(concept)
        if cycle and not any(m.cycle == cycle for m in shortlist):
            best = next((m for m in matches if m.cycle == cycle), None)
            if best:
                shortlist[-1] = best
                shortlist.sort(key=lambda m: m.score, reverse=True)
    return shortlist
