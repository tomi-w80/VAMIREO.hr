"""Persönlicher Bereich: Benachrichtigungen (Glocke, TA-K03) und Auswahllisten ohne Personendaten."""

import uuid
from datetime import datetime

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.authn.deps import authenticated
from app.authz.principal import Principal
from app.core.errors import bad_request
from app.core.time import utcnow
from app.db.session import get_db
from app.models import Location, Notification, OrgUnit
from app.services import notifications as notes

router = APIRouter(tags=["Arbeitsbereich"])
_user = authenticated()


class NotificationOut(BaseModel):
    id: uuid.UUID
    type: str
    text: str
    link: str | None
    read_at: datetime | None
    created_at: datetime


@router.get("/notifications", response_model=list[NotificationOut])
def notifications(principal: Principal = Depends(_user), db: Session = Depends(get_db)) -> list[NotificationOut]:
    rows = db.execute(
        select(Notification)
        .where(Notification.user_id == principal.user.id)
        .order_by(Notification.created_at.desc())
        .limit(100)
    ).scalars()
    return [NotificationOut.model_validate(n, from_attributes=True) for n in rows]


@router.post("/notifications/read", status_code=204)
def mark_read(
    ids: list[uuid.UUID] | None = None, principal: Principal = Depends(_user), db: Session = Depends(get_db)
) -> None:
    stmt = update(Notification).where(Notification.user_id == principal.user.id, Notification.read_at.is_(None))
    if ids:
        stmt = stmt.where(Notification.id.in_(ids))
    db.execute(stmt.values(read_at=utcnow()))
    db.commit()


class UnitOption(BaseModel):
    id: uuid.UUID
    name: str
    type: str
    parent_id: uuid.UUID | None
    path: str


class LocationOption(BaseModel):
    id: uuid.UUID
    name: str


@router.get("/lookups/org-units", response_model=list[UnitOption])
def org_units(_: Principal = Depends(_user), db: Session = Depends(get_db)) -> list[UnitOption]:
    """Aktive Organisationseinheiten für Auswahlfelder (keine personenbezogenen Daten)."""
    rows = db.execute(select(OrgUnit).where(OrgUnit.active.is_(True)).order_by(OrgUnit.path)).scalars()
    return [UnitOption(id=u.id, name=u.name, type=u.type, parent_id=u.parent_id, path=u.path) for u in rows]


@router.get("/lookups/locations", response_model=list[LocationOption])
def locations(_: Principal = Depends(_user), db: Session = Depends(get_db)) -> list[LocationOption]:
    rows = db.execute(select(Location).where(Location.active.is_(True)).order_by(Location.name)).scalars()
    return [LocationOption(id=loc.id, name=loc.name) for loc in rows]


class MailPreferenceOut(BaseModel):
    type: str
    label: str
    enabled: bool


class MailPreferenceIn(BaseModel):
    type: str
    enabled: bool


@router.get("/notification-mail", response_model=list[MailPreferenceOut])
def mail_preferences(principal: Principal = Depends(_user), db: Session = Depends(get_db)) -> list[MailPreferenceOut]:
    """Benachrichtigungen zusätzlich per E-Mail, je Art (TA-M08)."""
    prefs = notes.mail_preferences(db, principal.user.id)
    return [MailPreferenceOut(type=t, label=notes.MAILABLE_TYPES[t], enabled=v) for t, v in prefs.items()]


@router.put("/notification-mail", response_model=list[MailPreferenceOut])
def set_mail_preference(
    body: MailPreferenceIn, principal: Principal = Depends(_user), db: Session = Depends(get_db)
) -> list[MailPreferenceOut]:
    if body.type not in notes.MAILABLE_TYPES:
        raise bad_request("Für diese Art gibt es keine E-Mail-Benachrichtigung.")
    notes.set_mail_preference(db, principal.user.id, body.type, body.enabled)
    db.commit()
    return mail_preferences(principal, db)
