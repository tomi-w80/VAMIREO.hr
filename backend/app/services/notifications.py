"""Benachrichtigungen über die Glocke (TA-BN01–BN03)."""

import uuid
from datetime import timedelta

from sqlalchemy import delete, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.time import berlin_today, utcnow
from app.models import Notification, NotificationMailPreference, RolePermission, User, UserRoleAssignment

#: Arten, die zusätzlich per E-Mail zugestellt werden können (TA-M08). Nicht enthalten sind
#: „versand_fehlgeschlagen“ (eine Mail über gescheiterten Mailversand würde selbst scheitern) und
#: „wiedervorlage“ (hat bereits eine eigene Sammel-E-Mail).
MAILABLE_TYPES: dict[str, str] = {
    "schreiben_versandfehler": "Ein Schreiben an Beschäftigte konnte nicht versendet werden",
}


def notify(db: Session, user_id: uuid.UUID, *, type: str, text: str, link: str | None, dedup_key: str) -> None:
    """Legt eine Benachrichtigung an; derselbe `dedup_key` erzeugt keine zweite (idempotent).

    Hat die Person für diese Art die E-Mail-Zustellung eingeschaltet, entsteht zusätzlich ein interner
    Versandauftrag. Der Text enthält keine Namen oder Vorsorgeanlässe, nur Referenzen.
    """
    new_id = db.execute(
        insert(Notification)
        .values(id=uuid.uuid4(), user_id=user_id, type=type, text=text[:500], link=link, dedup_key=dedup_key[:150])
        .on_conflict_do_nothing(constraint="uq_notifications_dedup")
        .returning(Notification.id)
    ).scalar_one_or_none()
    if new_id is None or type not in MAILABLE_TYPES:
        return
    wanted = db.execute(
        select(NotificationMailPreference.enabled).where(
            NotificationMailPreference.user_id == user_id, NotificationMailPreference.type == type
        )
    ).scalar_one_or_none()
    user = db.get(User, user_id)
    if not wanted or user is None or not user.is_active or not user.email:
        return
    from app.services import outbox
    from app.services.settings import get_system_settings
    from app.services.templates import Rendered

    base = get_system_settings(db).app_base_url or ""
    body = f"Guten Tag {user.display_name},\n\n{text}\n\n"
    body += f"Zur Anwendung: {base}{link or '/'}\n" if base else "Bitte öffnen Sie VAMIREO.hr.\n"
    body += "\nDiese E-Mail können Sie unter „Mein Konto“ abbestellen.\n"
    outbox.enqueue(
        db,
        idempotency_key=f"notification:{new_id}",
        to_address=user.email,
        rendered=Rendered(f"VAMIREO.hr: {MAILABLE_TYPES[type]}", body, f"benachrichtigung_{type}", 1),
        audience="intern",
        recipient_user_id=user.id,
    )


def mail_preferences(db: Session, user_id: uuid.UUID) -> dict[str, bool]:
    rows = dict(
        db.execute(
            select(NotificationMailPreference.type, NotificationMailPreference.enabled).where(
                NotificationMailPreference.user_id == user_id
            )
        ).all()
    )
    return {t: bool(rows.get(t, False)) for t in MAILABLE_TYPES}


def set_mail_preference(db: Session, user_id: uuid.UUID, type: str, enabled: bool) -> None:
    db.execute(
        insert(NotificationMailPreference)
        .values(id=uuid.uuid4(), user_id=user_id, type=type, enabled=enabled)
        .on_conflict_do_update(constraint="uq_notification_mail_preferences", set_={"enabled": enabled})
    )


def holders_of(db: Session, permission: str) -> list[User]:
    today = berlin_today()
    return list(
        db.execute(
            select(User)
            .join(UserRoleAssignment, UserRoleAssignment.user_id == User.id)
            .join(RolePermission, RolePermission.role_id == UserRoleAssignment.role_id)
            .where(
                User.is_active.is_(True),
                RolePermission.permission_key == permission,
                UserRoleAssignment.revoked_at.is_(None),
                or_(UserRoleAssignment.valid_until.is_(None), UserRoleAssignment.valid_until >= today),
            )
            .distinct()
        ).scalars()
    )


def notify_permission_holders(
    db: Session, permission: str, *, type: str, text: str, link: str | None, dedup_key: str
) -> int:
    users = holders_of(db, permission)
    for user in users:
        notify(db, user.id, type=type, text=text, link=link, dedup_key=dedup_key)
    return len(users)


def purge_read(db: Session, days: int) -> int:
    """Gelesene Benachrichtigungen nach Frist löschen (TA-BN03)."""
    result = db.execute(
        delete(Notification).where(
            Notification.read_at.is_not(None), Notification.read_at < utcnow() - timedelta(days=days)
        )
    )
    return int(getattr(result, "rowcount", 0) or 0)
