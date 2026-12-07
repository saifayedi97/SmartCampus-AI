"""Business workflow shared by the agent tools and the REST API:
pre-registration -> targeted QCM -> interview appointment -> decision.
Every state change is driven by explicit rules; final admission decisions are human-only.
"""

import secrets
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.qcm import generate_qcm, grade_qcm
from app.core.errors import AppError
from app.core.security import LOGIN_LINK_DAYS, create_login_link, hash_password
from app.models.catalog import Institution, Program
from app.models.users import (
    Appointment,
    AppointmentSlot,
    CandidateProfile,
    HumanTask,
    Interview,
    PreRegistration,
    User,
)
from app.services.notifications import build_ics, send_email

ACTIVE_STATUSES = ("DRAFT", "SUBMITTED", "QCM_DONE", "INTERVIEW_SCHEDULED", "INTERVIEWED")


def now() -> datetime:
    return datetime.now(UTC)


def program_institution(db: Session, program: Program) -> str:
    inst = db.get(Institution, program.institution_id)
    return inst.code if inst else "IIT"


def upsert_profile(db: Session, user: User, profile: dict) -> CandidateProfile:
    cp = db.scalar(select(CandidateProfile).where(CandidateProfile.user_id == user.id))
    if cp is None:
        cp = CandidateProfile(user_id=user.id)
        db.add(cp)
    cp.education_level = profile.get("level") or cp.education_level
    cp.current_track = profile.get("bac_section") or cp.current_track
    cp.interests = ", ".join(profile.get("interests") or []) or cp.interests
    cp.career_goal = profile.get("career_goal") or cp.career_goal
    cp.constraints = ", ".join(profile.get("constraints") or []) or cp.constraints
    cp.data_json = {**(cp.data_json or {}), **profile}
    db.flush()
    return cp


def get_or_create_candidate(db: Session, full_name: str, email: str, phone: str) -> tuple[User, str | None, bool]:
    """Return (user, temporary_password_or_None, created)."""
    user = db.scalar(select(User).where(User.email == email.lower()))
    if user:
        return user, None, False
    temp_password = secrets.token_urlsafe(6)
    user = User(email=email.lower(), full_name=full_name, phone=phone, role="CANDIDATE", password_hash=hash_password(temp_password))
    db.add(user)
    db.flush()
    return user, temp_password, True


def create_pre_registration(
    db: Session,
    *,
    user: User,
    program: Program,
    profile: dict,
    consent: bool,
    conversation_id: int | None = None,
    temp_password: str | None = None,
    extra_form: dict | None = None,
) -> tuple[PreRegistration, Interview]:
    if not consent:
        raise AppError(400, "CONSENT_REQUIRED", "Le consentement explicite est obligatoire pour la préinscription.")
    existing = db.scalar(
        select(PreRegistration).where(
            PreRegistration.user_id == user.id,
            PreRegistration.program_id == program.id,
            PreRegistration.status.in_(ACTIVE_STATUSES),
        )
    )
    if existing:
        qcm = db.scalar(select(Interview).where(Interview.pre_registration_id == existing.id))
        if qcm is None:
            qcm = create_qcm(db, existing, program, profile)
        return existing, qcm

    upsert_profile(db, user, profile)
    prereg = PreRegistration(
        user_id=user.id,
        program_id=program.id,
        conversation_id=conversation_id,
        status="SUBMITTED",
        consent=True,
        form_data={"full_name": user.full_name, "email": user.email, "phone": user.phone, "profile": profile, **(extra_form or {})},
        submitted_at=now(),
        last_activity_at=now(),
    )
    db.add(prereg)
    db.flush()
    qcm = create_qcm(db, prereg, program, profile)

    link = create_login_link(user)
    access = (
        f"\nVotre compte candidat a été créé (identifiant : {user.email}).\n"
        f"Connexion directe à votre espace, valable {LOGIN_LINK_DAYS} jours :\n{link}\n"
        f"Vous pourrez y choisir votre mot de passe. Mot de passe provisoire, si besoin : {temp_password}\n"
        if temp_password
        else f"\nAccès direct à votre espace candidat (valable {LOGIN_LINK_DAYS} jours) :\n{link}\n"
    )
    send_email(
        db,
        user=user,
        kind="CONFIRMATION",
        pre_registration_id=prereg.id,
        subject=f"Confirmation de préinscription — {program.title}",
        body=(
            f"Bonjour {user.full_name},\n\nVotre préinscription n°{prereg.id} à la formation « {program.title} » "
            f"a bien été enregistrée.\n{access}\nÉtape suivante : passez votre QCM personnalisé ({len(qcm.questions_json)} questions, "
            "≈10 minutes) afin de préparer votre entretien avec la commission.\n\nL'équipe admissions IIT / ISB — SmartCampus AI"
        ),
    )
    return prereg, qcm


