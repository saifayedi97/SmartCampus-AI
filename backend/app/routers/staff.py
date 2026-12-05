"""Staff endpoints: academic responsibles (IIT / ISB), interviewers and direction."""

from collections import Counter
from datetime import datetime

from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.ai import llm
from app.ai.orientation import INTEREST_LABELS
from app.core.database import get_db
from app.core.errors import AppError
from app.core.security import require_roles, require_staff
from app.models.catalog import Institution, Program
from app.models.users import (
    AgentTrace,
    Appointment,
    AppointmentSlot,
    Conversation,
    HumanTask,
    Interview,
    Message,
    Notification,
    PreRegistration,
    Recommendation,
    User,
)
from app.services.notifications import send_email
from app.services.workflow import book_slot

router = APIRouter(prefix="/staff", tags=["Espace staff"])
require_academic = require_roles("RESPONSIBLE", "INTERVIEWER", "DIRECTION")
require_interviewer = require_roles("INTERVIEWER", "RESPONSIBLE")


def _scope(user: User) -> str | None:
    return user.institution_code if user.role == "RESPONSIBLE" else None


def _check_scope(db: Session, user: User, program_id: int) -> None:
    scope = _scope(user)
    if scope:
        program = db.get(Program, program_id)
        inst = db.get(Institution, program.institution_id) if program else None
        if not inst or inst.code != scope:
            raise AppError(403, "OUT_OF_SCOPE", f"Ce dossier ne relève pas de {scope}.")


def conversation_summary(db: Session, conversation_id: int | None, profile: dict) -> dict:
    if not conversation_id:
        return {"text": "Préinscription effectuée hors chat.", "languages": [], "questions": []}
    msgs = db.scalars(select(Message).where(Message.conversation_id == conversation_id).order_by(Message.id)).all()
    user_msgs = [m.content for m in msgs if m.sender == "USER"]
    langs = Counter(m.language for m in msgs if m.sender == "ASSISTANT" and m.language)
    questions = [m for m in user_msgs if "?" in m][:8]
    parts = []
    if profile.get("level"):
        parts.append(f"Niveau : {profile['level']}")
    if profile.get("bac_section"):
        parts.append(f"section {profile['bac_section']}")
    if profile.get("average"):
        parts.append(f"moyenne {profile['average']}/20")
    if profile.get("interests"):
        parts.append("intérêts : " + ", ".join(INTEREST_LABELS.get(i, i) for i in profile["interests"]))
    if profile.get("career_goal"):
        parts.append(f"objectif : {profile['career_goal']}")
    if profile.get("pedagogy"):
        parts.append(f"préférence {profile['pedagogy']}")
    if profile.get("considered"):
        parts.append("hésitait entre " + " / ".join(profile["considered"]))
    text = ". ".join(parts) + f". {len(user_msgs)} messages échangés."
    if llm.llm_enabled() and user_msgs:
        better = llm.chat(
            [
                {"role": "system", "content": "Résume en 4 phrases, en français, ce parcours conversationnel d'un candidat pour le responsable d'entretien : profil, motivations, hésitations, points à approfondir. N'invente rien."},
                {"role": "user", "content": "\n".join(f"- {m}" for m in user_msgs[-30:])},
            ],
            max_tokens=300,
        )
        text = better or text
    return {"text": text, "languages": dict(langs), "questions": questions, "n_messages": len(msgs)}


