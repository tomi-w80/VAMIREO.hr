import logging
from datetime import timedelta
from typing import Any, cast

from sqlalchemy import CursorResult, Result, delete, or_, update

from app.core.time import utcnow
from app.db.session import get_sessionmaker
from app.models import LoginAttempt, UserSession
from app.services.ldap_sessions import revalidate_due_sessions
from app.workers.celery_app import celery_app

log = logging.getLogger(__name__)

LOGIN_ATTEMPT_RETENTION = timedelta(days=30)  # docs/DATENMODELL.md
ENDED_SESSION_RETENTION = timedelta(days=7)


def _rowcount(result: Result[Any]) -> int:
    return cast("CursorResult[Any]", result).rowcount or 0


@celery_app.task(name="hr.ldap_revalidate")
def ldap_revalidate() -> dict[str, int]:
    with get_sessionmaker()() as db:
        counts = revalidate_due_sessions(db)
    if counts["revoked"] or counts["unavailable"]:
        log.info("LDAP-Nachprüfung", extra={"counts": counts})
    return counts


@celery_app.task(name="hr.sessions_cleanup")
def sessions_cleanup() -> int:
    now = utcnow()
    with get_sessionmaker()() as db:
        db.execute(
            update(UserSession)
            .where(
                UserSession.state.in_(("active", "suspended")),
                or_(UserSession.idle_expires_at < now, UserSession.absolute_expires_at < now),
            )
            .values(state="expired")
        )
        removed = _rowcount(
            db.execute(
                delete(UserSession).where(
                    UserSession.state.in_(("expired", "revoked")),
                    UserSession.absolute_expires_at < now - ENDED_SESSION_RETENTION,
                )
            )
        )
        db.commit()
    return removed


@celery_app.task(name="hr.login_attempts_cleanup")
def login_attempts_cleanup() -> int:
    with get_sessionmaker()() as db:
        removed = _rowcount(
            db.execute(delete(LoginAttempt).where(LoginAttempt.created_at < utcnow() - LOGIN_ATTEMPT_RETENTION))
        )
        db.commit()
    return removed


@celery_app.task(name="hr.mail_dispatch")
def mail_dispatch() -> dict[str, int]:
    from app.services.outbox import dispatch_due

    with get_sessionmaker()() as db:
        counts = dispatch_due(db)
    if counts["retry"] or counts["failed"]:
        log.warning("E-Mail-Versand mit Fehlern", extra={"counts": counts})
    return counts


@celery_app.task(name="hr.release_notify")
def release_notify() -> dict[str, object]:
    """Update-Mitteilung an alle Mitarbeitenden, einmal je Version (idempotent)."""
    from app.services import release_notes

    with get_sessionmaker()() as db:
        return release_notes.notify(db)


@celery_app.task(name="hr.cases_recompute")
def cases_recompute() -> dict[str, int]:
    """Täglich (§5.1): Fälle mit den Profilzuordnungen abgleichen, Fristen und Ampeln neu berechnen."""
    from app.services import audit, cases

    with get_sessionmaker()() as db:
        result = cases.sync_all(db, audit.SYSTEM)
        db.commit()
    log.info("Fristen neu berechnet", extra={"counts": result})
    return result


@celery_app.task(name="hr.reminders_daily")
def reminders_daily() -> dict[str, int]:
    """Wiedervorlagen (§5.1): Benachrichtigung bei Erreichen einer Erinnerungsstufe, Überschreitung und
    Versandfehlern; wöchentliche Zusammenfassung per E-Mail. Ohne Namen oder Anlässe in Texten (TA-BN02)."""
    from app.services import reminders

    with get_sessionmaker()() as db:
        result = reminders.run(db)
        db.commit()
    return result


@celery_app.task(name="hr.notifications_purge")
def notifications_purge() -> int:
    from app.services import notifications
    from app.services.settings import get_system_settings

    with get_sessionmaker()() as db:
        removed = notifications.purge_read(db, get_system_settings(db).notification_retention_days)
        db.commit()
    return removed


@celery_app.task(name="hr.retention_daily")
def retention_daily() -> dict[str, int]:
    """Löschkonzept: nach freigegebenen Fristen Inhalte von Schreiben, Versandnachweise, Bescheinigungsdateien und
    Importprotokolle entfernen. Die Vorsorgekartei wird nicht automatisch gelöscht (Löschprüfung durch HR)."""
    from app.services import retention

    with get_sessionmaker()() as db:
        return retention.run_daily(db)