def create_qcm(db: Session, prereg: PreRegistration, program: Program, profile: dict) -> Interview:
    questions = generate_qcm(program.cycle, list(program.tags_json or []), profile, seed=prereg.id)
    qcm = Interview(user_id=prereg.user_id, program_id=program.id, pre_registration_id=prereg.id, questions_json=questions)
    db.add(qcm)
    db.flush()
    return qcm


def submit_qcm(db: Session, qcm: Interview, answers: dict[str, int]) -> dict:
    if qcm.status == "SUBMITTED":
        raise AppError(409, "QCM_ALREADY_SUBMITTED", "Ce QCM a déjà été soumis.")
    report = grade_qcm(qcm.questions_json, answers)
    qcm.answers_json = [{"id": k, "answer": v} for k, v in answers.items()]
    qcm.report_json, qcm.score, qcm.status, qcm.submitted_at = report, report["score"], "SUBMITTED", now()
    if qcm.pre_registration_id:
        prereg = db.get(PreRegistration, qcm.pre_registration_id)
        if prereg and prereg.status == "SUBMITTED":
            prereg.status = "QCM_DONE"
            prereg.last_activity_at = now()
            prereg.reminders_sent = 0
    db.flush()
    return report


def available_slots(db: Session, limit: int = 5) -> list[AppointmentSlot]:
    return list(
        db.scalars(
            select(AppointmentSlot)
            .where(AppointmentSlot.is_available.is_(True), AppointmentSlot.starts_at > now())
            .order_by(AppointmentSlot.starts_at)
            .limit(limit)
        ).all()
    )


def book_slot(db: Session, user: User, slot_id: int, prereg: PreRegistration | None) -> Appointment:
    # Row lock prevents double booking under concurrency (the unique slot_id constraint is the last guard).
    stmt = select(AppointmentSlot).where(AppointmentSlot.id == slot_id)
    if db.bind is not None and db.bind.dialect.name == "postgresql":
        stmt = stmt.with_for_update()
    slot = db.scalar(stmt)
    if not slot:
        raise AppError(404, "SLOT_NOT_FOUND", "Créneau introuvable.")
    if not slot.is_available or db.scalar(select(Appointment).where(Appointment.slot_id == slot.id)):
        raise AppError(409, "SLOT_TAKEN", "Ce créneau vient d'être réservé, choisissez-en un autre.")
    slot.is_available = False
    appt = Appointment(slot_id=slot.id, user_id=user.id, pre_registration_id=prereg.id if prereg else None)
    db.add(appt)
    if prereg:
        prereg.status = "INTERVIEW_SCHEDULED"
        prereg.last_activity_at = now()
        prereg.reminders_sent = 0
    db.flush()
    program = db.get(Program, prereg.program_id) if prereg else None
    when = slot.starts_at.strftime("%d/%m/%Y à %H:%M")
    send_email(
        db,
        user=user,
        kind="INVITATION",
        pre_registration_id=prereg.id if prereg else None,
        subject="Invitation à votre entretien d'admission",
        body=(
            f"Bonjour {user.full_name},\n\nVotre entretien d'admission"
            + (f" pour « {program.title} »" if program else "")
            + f" est confirmé le {when} — {slot.location}.\n\nMerci de vous munir des copies de vos diplômes et relevés de notes.\n\n"
            "L'équipe admissions IIT / ISB"
        ),
        ics=build_ics(f"appt-{appt.id}", slot.starts_at, slot.ends_at, "Entretien d'admission IIT/ISB", slot.location, "Entretien d'admission"),
    )
    return appt


def open_human_task(
    db: Session,
    *,
    kind: str,
    reason: str,
    user_id: int | None = None,
    conversation_id: int | None = None,
    pre_registration_id: int | None = None,
    institution_code: str | None = None,
    assigned_role: str = "RESPONSIBLE",
) -> HumanTask:
    existing = None
    if conversation_id or pre_registration_id:
        stmt = select(HumanTask).where(HumanTask.kind == kind, HumanTask.status == "OPEN")
        if conversation_id:
            stmt = stmt.where(HumanTask.conversation_id == conversation_id)
        else:
            stmt = stmt.where(HumanTask.pre_registration_id == pre_registration_id)
        existing = db.scalar(stmt)
    if existing:
        return existing
    task = HumanTask(
        kind=kind, reason=reason, user_id=user_id, conversation_id=conversation_id,
        pre_registration_id=pre_registration_id, institution_code=institution_code, assigned_role=assigned_role,
    )
    db.add(task)
    db.flush()
    return task