# ---------------------------------------------------------------------------
# Candidates
# ---------------------------------------------------------------------------
@router.get("/candidates")
def list_candidates(
    institution: str | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    user: User = Depends(require_staff),
    db: Session = Depends(get_db),
) -> list[dict]:
    stmt = (
        select(PreRegistration, User, Program, Institution.code)
        .join(User, User.id == PreRegistration.user_id)
        .join(Program, Program.id == PreRegistration.program_id)
        .join(Institution, Institution.id == Program.institution_id)
        .order_by(PreRegistration.id.desc())
    )
    scope = _scope(user) or institution
    if scope:
        stmt = stmt.where(Institution.code == scope)
    if status_filter:
        stmt = stmt.where(PreRegistration.status == status_filter)
    out = []
    for pr, cand, program, inst in db.execute(stmt).all():
        qcm = db.scalar(select(Interview).where(Interview.pre_registration_id == pr.id))
        appt = db.scalar(select(Appointment).where(Appointment.pre_registration_id == pr.id, Appointment.status != "CANCELLED"))
        slot = db.get(AppointmentSlot, appt.slot_id) if appt else None
        reco = db.scalar(select(Recommendation).where(Recommendation.user_id == cand.id, Recommendation.program_id == program.id).order_by(Recommendation.id.desc()))
        out.append({
            "pre_registration_id": pr.id, "status": pr.status, "submitted_at": pr.submitted_at, "reminders_sent": pr.reminders_sent,
            "candidate": {"id": cand.id, "full_name": cand.full_name, "email": cand.email, "phone": cand.phone},
            "program": {"id": program.id, "title": program.title, "cycle": program.cycle}, "institution": inst,
            "qcm_score": float(qcm.score) if qcm and qcm.score is not None else None,
            "qcm_status": qcm.status if qcm else None,
            "appointment": slot.starts_at if slot else None,
            "recommendation": {"score": float(reco.score), "status": reco.status} if reco else None,
        })
    return out


@router.get("/candidates/{pre_registration_id}")
def candidate_detail(pre_registration_id: int, user: User = Depends(require_staff), db: Session = Depends(get_db)) -> dict:
    pr = db.get(PreRegistration, pre_registration_id)
    if not pr:
        raise AppError(404, "PREREG_NOT_FOUND", "Dossier introuvable.")
    _check_scope(db, user, pr.program_id)
    cand = db.get(User, pr.user_id)
    program = db.get(Program, pr.program_id)
    profile = (pr.form_data or {}).get("profile", {})
    qcm = db.scalar(select(Interview).where(Interview.pre_registration_id == pr.id))
    appt = db.scalar(select(Appointment).where(Appointment.pre_registration_id == pr.id, Appointment.status != "CANCELLED"))
    slot = db.get(AppointmentSlot, appt.slot_id) if appt else None
    recos = db.scalars(
        select(Recommendation).where(
            (Recommendation.user_id == cand.id) | (Recommendation.conversation_id == pr.conversation_id)
        ).order_by(Recommendation.rank)
    ).all()
    notifs = db.scalars(select(Notification).where(Notification.pre_registration_id == pr.id).order_by(Notification.id)).all()
    tasks = db.scalars(select(HumanTask).where(HumanTask.pre_registration_id == pr.id)).all()
    seen_programs: set[int] = set()
    reco_out = []
    for r in recos:
        if r.program_id in seen_programs:
            continue
        seen_programs.add(r.program_id)
        reco_out.append({"id": r.id, "program_id": r.program_id, "title": db.get(Program, r.program_id).title, "rank": r.rank,
                         "score": float(r.score), "justification": r.justification, "status": r.status, "review_notes": r.review_notes})
    return {
        "pre_registration": {"id": pr.id, "status": pr.status, "submitted_at": pr.submitted_at, "consent": pr.consent, "form_data": pr.form_data},
        "candidate": {"id": cand.id, "full_name": cand.full_name, "email": cand.email, "phone": cand.phone},
        "program": {"id": program.id, "title": program.title, "cycle": program.cycle},
        "profile": profile,
        "conversation_summary": conversation_summary(db, pr.conversation_id, profile),
        "recommendations": reco_out,
        "qcm": {"id": qcm.id, "status": qcm.status, "score": float(qcm.score) if qcm.score is not None else None, "report": qcm.report_json} if qcm else None,
        "appointment": {"id": appt.id, "starts_at": slot.starts_at, "location": slot.location, "status": appt.status,
                        "outcome": appt.outcome, "interviewer_notes": appt.interviewer_notes} if appt and slot else None,
        "notifications": [{"kind": n.kind, "subject": n.subject, "status": n.status, "created_at": n.created_at} for n in notifs],
        "tasks": [{"id": t.id, "kind": t.kind, "reason": t.reason, "status": t.status} for t in tasks],
    }


class ReviewIn(BaseModel):
    status: str = Field(pattern="^(CONFIRMED|ADJUSTED)$")
    notes: str = ""
    program_id: int | None = None


