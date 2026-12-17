"""Platform administration: accounts & roles, RAG documents, agent logs, outbox, follow-up, AI settings."""

import io
from datetime import datetime

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile, status
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.embeddings import get_embedder
from app.ai.llm import health as llm_health
from app.ai.llm import llm_enabled
from app.ai.rag import index_document, ingest_all, search, upsert_document
from app.core.config import settings
from app.core.database import get_db
from app.core.errors import AppError
from app.core.security import ROLES, hash_password, require_admin, require_staff
from app.models.documents import Document, DocumentChunk
from app.models.users import AgentTrace, Notification, User
from app.services.followup import run_followup

router = APIRouter(prefix="/admin", tags=["Administration"])


# --- users ---------------------------------------------------------------
class UserCreateIn(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2)
    password: str = Field(min_length=8)
    role: str
    institution_code: str | None = None


class UserPatchIn(BaseModel):
    role: str | None = None
    institution_code: str | None = None
    is_active: bool | None = None


def _user(u: User) -> dict:
    return {"id": u.id, "email": u.email, "full_name": u.full_name, "role": u.role, "institution_code": u.institution_code,
            "is_active": u.is_active, "created_at": u.created_at}


@router.get("/users")
def list_users(_: User = Depends(require_admin), db: Session = Depends(get_db)) -> list[dict]:
    return [_user(u) for u in db.scalars(select(User).order_by(User.id)).all()]


