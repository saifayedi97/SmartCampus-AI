"""Email notifications (SMTP when configured, otherwise stored in the outbox) + ICS invitations."""

import logging
import smtplib
from datetime import UTC, datetime
from email.message import EmailMessage

from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.users import Notification, User

log = logging.getLogger(__name__)


def build_ics(uid: str, starts_at: datetime, ends_at: datetime, summary: str, location: str, description: str) -> str:
    fmt = "%Y%m%dT%H%M%SZ"

    def utc(dt: datetime) -> str:
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=UTC)
        return dt.astimezone(UTC).strftime(fmt)

    return "\r\n".join(
        [
            "BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//SmartCampus AI//FR", "METHOD:REQUEST", "BEGIN:VEVENT",
            f"UID:{uid}@smartcampus.tn", f"DTSTAMP:{utc(datetime.now(UTC))}", f"DTSTART:{utc(starts_at)}",
            f"DTEND:{utc(ends_at)}", f"SUMMARY:{summary}", f"LOCATION:{location}",
            "DESCRIPTION:" + description.replace("\n", "\\n"), "END:VEVENT", "END:VCALENDAR", "",
        ]
    )


def send_email(
    db: Session,
    *,
    user: User,
    kind: str,
    subject: str,
    body: str,
    pre_registration_id: int | None = None,
    ics: str | None = None,
) -> Notification:
    notif = Notification(
        user_id=user.id, pre_registration_id=pre_registration_id, kind=kind, to_email=user.email,
        subject=subject, body=body, status="OUTBOX",
    )
    db.add(notif)
    if settings.smtp_host:
        msg = EmailMessage()
        msg["From"], msg["To"], msg["Subject"] = settings.smtp_from, user.email, subject
        msg.set_content(body)
        if ics:
            msg.add_attachment(ics.encode(), maintype="text", subtype="calendar", filename="entretien.ics")
        try:
            with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=15) as smtp:
                if settings.smtp_use_tls:
                    smtp.starttls()
                if settings.smtp_user:
                    smtp.login(settings.smtp_user, settings.smtp_password)
                smtp.send_message(msg)
            notif.status = "SENT"
        except Exception as exc:  # noqa: BLE001
            log.warning("SMTP send failed: %s", exc)
            notif.status, notif.error = "FAILED", str(exc)
    db.flush()
    return notif