@router.post("/recommendations/{reco_id}/review")
def review_recommendation(reco_id: int, payload: ReviewIn, user: User = Depends(require_academic), db: Session = Depends(get_db)) -> dict:
    reco = db.get(Recommendation, reco_id)
    if not reco:
        raise AppError(404, "RECO_NOT_FOUND", "Recommandation introuvable.")
    _check_scope(db, user, reco.program_id)
    reco.status, reco.review_notes, reco.reviewed_by = payload.status, payload.notes, user.id
    if payload.status == "ADJUSTED" and payload.program_id:
        reco.details_json = {**(reco.details_json or {}), "adjusted_from": reco.program_id}
        reco.program_id = payload.program_id
    db.commit()
    return {"id": reco.id, "status": reco.status}


class DecisionIn(BaseModel):
    status: str = Field(pattern="^(ACCEPTED|REJECTED|ENROLLED|ABANDONED|SUBMITTED)$")
    notes: str = ""
    notify: bool = True


@router.patch("/pre-registrations/{pre_registration_id}")
def decide(pre_registration_id: int, payload: DecisionIn, user: User = Depends(require_academic), db: Session = Depends(get_db)) -> dict:
    """Human decision on a file (the agent never takes this decision)."""
    pr = db.get(PreRegistration, pre_registration_id)
    if not pr:
        raise AppError(404, "PREREG_NOT_FOUND", "Dossier introuvable.")
    _check_scope(db, user, pr.program_id)
    pr.status = payload.status
    pr.form_data = {**(pr.form_data or {}), "decision_notes": payload.notes, "decided_by": user.id}
    if payload.notify and payload.status in ("ACCEPTED", "REJECTED", "ENROLLED"):
        cand, program = db.get(User, pr.user_id), db.get(Program, pr.program_id)
        label = {"ACCEPTED": "acceptée", "REJECTED": "non retenue", "ENROLLED": "finalisée (inscription confirmée)"}[payload.status]
        send_email(
            db, user=cand, kind="DECISION", pre_registration_id=pr.id, subject=f"Votre candidature — {program.title}",
            body=f"Bonjour {cand.full_name},\n\nVotre candidature à « {program.title} » a été {label}.\n{payload.notes}\n\nL'équipe admissions IIT / ISB",
        )
    db.commit()
    return {"id": pr.id, "status": pr.status}


# ---------------------------------------------------------------------------
# Interview slots & appointments
# ---------------------------------------------------------------------------
class SlotIn(BaseModel):
    starts_at: datetime
    ends_at: datetime
    location: str = "IIT Sfax — Bureau des admissions"


@router.get("/slots")
def staff_slots(user: User = Depends(require_staff), db: Session = Depends(get_db)) -> list[dict]:
    slots = db.scalars(select(AppointmentSlot).order_by(AppointmentSlot.starts_at)).all()
    return [{"id": s.id, "starts_at": s.starts_at, "ends_at": s.ends_at, "location": s.location, "is_available": s.is_available, "advisor_id": s.advisor_id} for s in slots]


@router.post("/slots", status_code=status.HTTP_201_CREATED)
def create_slot(payload: SlotIn, user: User = Depends(require_interviewer), db: Session = Depends(get_db)) -> dict:
    if payload.ends_at <= payload.starts_at:
        raise AppError(400, "INVALID_SLOT", "La fin doit être après le début.")
    slot = AppointmentSlot(advisor_id=user.id, starts_at=payload.starts_at, ends_at=payload.ends_at, location=payload.location)
    db.add(slot)
    db.commit()
    return {"id": slot.id}


class InviteIn(BaseModel):
    pre_registration_id: int
    slot_id: int


@router.post("/appointments/invite", status_code=status.HTTP_201_CREATED)
def invite(payload: InviteIn, user: User = Depends(require_interviewer), db: Session = Depends(get_db)) -> dict:
    pr = db.get(PreRegistration, payload.pre_registration_id)
    if not pr:
        raise AppError(404, "PREREG_NOT_FOUND", "Dossier introuvable.")
    appt = book_slot(db, db.get(User, pr.user_id), payload.slot_id, pr)
    db.commit()
    return {"id": appt.id}