@router.post("/users", status_code=status.HTTP_201_CREATED)
def create_user(payload: UserCreateIn, _: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    if payload.role not in ROLES:
        raise AppError(400, "INVALID_ROLE", f"Rôle inconnu. Rôles : {', '.join(ROLES)}")
    if db.scalar(select(User).where(User.email == payload.email.lower())):
        raise AppError(409, "EMAIL_EXISTS", "Un compte existe déjà avec cet e-mail.")
    u = User(email=payload.email.lower(), full_name=payload.full_name, role=payload.role,
             institution_code=payload.institution_code, password_hash=hash_password(payload.password))
    db.add(u)
    db.commit()
    return _user(u)


@router.patch("/users/{user_id}")
def patch_user(user_id: int, payload: UserPatchIn, _: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    u = db.get(User, user_id)
    if not u:
        raise AppError(404, "USER_NOT_FOUND", "Utilisateur introuvable.")
    if payload.role is not None:
        if payload.role not in ROLES:
            raise AppError(400, "INVALID_ROLE", "Rôle inconnu.")
        u.role = payload.role
    if payload.institution_code is not None:
        u.institution_code = payload.institution_code or None
    if payload.is_active is not None:
        u.is_active = payload.is_active
    db.commit()
    return _user(u)


# --- RAG documents ----------------------------------------------------------
def _doc(d: Document, n_chunks: int) -> dict:
    return {"id": d.id, "title": d.title, "category": d.category, "status": d.status, "version": d.version,
            "institution_code": d.institution_code, "source_url": d.source_url, "program_id": d.program_id,
            "chunks": n_chunks, "updated_at": d.updated_at}


@router.get("/documents")
def list_documents(_: User = Depends(require_admin), db: Session = Depends(get_db)) -> list[dict]:
    docs = db.scalars(select(Document).order_by(Document.category, Document.title)).all()
    counts: dict[int, int] = {}
    for (doc_id,) in db.execute(select(DocumentChunk.document_id)).all():
        counts[doc_id] = counts.get(doc_id, 0) + 1
    return [_doc(d, counts.get(d.id, 0)) for d in docs]


def _extract_text(filename: str, data: bytes) -> str:
    name = filename.lower()
    if name.endswith(".pdf"):
        try:
            from pypdf import PdfReader
        except ImportError as exc:
            raise AppError(400, "PDF_UNSUPPORTED", "Installez pypdf pour indexer des PDF.") from exc
        reader = PdfReader(io.BytesIO(data))
        return "\n".join(page.extract_text() or "" for page in reader.pages)
    if name.endswith((".html", ".htm")):
        from app.ai.rag import html_to_text

        return html_to_text(data.decode("utf-8", errors="ignore"))
    return data.decode("utf-8", errors="ignore")


@router.post("/documents", status_code=status.HTTP_201_CREATED)
async def upload_document(
    title: str = Form(...),
    category: str = Form("procedure"),
    institution_code: str | None = Form(None),
    program_id: int | None = Form(None),
    publish: bool = Form(True),
    text: str | None = Form(None),
    file: UploadFile | None = File(None),
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict:
    if file is None and not text:
        raise AppError(400, "EMPTY_DOCUMENT", "Fournissez un fichier (PDF, TXT, MD, HTML) ou un texte.")
    content = _extract_text(file.filename or "doc.txt", await file.read()) if file else text or ""
    if len(content.strip()) < 20:
        raise AppError(400, "EMPTY_DOCUMENT", "Le document ne contient pas de texte exploitable.")
    doc, _ = upsert_document(
        db, title=title, category=category, file_path=f"upload://{datetime.now().timestamp()}-{(file.filename if file else title)[:80]}",
        content=content, institution_code=institution_code, program_id=program_id,
        status="PUBLISHED" if publish else "DRAFT", uploaded_by=admin.id,
        mime_type=file.content_type if file else "text/plain",
    )
    db.commit()
    n = len(db.scalars(select(DocumentChunk.id).where(DocumentChunk.document_id == doc.id)).all())
    return _doc(doc, n)


class DocStatusIn(BaseModel):
    status: str = Field(pattern="^(DRAFT|PUBLISHED|ARCHIVED)$")


@router.patch("/documents/{doc_id}")
def set_document_status(doc_id: int, payload: DocStatusIn, _: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    doc = db.get(Document, doc_id)
    if not doc:
        raise AppError(404, "DOCUMENT_NOT_FOUND", "Document introuvable.")
    doc.status = payload.status
    n = index_document(db, doc)  # unpublished documents lose their chunks immediately
    db.commit()
    return _doc(doc, n)


@router.delete("/documents/{doc_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(doc_id: int, _: User = Depends(require_admin), db: Session = Depends(get_db)) -> None:
    doc = db.get(Document, doc_id)
    if not doc:
        raise AppError(404, "DOCUMENT_NOT_FOUND", "Document introuvable.")
    db.delete(doc)
    db.commit()


@router.post("/rag/reindex")
def reindex(_: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    return ingest_all(db)


@router.get("/rag/search")
def rag_search(q: str = Query(min_length=2), _: User = Depends(require_staff), db: Session = Depends(get_db)) -> list[dict]:
    return [c.as_source() for c in search(db, q, k=6)]


# --- logs, outbox, follow-up, AI settings ----------------------------------------
@router.get("/traces")
def traces(limit: int = 100, _: User = Depends(require_admin), db: Session = Depends(get_db)) -> list[dict]:
    rows = db.scalars(select(AgentTrace).order_by(AgentTrace.id.desc()).limit(limit)).all()
    return [{"id": t.id, "conversation_id": t.conversation_id, "language": t.language, "intent": t.intent, "action": t.action,
             "path": t.path_json, "used_llm": t.used_llm, "latency_ms": t.latency_ms, "error": t.error, "created_at": t.created_at} for t in rows]


@router.get("/notifications")
def outbox(limit: int = 100, _: User = Depends(require_admin), db: Session = Depends(get_db)) -> list[dict]:
    rows = db.scalars(select(Notification).order_by(Notification.id.desc()).limit(limit)).all()
    return [{"id": n.id, "kind": n.kind, "to": n.to_email, "subject": n.subject, "body": n.body, "status": n.status,
             "error": n.error, "created_at": n.created_at} for n in rows]


@router.post("/followup/run")
def followup(_: User = Depends(require_admin), db: Session = Depends(get_db)) -> dict:
    return run_followup(db)


@router.get("/ai-config")
def ai_config(_: User = Depends(require_admin)) -> dict:
    return {
        "llm": {"enabled": llm_enabled(), "base_url": settings.llm_base_url or None, "model": settings.llm_model,
                "temperature": settings.llm_temperature, "rewrite": settings.llm_rewrite, "status": llm_health()},
        "embeddings": {"backend": type(get_embedder()).__name__, "model": settings.embedding_model, "dim": settings.embedding_dim,
                       "top_k": settings.rag_top_k},
        "stt": {"backend": settings.stt_backend, "model": settings.whisper_model},
        "email": {"smtp_configured": bool(settings.smtp_host), "from": settings.smtp_from},
        "followup": {"inactivity_days": settings.followup_inactivity_days, "max_reminders": settings.followup_max_reminders},
    }
