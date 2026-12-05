"""Conversational endpoints (text and audio) backed by the LangGraph agent."""

import logging
import secrets
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, File, Form, Header, UploadFile, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from app.agent.graph import run_agent
from app.ai.responses import suggestions, t
from app.ai.stt import AudioUnreadable, STTUnavailable, transcribe
from app.core.config import settings
from app.core.database import get_db
from app.core.errors import AppError
from app.core.security import STAFF_ROLES, get_optional_user
from app.models.users import AgentTrace, Conversation, Message, User, VisitorSession

log = logging.getLogger(__name__)
router = APIRouter(prefix="/chat", tags=["Chat agentique"])


class SessionOut(BaseModel):
    session_token: str
    conversation_id: int
    greeting: str
    suggestions: list[str]


class ChatIn(BaseModel):
    conversation_id: int
    text: str = Field(min_length=1, max_length=2000)


class ChatOut(BaseModel):
    conversation_id: int
    reply: str
    language: str
    code_switching: bool
    intent: str
    action: str
    sources: list[dict]
    cards: list[dict]
    suggestions: list[str]
    profile: dict
    ui: dict
    used_llm: bool
    latency_ms: int
    transcript: str | None = None


class MessageOut(BaseModel):
    id: int
    sender: str
    content: str
    language: str | None
    intent: str | None
    is_audio: bool
    sources_json: dict | list | None
    created_at: datetime


@router.post("/sessions", response_model=SessionOut, status_code=status.HTTP_201_CREATED)
def start_session(user: User | None = Depends(get_optional_user), db: Session = Depends(get_db)) -> SessionOut:
    """Start an anonymous (or authenticated) conversation. The returned token must be sent as X-Session-Token."""
    vs = VisitorSession(
        session_token=secrets.token_urlsafe(32),
        expires_at=datetime.now(UTC) + timedelta(hours=settings.visitor_session_hours),
        linked_user_id=user.id if user else None,
    )
    db.add(vs)
    db.flush()
    conv = Conversation(visitor_session_id=vs.id, user_id=user.id if user else None, state_json={})
    db.add(conv)
    db.commit()
    return SessionOut(
        session_token=vs.session_token, conversation_id=conv.id,
        greeting=t("greeting", "fr"), suggestions=suggestions("start", "fr"),
    )


def _authorize(db: Session, conversation_id: int, token: str | None, user: User | None) -> Conversation:
    conv = db.get(Conversation, conversation_id)
    if not conv:
        raise AppError(404, "CONVERSATION_NOT_FOUND", "Conversation introuvable.")
    if user and (user.role in STAFF_ROLES or conv.user_id == user.id):
        return conv
    if token and conv.visitor_session_id:
        vs = db.get(VisitorSession, conv.visitor_session_id)
        expires = vs.expires_at if vs and vs.expires_at.tzinfo else (vs.expires_at.replace(tzinfo=UTC) if vs else None)
        if vs and vs.session_token == token and expires > datetime.now(UTC):
            return conv
    raise AppError(403, "CONVERSATION_FORBIDDEN", "Session invalide ou expirée pour cette conversation.")


def _handle(db: Session, conv: Conversation, text: str, user: User | None, is_audio: bool = False, transcript: str | None = None) -> ChatOut:
    user_id = user.id if user else conv.user_id
    db.add(Message(conversation_id=conv.id, sender="USER", content=text, is_audio=is_audio))
    db.flush()
    error = None
    try:
        result = run_agent(db, conversation=conv, message=text, user_id=user_id)
    except Exception as exc:  # noqa: BLE001 - never leave the user without an answer
        log.exception("Agent failure")
        db.rollback()
        error = repr(exc)
        result = {"reply": t("fallback", "fr"), "language": "fr", "code_switching": False, "intent": "other", "action": "error",
                  "sources": [], "cards": [], "suggestions": [], "memory": conv.state_json or {}, "ui": {}, "used_llm": False,
                  "latency_ms": 0, "path": ["error"]}
        db.add(Message(conversation_id=conv.id, sender="USER", content=text, is_audio=is_audio))
    memory = result.get("memory", {})
    conv.state_json = dict(memory)
    flag_modified(conv, "state_json")
    conv.detected_language = result["language"]
    if result.get("user_id") and not conv.user_id:
        conv.user_id = result["user_id"]
    if conv.title == "Nouvelle conversation":
        conv.title = text[:80]
    db.add(Message(
        conversation_id=conv.id, sender="ASSISTANT", content=result["reply"], language=result["language"],
        intent=result["intent"], sources_json=result.get("sources") or None,
    ))
    db.add(AgentTrace(
        conversation_id=conv.id, language=result["language"], intent=result["intent"], action=result.get("action", ""),
        path_json=result.get("path", []), used_llm=bool(result.get("used_llm")), latency_ms=result["latency_ms"], error=error,
    ))
    db.commit()
    return ChatOut(
        conversation_id=conv.id, reply=result["reply"], language=result["language"],
        code_switching=bool(result.get("code_switching")), intent=result["intent"], action=result.get("action", ""),
        sources=result.get("sources", []), cards=result.get("cards", []), suggestions=result.get("suggestions", []),
        profile=memory.get("profile", {}), ui=result.get("ui", {}), used_llm=bool(result.get("used_llm")),
        latency_ms=result["latency_ms"], transcript=transcript,
    )


@router.post("/messages", response_model=ChatOut)
def send_message(
    payload: ChatIn,
    x_session_token: str | None = Header(default=None),
    user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
) -> ChatOut:
    conv = _authorize(db, payload.conversation_id, x_session_token, user)
    return _handle(db, conv, payload.text.strip(), user)


@router.post("/audio", response_model=ChatOut)
async def send_audio(
    conversation_id: int = Form(...),
    file: UploadFile = File(...),
    x_session_token: str | None = Header(default=None),
    user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
) -> ChatOut:
    """Voice message: Whisper transcription, then the same agent pipeline as text."""
    conv = _authorize(db, conversation_id, x_session_token, user)
    audio = await file.read()
    if len(audio) > 15 * 1024 * 1024:
        raise AppError(413, "AUDIO_TOO_LARGE", "Message vocal trop long (15 Mo max).")
    try:
        result = transcribe(audio, file.filename or "audio.webm")
    except STTUnavailable as exc:
        raise AppError(503, "STT_UNAVAILABLE", str(exc)) from exc
    except AudioUnreadable as exc:
        raise AppError(422, "AUDIO_UNREADABLE", str(exc)) from exc
    text = result["text"].strip()
    if not text:
        raise AppError(422, "EMPTY_TRANSCRIPT", "Je n'ai pas compris le message vocal, pouvez-vous répéter ?")
    return _handle(db, conv, text, user, is_audio=True, transcript=text)


@router.get("/conversations/{conversation_id}/messages", response_model=list[MessageOut])
def list_messages(
    conversation_id: int,
    x_session_token: str | None = Header(default=None),
    user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
) -> list[Message]:
    conv = _authorize(db, conversation_id, x_session_token, user)
    return list(db.scalars(select(Message).where(Message.conversation_id == conv.id).order_by(Message.id)).all())
