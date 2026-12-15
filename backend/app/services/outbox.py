"""Transaktionale Outbox für E-Mails (TA-M03, TA-M04).

Versandaufträge werden in derselben Transaktion wie der fachliche Vorgang gespeichert. Ein Worker
übergibt sie an SMTP; Fehler führen zu begrenzten, gestaffelten Wiederholungen. Nach dem letzten
Versuch bleibt die Nachricht `fehlgeschlagen` sichtbar und die Administration erhält einen Hinweis.
Der Anwendungsbereich ruft nur `queue_mail` bzw. `enqueue` auf und baut keine eigene SMTP-Verbindung.
"""

import logging
import uuid
from datetime import datetime, timedelta

from sqlalchemy import or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.time import utcnow
from app.models import EmailMessage
from app.services import audit, notifications, smtp, templates
from app.services.templates import Rendered

log = logging.getLogger(__name__)

BACKOFF = (timedelta(minutes=1), timedelta(minutes=5), timedelta(minutes=15), timedelta(hours=1), timedelta(hours=4))
LEASE = timedelta(minutes=5)
BATCH = 20


def _message_id(from_address: str) -> str:
    domain = from_address.rsplit("@", 1)[-1] if "@" in from_address else "vamireo-hr.invalid"
    return f"<{uuid.uuid4()}@{domain}>"


def enqueue(
    db: Session,
    *,
    idempotency_key: str,
    to_address: str,
    rendered: Rendered,
    audience: str,
    related: tuple[str, uuid.UUID] | None = None,
    recipient_user_id: uuid.UUID | None = None,
    created_by_user_id: uuid.UUID | None = None,
    attachment: tuple[str, str, bytes] | None = None,
) -> uuid.UUID | None:
    """Legt einen Versandauftrag an. Ein bereits vorhandener Schlüssel erzeugt keinen zweiten Auftrag."""
    cfg = smtp.get_config(db)
    new_id = uuid.uuid4()
    inserted = db.execute(
        insert(EmailMessage)
        .values(
            id=new_id,
            idempotency_key=idempotency_key,
            related_type=related[0] if related else None,
            related_id=related[1] if related else None,
            recipient_user_id=recipient_user_id,
            audience=audience,
            template_key=rendered.template_key,
            template_version=rendered.template_version,
            to_address=to_address,
            subject=rendered.subject,
            body_text=rendered.body,
            status="ausstehend",
            attempts=0,
            max_attempts=cfg.max_attempts,
            next_attempt_at=utcnow(),
            message_id_header=_message_id(cfg.from_address),
            created_by_user_id=created_by_user_id,
            attachment_name=attachment[0] if attachment else None,
            attachment_mime=attachment[1] if attachment else None,
            attachment_data=attachment[2] if attachment else None,
        )
        .on_conflict_do_nothing(index_elements=[EmailMessage.idempotency_key])
        .returning(EmailMessage.id)
    ).scalar_one_or_none()
    return inserted


def queue_mail(
    db: Session,
    template_key: str,
    recipient: str,
    context: dict[str, str | None],
    related_object: tuple[str, uuid.UUID] | None = None,
    *,
    idempotency_key: str,
    recipient_user_id: uuid.UUID | None = None,
) -> uuid.UUID | None:
    """Schnittstelle für den Anwendungsbereich (TA-M04): Vorlage rendern und Versandauftrag ablegen."""
    tpl = templates.render(db, template_key, context)
    audience = "intern" if recipient_user_id else "extern"
    return enqueue(
        db,
        idempotency_key=idempotency_key,
        to_address=recipient,
        rendered=tpl,
        audience=audience,
        related=related_object,
        recipient_user_id=recipient_user_id,
    )


def _claim(db: Session, now: datetime) -> list[EmailMessage]:
    rows = list(
        db.execute(
            select(EmailMessage)
            .where(
                or_(
                    (EmailMessage.status == "ausstehend") & (EmailMessage.next_attempt_at <= now),
                    (EmailMessage.status == "wird_gesendet") & (EmailMessage.lease_until < now),
                )
            )
            .order_by(EmailMessage.next_attempt_at)
            .limit(BATCH)
            .with_for_update(skip_locked=True)
        ).scalars()
    )
    for msg in rows:
        msg.status = "wird_gesendet"
        msg.lease_until = now + LEASE
    db.commit()
    return rows


def _failed(db: Session, msg: EmailMessage, error: str, now: datetime) -> None:
    msg.attempts += 1
    msg.last_error = error
    msg.lease_until = None
    if msg.attempts >= msg.max_attempts:
        msg.status = "fehlgeschlagen"
        msg.next_attempt_at = None
        notifications.notify_permission_holders(
            db,
            "system.smtp.manage",
            type="versand_fehlgeschlagen",
            text="Eine E-Mail konnte nach mehreren Versuchen nicht zugestellt werden.",
            link="/sys/smtp",
            dedup_key=f"mail-failed:{msg.id}",
        )
        audit.record(
            db,
            "email.failed",
            audit.SYSTEM,
            object_type="email_message",
            object_id=msg.id,
            details={"attempts": msg.attempts, "template": msg.template_key},
            system=True,
        )
    else:
        msg.status = "ausstehend"
        msg.next_attempt_at = now + BACKOFF[min(msg.attempts - 1, len(BACKOFF) - 1)]


def dispatch_due(db: Session) -> dict[str, int]:
    """Übergibt fällige Nachrichten an SMTP. Bei deaktiviertem SMTP bleiben sie unverändert ausstehend."""
    counts = {"sent": 0, "retry": 0, "failed": 0}
    cfg = smtp.get_config(db)
    if not cfg.enabled:
        db.rollback()
        return counts
    for msg in _claim(db, utcnow()):
        try:
            smtp.send(
                cfg,
                smtp.OutgoingMail(
                    msg.to_address,
                    msg.subject,
                    msg.body_text,
                    msg.message_id_header,
                    attachment=(msg.attachment_name, msg.attachment_mime, msg.attachment_data)
                    if msg.attachment_name and msg.attachment_mime and msg.attachment_data
                    else None,
                ),
            )
        except smtp.SmtpError as exc:
            _failed(db, msg, str(exc), utcnow())
            counts["failed" if msg.status == "fehlgeschlagen" else "retry"] += 1
        else:
            msg.status = "an_smtp_uebergeben"
            msg.handed_over_at = utcnow()
            msg.attempts += 1
            msg.lease_until = None
            msg.last_error = None
            counts["sent"] += 1
        _notify_related(db, msg)
        db.commit()
    return counts


def _notify_related(db: Session, msg: EmailMessage) -> None:
    """Gibt das Versandergebnis an den fachlichen Vorgang weiter (z. B. Schreiben → versandt/Versandfehler)."""
    if msg.related_type == "letter" and msg.status in ("an_smtp_uebergeben", "fehlgeschlagen"):
        from app.services import letters

        letters.on_mail_result(db, msg)


def requeue(db: Session, msg: EmailMessage) -> None:
    """Manuelle Wiederaufnahme einer fehlgeschlagenen Nachricht (neue Versuchsreihe)."""
    msg.status = "ausstehend"
    msg.attempts = 0
    msg.next_attempt_at = utcnow()
    msg.last_error = None
