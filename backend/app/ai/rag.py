"""RAG over the official IIT/ISB corpus: ingestion, chunking, indexing and retrieval.

Sources (all stored as ``documents`` + ``document_chunks`` in PostgreSQL/pgvector):
  1. Catalogue fiches generated from the ``programs`` / ``tuition_fees`` tables.
  2. Official IIT web pages (snapshot in frontend/public/iit-twin/*.json).
  3. Markdown/text files in backend/data/corpus (FAQ, ISB, procedures...).
  4. Documents uploaded by administrators through the API.
Only documents with status PUBLISHED are retrievable.
"""

import hashlib
import html
import json
import re
import time
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.ai.embeddings import cosine, get_embedder
from app.ai.text import concepts, expand_query, tokens
from app.core.config import settings
from app.models.catalog import Institution, Program, TuitionFee
from app.models.documents import Document, DocumentChunk, DocumentSyncJob

CHUNK_SIZE = 900
CHUNK_OVERLAP = 150
_SKIP_PAGES = {"shell", "test__guide-etudiants-reglement-interieur", "formation-continue"}


@dataclass
class RetrievedChunk:
    document_id: int
    title: str
    source_url: str
    category: str
    program_id: int | None
    content: str
    score: float

    def as_source(self) -> dict:
        return {
            "document_id": self.document_id,
            "title": self.title,
            "url": self.source_url,
            "category": self.category,
            "program_id": self.program_id,
            "snippet": self.content[:280],
            "score": round(self.score, 3),
        }


# ---------------------------------------------------------------------------
# Text extraction & chunking
# ---------------------------------------------------------------------------
def html_to_text(raw: str) -> str:
    raw = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", raw, flags=re.S | re.I)
    raw = re.sub(r"<\s*(br|/p|/li|/h\d|/div|/section)\s*/?>", "\n", raw, flags=re.I)
    raw = re.sub(r"<[^>]+>", " ", raw)
    text = html.unescape(raw)
    text = re.sub(r"[ \t\r\f\v]+", " ", text)
    text = re.sub(r"\n\s*\n+", "\n", text)
    # Drop lorem-ipsum like template leftovers found on some pages.
    text = re.sub(r"(Quickly aggregate|Progressively plagiarize|Dramatically mesh)[^.]*\.", "", text)
    return text.strip()


def chunk_text(text: str, title: str) -> list[str]:
    sentences = re.split(r"(?<=[.!?\n])\s+", text)
    chunks: list[str] = []
    current = ""
    for sentence in sentences:
        sentence = sentence.strip()
        if not sentence:
            continue
        if len(current) + len(sentence) + 1 > CHUNK_SIZE and current:
            chunks.append(current.strip())
            current = current[-CHUNK_OVERLAP:] + " " + sentence
        else:
            current = f"{current} {sentence}"
    if current.strip():
        chunks.append(current.strip())
    return [f"{title}\n{c}" for c in chunks] or [title]


