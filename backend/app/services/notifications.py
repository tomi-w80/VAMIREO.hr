"""Benachrichtigungen über die Glocke (TA-BN01–BN03)."""

import uuid
from datetime import timedelta

from sqlalchemy import delete, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.time import berlin_today, utcnow
from app.models import Notification, RolePermission, User, UserRoleAssignment


def notify(db: Session, user_id: uuid.UUID, *, type: str, text: str, link: str | None, dedup_key: str) -> None:
    """Legt eine Benachrichtigung an; derselbe `dedup_key` erzeugt keine zweite (idempotent)."""
    db.execute(
        insert(Notification)
        .values(id=uuid.uuid4(), user_id=user_id, type=type, text=text[:500], link=link, dedup_key=dedup_key[:150])
        .on_conflict_do_nothing(constraint="uq_notifications_dedup")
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