@router.get("/appointments")
def list_appointments(user: User = Depends(require_staff), db: Session = Depends(get_db)) -> list[dict]:
    rows = db.execute(
        select(Appointment, AppointmentSlot, User).join(AppointmentSlot, AppointmentSlot.id == Appointment.slot_id)
        .join(User, User.id == Appointment.user_id).order_by(AppointmentSlot.starts_at)
    ).all()
    out = []
    for appt, slot, cand in rows:
        pr = db.get(PreRegistration, appt.pre_registration_id) if appt.pre_registration_id else None
        program = db.get(Program, pr.program_id) if pr else None
        out.append({
            "id": appt.id, "starts_at": slot.starts_at, "location": slot.location, "status": appt.status, "outcome": appt.outcome,
            "interviewer_notes": appt.interviewer_notes, "candidate": cand.full_name, "pre_registration_id": appt.pre_registration_id,
            "program": program.title if program else None,
        })
    return out


class OutcomeIn(BaseModel):
    outcome: str = Field(pattern="^(PENDING|PASSED|FAILED|NEEDS_INFO)$")
    interviewer_notes: str = ""
    forward: bool = False


@router.patch("/appointments/{appointment_id}")
def record_outcome(appointment_id: int, payload: OutcomeIn, user: User = Depends(require_interviewer), db: Session = Depends(get_db)) -> dict:
    appt = db.get(Appointment, appointment_id)
    if not appt:
        raise AppError(404, "APPOINTMENT_NOT_FOUND", "Rendez-vous introuvable.")
    appt.outcome, appt.interviewer_notes = payload.outcome, payload.interviewer_notes
    if payload.outcome != "PENDING":
        appt.status = "DONE"
    pr = db.get(PreRegistration, appt.pre_registration_id) if appt.pre_registration_id else None
    if pr and payload.outcome in ("PASSED", "FAILED"):
        pr.status = "INTERVIEWED"
    if pr and payload.outcome == "NEEDS_INFO":
        cand = db.get(User, pr.user_id)
        send_email(db, user=cand, kind="REMINDER", pre_registration_id=pr.id, subject="Complément d'information demandé",
                   body=f"Bonjour {cand.full_name},\n\nSuite à votre entretien, la commission souhaite un complément :\n{payload.interviewer_notes}\n\nMerci de répondre à cet e-mail.")
    if pr and payload.forward:
        db.add(HumanTask(kind="VALIDATE_RECOMMENDATION", assigned_role="RESPONSIBLE", pre_registration_id=pr.id, user_id=pr.user_id,
                         reason=f"Dossier transmis après entretien (résultat {payload.outcome}) : décision finale à prendre."))
    db.commit()
    return {"id": appt.id, "outcome": appt.outcome}


# ---------------------------------------------------------------------------
# Human-in-the-loop tasks
# ---------------------------------------------------------------------------
@router.get("/tasks")
def list_tasks(only_open: bool = True, user: User = Depends(require_staff), db: Session = Depends(get_db)) -> list[dict]:
    stmt = select(HumanTask).order_by(HumanTask.id.desc())
    if only_open:
        stmt = stmt.where(HumanTask.status == "OPEN")
    scope = _scope(user)
    if scope:
        stmt = stmt.where((HumanTask.institution_code == scope) | (HumanTask.institution_code.is_(None)))
    tasks = db.scalars(stmt).all()
    return [{"id": t.id, "kind": t.kind, "assigned_role": t.assigned_role, "institution": t.institution_code, "reason": t.reason,
             "status": t.status, "resolution": t.resolution, "conversation_id": t.conversation_id,
             "pre_registration_id": t.pre_registration_id, "created_at": t.created_at} for t in tasks]


class ResolveIn(BaseModel):
    resolution: str = ""


@router.post("/tasks/{task_id}/resolve")
def resolve_task(task_id: int, payload: ResolveIn, user: User = Depends(require_staff), db: Session = Depends(get_db)) -> dict:
    task = db.get(HumanTask, task_id)
    if not task:
        raise AppError(404, "TASK_NOT_FOUND", "Tâche introuvable.")
    task.status, task.resolution = "DONE", payload.resolution
    if task.conversation_id and payload.resolution:
        db.add(Message(conversation_id=task.conversation_id, sender="ASSISTANT", content=f"👤 Réponse d'un conseiller : {payload.resolution}", language="fr", intent="human"))
    db.commit()
    return {"id": task.id, "status": task.status}


