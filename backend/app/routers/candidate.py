"""Candidate space: pre-registrations, targeted QCM, appointments and notifications."""

from datetime import datetime

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.qcm import public_questions
from app.core.database import get_db
from app.core.errors import AppError
from app.core.security import get_current_user
from app.models.catalog import Program
from app.models.users import Appointment, AppointmentSlot, CandidateProfile, Interview, Notification, PreRegistration, User
from app.services.workflow import available_slots, book_slot, create_pre_registration, submit_qcm

router = APIRouter(prefix="/me", tags=["Espace candidat"])


class PreRegIn(BaseModel):
    program_id: int
    consent: bool
    form_data: dict = {}


class QcmSubmitIn(BaseModel):
    answers: dict[str, int]


class BookIn(BaseModel):
    slot_id: int
    pre_registration_id: int | None = None


def _prereg_dict(db: Session, pr: PreRegistration) -> dict:
    program = db.get(Program, pr.program_id)
    qcm = db.scalar(select(Interview).where(Interview.pre_registration_id == pr.id))
    appt = db.scalar(select(Appointment).where(Appointment.pre_registration_id == pr.id, Appointment.status != "CANCELLED"))
    slot = db.get(AppointmentSlot, appt.slot_id) if appt else None
    return {
        "id": pr.id, "status": pr.status, "program": {"id": program.id, "title": program.title, "cycle": program.cycle},
        "submitted_at": pr.submitted_at, "reminders_sent": pr.reminders_sent,
        "qcm": {"id": qcm.id, "status": qcm.status, "score": float(qcm.score) if qcm.score is not None else None,
                "n_questions": len(qcm.questions_json)} if qcm else None,
        "appointment": {"id": appt.id, "starts_at": slot.starts_at, "location": slot.location, "status": appt.status,
                        "outcome": appt.outcome} if appt and slot else None,
    }


@router.get("/dossier")
def my_dossier(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    preregs = db.scalars(select(PreRegistration).where(PreRegistration.user_id == user.id).order_by(PreRegistration.id.desc())).all()
    profile = db.scalar(select(CandidateProfile).where(CandidateProfile.user_id == user.id))
    return {
        "user": {"id": user.id, "full_name": user.full_name, "email": user.email, "phone": user.phone},
        "profile": profile.data_json if profile else {},
        "pre_registrations": [_prereg_dict(db, pr) for pr in preregs],
    }


@router.post("/pre-registrations", status_code=status.HTTP_201_CREATED)
def create_my_prereg(payload: PreRegIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    program = db.get(Program, payload.program_id)
    if not program or not program.is_published:
        raise AppError(404, "PROGRAM_NOT_FOUND", "Formation introuvable.")
    profile = db.scalar(select(CandidateProfile).where(CandidateProfile.user_id == user.id))
    pr, _ = create_pre_registration(
        db, user=user, program=program, profile=profile.data_json if profile else {}, consent=payload.consent, extra_form=payload.form_data,
    )
    db.commit()
    return _prereg_dict(db, pr)


@router.get("/qcm/{qcm_id}")
def get_qcm(qcm_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    qcm = db.get(Interview, qcm_id)
    if not qcm or qcm.user_id != user.id:
        raise AppError(404, "QCM_NOT_FOUND", "QCM introuvable.")
    program = db.get(Program, qcm.program_id)
    out = {"id": qcm.id, "status": qcm.status, "program": program.title, "questions": public_questions(qcm.questions_json)}
    if qcm.status == "SUBMITTED":
        out["result"] = {k: qcm.report_json.get(k) for k in ("score", "correct", "total", "level", "domain_scores", "strengths", "weaknesses")}
    return out


@router.post("/qcm/{qcm_id}/submit")
def submit_my_qcm(qcm_id: int, payload: QcmSubmitIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    qcm = db.get(Interview, qcm_id)
    if not qcm or qcm.user_id != user.id:
        raise AppError(404, "QCM_NOT_FOUND", "QCM introuvable.")
    report = submit_qcm(db, qcm, payload.answers)
    db.commit()
    # The candidate sees the score and domains; the interviewer gets the full synthesis.
    return {k: report[k] for k in ("score", "correct", "total", "level", "domain_scores", "strengths", "weaknesses")}


@router.get("/slots")
def list_slots(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> list[dict]:
    return [{"id": s.id, "starts_at": s.starts_at, "ends_at": s.ends_at, "location": s.location} for s in available_slots(db, limit=20)]


@router.post("/appointments", status_code=status.HTTP_201_CREATED)
def book(payload: BookIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    pr = None
    if payload.pre_registration_id:
        pr = db.get(PreRegistration, payload.pre_registration_id)
        if not pr or pr.user_id != user.id:
            raise AppError(404, "PREREG_NOT_FOUND", "Préinscription introuvable.")
        if pr.status == "SUBMITTED":
            raise AppError(400, "QCM_REQUIRED", "Passez d'abord le QCM avant de réserver l'entretien.")
    appt = book_slot(db, user, payload.slot_id, pr)
    db.commit()
    return {"id": appt.id, "slot_id": appt.slot_id, "status": appt.status}


class NotificationOut(BaseModel):
    id: int
    kind: str
    subject: str
    body: str
    status: str
    created_at: datetime


@router.get("/notifications", response_model=list[NotificationOut])
def my_notifications(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> list[Notification]:
    return list(db.scalars(select(Notification).where(Notification.user_id == user.id).order_by(Notification.id.desc())).all())
