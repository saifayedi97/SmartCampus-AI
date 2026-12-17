"""Deterministic tools used by the agent nodes (catalogue lookup, program resolution, fact extraction)."""

import re
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.rag import RetrievedChunk
from app.ai.text import concepts, expand_query, tokens
from app.models.catalog import Institution, Program, TuitionFee

CYCLE_OF_CONCEPT = {"prepa": "PREPA", "licence": "LICENCE", "ingenieur": "INGENIEUR", "master": "MASTER", "isb": "ISB"}
_STOP = {"de", "des", "la", "le", "les", "en", "et", "du", "cycle", "formation", "licence", "ingenieur", "genie", "systemes", "intelligents"}


def published_programs(db: Session) -> list[tuple[Program, str]]:
    return list(db.execute(select(Program, Institution.code).join(Institution).where(Program.is_published.is_(True)).order_by(Program.id)).all())


def resolve_programs(db: Session, text: str, restrict_ids: list[int] | None = None) -> list[Program]:
    """Find the programs a message refers to ("la licence big data", "prépa", "option 2")."""
    found = set(concepts(text))
    norm_tokens = set(tokens(text))
    programs = published_programs(db)
    if restrict_ids:
        m = re.search(r"\b([1-5])\b", text)
        if m and int(m.group(1)) <= len(restrict_ids):
            pid = restrict_ids[int(m.group(1)) - 1]
            return [p for p, _ in programs if p.id == pid]
    scored: list[tuple[float, Program]] = []
    for p, inst in programs:
        score = 0.0
        cycle_concepts = [c for c, cyc in CYCLE_OF_CONCEPT.items() if cyc == p.cycle or (c == "isb" and inst == "ISB")]
        cycle_hit = any(c in found for c in cycle_concepts)
        if cycle_hit:
            score += 2
        tag_hits = len(found & set(p.tags_json or []))
        score += min(tag_hits, 2) * 1.0
        title_tokens = {t for t in tokens(p.title) if len(t) > 3 and t not in _STOP}
        score += 0.75 * len(title_tokens & norm_tokens)
        if restrict_ids and p.id in restrict_ids:
            score += 0.5
        if score >= 2:
            scored.append((score, p))
    if not scored:
        return []
    scored.sort(key=lambda x: x[0], reverse=True)
    best = scored[0][0]
    return [p for s, p in scored if s >= best - 0.5][:4]


def official_fee(db: Session, program: Program) -> TuitionFee | None:
    today = date.today()
    return db.scalar(
        select(TuitionFee)
        .where(
            TuitionFee.program_id == program.id,
            TuitionFee.is_published.is_(True),
            TuitionFee.valid_from <= today,
            TuitionFee.valid_to >= today,
        )
        .order_by(TuitionFee.valid_from.desc())
    )


def fee_line(db: Session, program: Program) -> str:
    fee = official_fee(db, program)
    if not fee:
        return f"• {program.title} : tarif non publié pour l'année en cours."
    amount = f"{float(fee.amount_tnd):,.0f}".replace(",", " ")
    return f"• {program.title} : {amount} DT / an ({fee.academic_year}) — {fee.payment_terms}"


def program_line(program: Program, inst: str) -> str:
    return f"• [{inst}] {program.title} — {program.cycle.title()}, {program.duration_years} ans"


GENERIC_WORDS = {
    "iit", "isb", "formation", "formations", "propose", "proposez", "proposer", "offre", "offrez", "existe", "est", "que",
    "quoi", "quel", "quelle", "quelles", "avez", "vous", "pour", "dans", "chez", "une", "des", "les", "fama", "famma",
    "famma", "chnowa", "chniya", "mta3", "est-ce", "qu'il", "programme", "programmes", "etudier", "etudes", "faire",
    "ecole", "universite", "institut", "sfax", "tunisie", "cest", "c'est", "il", "y", "a", "avoir", "bonjour",
}


def salient_coverage(question: str, chunks: list[RetrievedChunk]) -> float:
    """Share of the question's specific words that appear in the retrieved passages (guards against off-topic answers)."""
    salient = {t for t in tokens(question) if len(t) > 3 and t not in GENERIC_WORDS and not t.isdigit()}
    if not salient:
        return 1.0
    haystack = set()
    for ch in chunks:
        haystack |= set(tokens(ch.content))
    expanded = set(tokens(expand_query(question))) - set(tokens(question))
    hits = sum(1 for t in salient if t in haystack or any(h.startswith(t[:6]) for h in haystack if len(t) >= 6))
    if expanded & haystack:
        hits += 1
    return min(1.0, hits / len(salient))


def best_sentences(question: str, chunks: list[RetrievedChunk], max_sentences: int = 3, min_overlap: int = 1) -> list[tuple[str, RetrievedChunk]]:
    """Extractive answer: the sentences of the retrieved chunks that overlap most with the query."""
    q = {t for t in tokens(expand_query(question)) if len(t) > 2}
    candidates: list[tuple[float, str, RetrievedChunk]] = []
    for rank, ch in enumerate(chunks):
        body = ch.content.split("\n", 1)[-1]
        for raw in re.split(r"(?<=[.!?])\s+|\n|\s(?=Pré-requis|Frais|Contact|Objectif|Principaux modules|Compétences clés|Débouchés)", body):
            if raw.lstrip().startswith("#"):
                continue
            sent = re.sub(r"^[\s#*>-]+", "", raw).replace("**", "").strip()
            if not (40 <= len(sent) <= 420) or sent.count(" ") < 6:
                continue
            overlap = len(q & set(tokens(sent)))
            if overlap < min_overlap:
                continue
            candidates.append((overlap + ch.score - 0.15 * rank, sent, ch))
    candidates.sort(key=lambda x: x[0], reverse=True)
    out, seen = [], set()
    for _, sent, ch in candidates:
        key = sent[:60]
        if key in seen:
            continue
        seen.add(key)
        out.append((sent, ch))
        if len(out) >= max_sentences:
            break
    return out