# ---------------------------------------------------------------------------
# Dashboard (direction + responsibles)
# ---------------------------------------------------------------------------
@router.get("/dashboard")
def dashboard(user: User = Depends(require_staff), db: Session = Depends(get_db)) -> dict:
    n_conv = db.scalar(select(func.count(Conversation.id))) or 0
    n_conv_active = db.scalar(select(func.count(func.distinct(Message.conversation_id)))) or 0
    n_reco_conv = db.scalar(select(func.count(func.distinct(Recommendation.conversation_id)))) or 0
    pr_rows = db.execute(
        select(PreRegistration.status, Institution.code, Program.title, Program.id)
        .join(Program, Program.id == PreRegistration.program_id).join(Institution, Institution.id == Program.institution_id)
    ).all()
    statuses = Counter(r[0] for r in pr_rows)
    n_prereg = len(pr_rows)
    reached_interview = sum(statuses[s] for s in ("INTERVIEW_SCHEDULED", "INTERVIEWED", "ACCEPTED", "ENROLLED"))
    n_enrolled = statuses["ENROLLED"]
    demand = Counter(r[2] for r in pr_rows)
    reco_demand = Counter(
        title for (title,) in db.execute(select(Program.title).join(Recommendation, Recommendation.program_id == Program.id)).all()
    )
    by_inst = Counter(r[1] for r in pr_rows)
    reco_inst = Counter(
        code for (code,) in db.execute(
            select(Institution.code).join(Program, Program.institution_id == Institution.id).join(Recommendation, Recommendation.program_id == Program.id)
        ).all()
    )
    traces = db.scalars(select(AgentTrace)).all()
    n_traces = len(traces)
    lang_dist = Counter(t.language for t in traces)
    intent_dist = Counter(t.intent for t in traces)
    action_dist = Counter(t.action for t in traces)
    latencies = sorted(t.latency_ms for t in traces)
    escalations = sum(1 for t in traces if t.action == "escalate" or "escalate" in (t.path_json or []))
    open_tasks = db.scalar(select(func.count(HumanTask.id)).where(HumanTask.status == "OPEN")) or 0
    qcm_scores = [float(s) for (s,) in db.execute(select(Interview.score).where(Interview.score.is_not(None))).all()]

    def rate(a: int, b: int) -> float:
        return round(100 * a / b, 1) if b else 0.0

    return {
        "funnel": [
            {"stage": "Visiteurs (conversations)", "count": n_conv},
            {"stage": "Conversations actives", "count": n_conv_active},
            {"stage": "Orientation proposée", "count": n_reco_conv},
            {"stage": "Préinscriptions", "count": n_prereg},
            {"stage": "Entretiens", "count": reached_interview},
            {"stage": "Inscriptions", "count": n_enrolled},
        ],
        "conversion": {
            "visitor_to_prereg": rate(n_prereg, n_conv_active),
            "prereg_to_interview": rate(reached_interview, n_prereg),
            "interview_to_enrolled": rate(n_enrolled, reached_interview),
        },
        "statuses": dict(statuses),
        "demand_by_program": demand.most_common(10),
        "recommended_programs": reco_demand.most_common(10),
        "institutions": {"pre_registrations": dict(by_inst), "recommendations": dict(reco_inst)},
        "pending": {
            "waiting_qcm": statuses["SUBMITTED"], "waiting_interview_booking": statuses["QCM_DONE"],
            "waiting_decision": statuses["INTERVIEWED"], "abandoned": statuses["ABANDONED"], "open_human_tasks": open_tasks,
        },
        "agent": {
            "turns": n_traces,
            "languages": dict(lang_dist),
            "intents": dict(intent_dist.most_common(12)),
            "actions": dict(action_dist),
            "latency_ms_p50": latencies[len(latencies) // 2] if latencies else 0,
            "latency_ms_p95": latencies[int(len(latencies) * 0.95)] if latencies else 0,
            "escalation_rate": rate(escalations, n_traces),
            "llm_usage_rate": rate(sum(1 for t in traces if t.used_llm), n_traces),
            "errors": sum(1 for t in traces if t.error),
        },
        "qcm": {"count": len(qcm_scores), "average": round(sum(qcm_scores) / len(qcm_scores), 1) if qcm_scores else None},
    }
