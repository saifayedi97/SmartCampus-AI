"""Agentic follow-up ("relance agentique").

Rules (all configurable in settings):
  * SUBMITTED, QCM not taken, inactive for N days      -> QCM reminder email
  * QCM_DONE, no interview booked, inactive for N days -> booking reminder with next slots
  * INTERVIEW_SCHEDULED, interview within 24h          -> day-before reminder (once)
  * after `followup_max_reminders` unanswered reminders -> escalate to a human advisor (HumanTask)
The agent only sends messages allowed by these rules; it never changes an admission decision.
"""

from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.llm import chat
from app.core.config import settings
from app.models.catalog import Program
from app.models.users import Appointment, AppointmentSlot, Notification, PreRegistration, User
from app.services.notifications import send_email
from app.services.workflow import available_slots, open_human_task, program_institution


def _aware(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)


def _personalise(base: str, user: User, program: Program) -> str:
    """Optionally let the LLM warm up the reminder; never changes facts (falls back to the template)."""
    rewritten = chat(
        [
            {"role": "system", "content": "Reformule cet e-mail de relance de façon chaleureuse et brève, en français, sans ajouter d'information."},
            {"role": "user", "content": base},
        ],
        max_tokens=350,
    )
    return rewritten or base


def run_followup(db: Session, now: datetime | None = None) -> dict:
    now = now or datetime.now(UTC)
    inactivity = timedelta(days=settings.followup_inactivity_days)
    stats = {"reminders": 0, "escalations": 0, "interview_reminders": 0}

    preregs = db.scalars(select(PreRegistration).where(PreRegistration.status.in_(("SUBMITTED", "QCM_DONE", "INTERVIEW_SCHEDULED")))).all()
    for pr in preregs:
        user = db.get(User, pr.user_id)
        program = db.get(Program, pr.program_id)
        if not user or not program:
            continue
        inst = program_institution(db, program)

        if pr.status == "INTERVIEW_SCHEDULED":
            appt = db.scalar(select(Appointment).where(Appointment.pre_registration_id == pr.id, Appointment.status == "CONFIRMED"))
            slot = db.get(AppointmentSlot, appt.slot_id) if appt else None
            if slot and timedelta(0) < _aware(slot.starts_at) - now <= timedelta(hours=24):
                already = db.scalar(
                    select(Notification).where(Notification.pre_registration_id == pr.id, Notification.kind == "REMINDER", Notification.subject.like("Rappel : entretien%"))
                )
                if not already:
                    send_email(
                        db, user=user, kind="REMINDER", pre_registration_id=pr.id,
                        subject="Rappel : entretien demain",
                        body=f"Bonjour {user.full_name},\n\nPetit rappel : votre entretien pour « {program.title} » a lieu le "
                        f"{slot.starts_at.strftime('%d/%m/%Y à %H:%M')} ({slot.location}).\n\nÀ bientôt !",
                    )
                    stats["interview_reminders"] += 1
            continue

        if now - _aware(pr.last_activity_at) < inactivity * (pr.reminders_sent + 1):
            continue

        if pr.reminders_sent >= settings.followup_max_reminders:
            open_human_task(
                db, kind="INACTIVE_CANDIDATE", pre_registration_id=pr.id, user_id=user.id, institution_code=inst,
                reason=f"{user.full_name} ne répond plus après {pr.reminders_sent} relances (statut {pr.status}, formation {program.title}). Appel conseiller recommandé.",
            )
            stats["escalations"] += 1
            continue

        if pr.status == "SUBMITTED":
            subject = f"Votre QCM pour « {program.title} » vous attend"
            body = (
                f"Bonjour {user.full_name},\n\nVotre préinscription à « {program.title} » est bien enregistrée. "
                "Il ne vous reste plus qu'à passer votre QCM personnalisé (≈10 minutes) dans votre espace candidat "
                "pour que nous puissions planifier votre entretien.\n\nBesoin d'aide ? Répondez simplement à cet e-mail."
            )
        else:
            slots = available_slots(db, limit=3)
            slot_txt = "\n".join(f"  • {s.starts_at.strftime('%d/%m/%Y %H:%M')} — {s.location}" for s in slots) or "  (nouveaux créneaux très bientôt)"
            subject = "Réservez votre entretien d'admission"
            body = (
                f"Bonjour {user.full_name},\n\nBravo pour votre QCM ! Prochaine étape : réserver votre entretien pour « {program.title} ».\n"
                f"Prochains créneaux disponibles :\n{slot_txt}\n\nRéservez depuis votre espace candidat ou via le chat SmartCampus AI."
            )
        send_email(db, user=user, kind="REMINDER", pre_registration_id=pr.id, subject=subject, body=_personalise(body, user, program))
        pr.reminders_sent += 1
        stats["reminders"] += 1

    db.commit()
    return stats