# ---------------------------------------------------------------------------
# Indexing
# ---------------------------------------------------------------------------
def _hash(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def upsert_document(
    db: Session,
    *,
    title: str,
    category: str,
    file_path: str,
    content: str,
    source_url: str = "",
    program_id: int | None = None,
    institution_code: str | None = None,
    mime_type: str = "text/plain",
    status: str = "PUBLISHED",
    uploaded_by: int | None = None,
) -> tuple[Document, bool]:
    """Create or update a document and (re)index its chunks. Returns (document, changed)."""
    content_hash = _hash(content)
    doc = db.scalar(select(Document).where(Document.file_path == file_path))
    if doc and doc.content_hash == content_hash and doc.status == status:
        return doc, False
    if doc is None:
        doc = Document(file_path=file_path, version=1)
        db.add(doc)
    else:
        doc.version += 1
    doc.title, doc.category, doc.mime_type = title, category, mime_type
    doc.source_url, doc.program_id, doc.institution_code = source_url, program_id, institution_code
    doc.content_text, doc.content_hash, doc.status = content, content_hash, status
    doc.uploaded_by = uploaded_by or doc.uploaded_by
    db.flush()
    index_document(db, doc)
    return doc, True


def index_document(db: Session, doc: Document) -> int:
    """Synchronise a document's chunks with its content and status (SA-47). Returns #chunks."""
    job = DocumentSyncJob(document_id=doc.id, action="REINDEX", status="PROCESSING", attempts=1)
    db.add(job)
    db.execute(delete(DocumentChunk).where(DocumentChunk.document_id == doc.id))
    count = 0
    try:
        if doc.status == "PUBLISHED" and doc.content_text.strip():
            pieces = chunk_text(doc.content_text, doc.title)
            vectors = get_embedder().embed_many(pieces)
            for i, (piece, vec) in enumerate(zip(pieces, vectors)):
                db.add(
                    DocumentChunk(
                        document_id=doc.id,
                        chunk_index=i,
                        content=piece,
                        metadata_json={"title": doc.title, "category": doc.category, "url": doc.source_url},
                        embedding=vec,
                    )
                )
            count = len(pieces)
        job.status = "DONE"
    except Exception as exc:  # noqa: BLE001
        job.status, job.error_message = "FAILED", str(exc)
        raise
    db.flush()
    return count


def _program_fiche(db: Session, program: Program) -> str:
    inst = db.get(Institution, program.institution_id)
    today = date.today()
    fees = db.scalars(
        select(TuitionFee).where(
            TuitionFee.program_id == program.id,
            TuitionFee.is_published.is_(True),
            TuitionFee.valid_from <= today,
            TuitionFee.valid_to >= today,
        )
    ).all()
    fee_txt = "; ".join(f"{f.academic_year}: {float(f.amount_tnd):.0f} DT/an ({f.payment_terms})" for f in fees) or "non publiés"
    return (
        f"Établissement : {inst.name if inst else ''} ({inst.code if inst else ''}).\n"
        f"Formation : {program.title}. Cycle : {program.cycle}. Durée : {program.duration_years} ans.\n"
        f"Description : {program.description}\n"
        f"Pré-requis et conditions d'accès : {program.admission_requirements}\n"
        f"Débouchés : {program.career_outcomes}\n"
        f"Frais de scolarité officiels : {fee_txt}.\n"
        f"Pédagogie : {program.pedagogy}. Domaines : {', '.join(program.tags_json or [])}."
    )


def ingest_all(db: Session) -> dict:
    """Index catalogue + IIT web pages + corpus files. Idempotent (content-hash based)."""
    started = time.perf_counter()
    stats = {"catalogue": 0, "site_iit": 0, "corpus": 0, "changed": 0}
    programs = db.scalars(select(Program).where(Program.is_published.is_(True))).all()
    url_to_program = {p.source_url.rstrip("/"): p for p in programs if p.source_url}

    for program in programs:
        inst = db.get(Institution, program.institution_id)
        _, changed = upsert_document(
            db,
            title=f"Fiche formation — {program.title}",
            category="catalogue",
            file_path=f"db://programs/{program.code}",
            content=_program_fiche(db, program),
            source_url=program.source_url,
            program_id=program.id,
            institution_code=inst.code if inst else None,
        )
        stats["catalogue"] += 1
        stats["changed"] += int(changed)

    twin_dir = Path(settings.iit_twin_dir)
    if twin_dir.exists():
        for path in sorted(twin_dir.glob("*.json")):
            if path.stem in _SKIP_PAGES:
                continue
            try:
                page = json.loads(path.read_text(encoding="utf-8"))
            except (json.JSONDecodeError, OSError):
                continue
            if not isinstance(page, dict) or "content" not in page:
                continue
            text = html_to_text(page["content"])
            if len(text) < 200:
                continue
            slug = page.get("slug") or ""
            url = f"https://iit.tn/{slug}".rstrip("/")
            program = url_to_program.get(url)
            title = (page.get("title") or slug).split("|")[0].strip()
            _, changed = upsert_document(
                db,
                title=title,
                category="site_iit",
                file_path=f"iit-twin://{path.stem}",
                content=text,
                source_url=url,
                program_id=program.id if program else None,
                institution_code="IIT",
                mime_type="text/html",
            )
            stats["site_iit"] += 1
            stats["changed"] += int(changed)

    corpus_dir = Path(settings.corpus_dir)
    if corpus_dir.exists():
        for path in sorted(list(corpus_dir.glob("*.md")) + list(corpus_dir.glob("*.txt"))):
            text = path.read_text(encoding="utf-8")
            first = text.strip().splitlines()[0] if text.strip() else path.stem
            title = first.lstrip("# ").strip()
            inst = "ISB" if "isb" in path.stem.lower() else "IIT"
            _, changed = upsert_document(
                db,
                title=title,
                category="corpus",
                file_path=f"corpus://{path.name}",
                content=text,
                source_url=f"corpus/{path.name}",
                institution_code=inst,
                mime_type="text/markdown",
            )
            stats["corpus"] += 1
            stats["changed"] += int(changed)
    db.commit()
    stats["seconds"] = round(time.perf_counter() - started, 2)
    return stats


# ---------------------------------------------------------------------------
# Retrieval
# ---------------------------------------------------------------------------
def _lexical_overlap(query: str, content: str, title: str) -> float:
    """Lexical signal: original query words weigh more than concept expansions; title matches get a bonus."""
    original = {t for t in tokens(query) if len(t) > 2}
    expanded = {t for t in tokens(expand_query(query)) if len(t) > 2} - original
    c = set(tokens(content[:1500]))
    title_tokens = {t for t in tokens(title) if len(t) > 3}
    score = 0.0
    if original:
        score += 0.7 * len(original & c) / len(original) + 0.4 * len(original & title_tokens) / len(original)
    if expanded:
        score += 0.3 * len(expanded & c) / len(expanded)
    return score


def search(
    db: Session,
    query: str,
    k: int | None = None,
    program_ids: list[int] | None = None,
    institution_code: str | None = None,
) -> list[RetrievedChunk]:
    k = k or settings.rag_top_k
    qvec = get_embedder().embed(query)
    base = (
        select(DocumentChunk, Document)
        .join(Document, Document.id == DocumentChunk.document_id)
        .where(Document.status == "PUBLISHED")
    )
    if institution_code:
        base = base.where((Document.institution_code == institution_code) | (Document.institution_code.is_(None)))

    if db.bind is not None and db.bind.dialect.name == "postgresql":
        rows = db.execute(base.order_by(DocumentChunk.embedding.cosine_distance(qvec)).limit(max(k * 10, 40))).all()
        scored = [(row[0], row[1], 1 - _cos_distance(row[0].embedding, qvec)) for row in rows]
    else:
        rows = db.execute(base).all()
        scored = [(row[0], row[1], cosine(list(row[0].embedding or []), qvec)) for row in rows]

    query_concepts = set(concepts(query))
    results: list[RetrievedChunk] = []
    for chunk, doc, sim in scored:
        score = 0.75 * sim + 0.35 * _lexical_overlap(query, chunk.content, doc.title)
        if program_ids and doc.program_id in program_ids:
            score += 0.25
        if doc.category == "catalogue" and query_concepts & {"prix", "admission", "duree"}:
            score += 0.08
        results.append(
            RetrievedChunk(doc.id, doc.title, doc.source_url, doc.category, doc.program_id, chunk.content, score)
        )
    results.sort(key=lambda r: r.score, reverse=True)
    # Keep at most 2 chunks per document for diversity.
    per_doc: dict[int, int] = {}
    final: list[RetrievedChunk] = []
    for r in results:
        if per_doc.get(r.document_id, 0) >= 2:
            continue
        per_doc[r.document_id] = per_doc.get(r.document_id, 0) + 1
        final.append(r)
        if len(final) >= k:
            break
    return final


def _cos_distance(vec, qvec: list[float]) -> float:
    return 1 - cosine(list(vec), qvec)
