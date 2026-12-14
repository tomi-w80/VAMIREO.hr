"""Fachliche Einstellungen in der Datenbank (ohne Neustart wirksam)."""

import re
import uuid
from typing import Any

from pydantic import BaseModel, Field, field_validator
from sqlalchemy.orm import Session

from app.models import Setting


def contrast_with_white(color: str) -> float:
    """Kontrastverhältnis nach WCAG 2.2 zwischen #RRGGBB und Weiß."""

    def channel(c: int) -> float:
        x = c / 255
        return x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4

    r, g, b = (int(color[i : i + 2], 16) for i in (1, 3, 5))
    lum = 0.2126 * channel(r) + 0.7152 * channel(g) + 0.0722 * channel(b)
    return 1.05 / (lum + 0.05)


_URL_RE = r"https?://[A-Za-z0-9.\-]+(:[0-9]{1,5})?(/[A-Za-z0-9._~\-/]*)?"


class AppLink(BaseModel):
    """Querverweis zu einer anderen VAMIREO-Anwendung (TA-Q01–Q04)."""

    name: str = Field(min_length=1, max_length=60)
    url: str = Field(default="", max_length=200)
    order: int = Field(default=0, ge=0, le=999)

    @field_validator("name")
    @classmethod
    def _name(cls, v: str) -> str:
        return " ".join(v.split())

    @field_validator("url")
    @classmethod
    def _url(cls, v: str) -> str:
        v = v.strip().rstrip("/")
        if not v:
            return v
        if not re.fullmatch(_URL_RE, v):
            raise ValueError("Adresse im Format https://host[:port][/pfad] angeben")
        if v.startswith("http://") and not re.match(r"http://(localhost|127\.0\.0\.1)(:|/|$)", v):
            raise ValueError("Nur https-Adressen (im Testbetrieb auch http://localhost)")
        return v


class SystemSettings(BaseModel):
    session_idle_minutes: int = Field(default=30, ge=5, le=480)
    session_absolute_hours: int = Field(default=10, ge=1, le=24)
    local_lockout_threshold: int = Field(default=5, ge=3, le=20)
    local_lockout_minutes: int = Field(default=15, ge=1, le=1440)
    login_rate_limit_per_ip: int = Field(default=20, ge=5, le=1000)
    branding_primary_color: str = "#0069b4"
    # Öffentliche Basisadresse für Links in E-Mails, z. B. https://hr.example.de (TA-M08)
    app_base_url: str = Field(default="", max_length=200)
    organization_name: str = Field(default="Lebenshilfe Harzkreis-Quedlinburg gGmbH", min_length=1, max_length=200)
    # Stammdaten der Organisation (TA-O01): Kopfzeile, Absender in Schreiben und E-Mails
    organization_short_name: str = Field(default="", max_length=60)
    organization_street: str = Field(default="", max_length=200)
    organization_postal_code: str = Field(default="", max_length=20)
    organization_city: str = Field(default="", max_length=100)
    organization_phone: str = Field(default="", max_length=60)
    organization_email: str = Field(default="", max_length=200)
    organization_website: str = Field(default="", max_length=200)
    # Update-Mitteilung per E-Mail an alle Mitarbeitenden bei jeder neuen Version (TA-M07)
    release_mail_enabled: bool = True
    # Querverweise zu anderen VAMIREO-Anwendungen als Liste (TA-Q02)
    app_links: list[AppLink] = Field(default_factory=list, max_length=20)
    # Wöchentliche Wiedervorlage per E-Mail an die Personalabteilung (§5.1), nur Zählwerte
    reminder_digest_enabled: bool = True
    # Gelesene Benachrichtigungen löschen nach (TA-BN03)
    notification_retention_days: int = Field(default=90, ge=7, le=730)
    audit_retention_months: int = Field(default=24, ge=6, le=120)
    # Gültigkeit der QR-Codes in Schreiben (§7.2): Tage ab Termin bzw. Freigabe
    qr_validity_days: int = Field(default=90, ge=7, le=730)

    @field_validator("branding_primary_color")
    @classmethod
    def _color(cls, v: str) -> str:
        if not re.fullmatch(r"#[0-9a-fA-F]{6}", v):
            raise ValueError("Farbe im Format #RRGGBB angeben")
        return v.lower()

    @field_validator("app_base_url")
    @classmethod
    def _base_url(cls, v: str) -> str:
        v = v.strip().rstrip("/")
        if v and not re.fullmatch(_URL_RE, v):
            raise ValueError("Adresse im Format https://host[:port][/pfad] angeben")
        return v

    @field_validator("app_links")
    @classmethod
    def _links(cls, v: list[AppLink]) -> list[AppLink]:
        if len({link.name.lower() for link in v}) != len(v):
            raise ValueError("Jede Anwendung nur einmal eintragen")
        return sorted(v, key=lambda link: (link.order, link.name.lower()))


_KEY = "system"


def get_system_settings(db: Session) -> SystemSettings:
    row = db.get(Setting, _KEY)
    data: dict[str, Any] = row.value if row and isinstance(row.value, dict) else {}
    return SystemSettings.model_validate(data)


def get_system_settings_version(db: Session) -> int:
    row = db.get(Setting, _KEY)
    return row.version if row else 0


def save_system_settings(db: Session, new: SystemSettings, user_id: uuid.UUID | None) -> Setting:
    row = db.get(Setting, _KEY)
    if row is None:
        row = Setting(key=_KEY, value=new.model_dump(mode="json"), updated_by=user_id)
        db.add(row)
    else:
        row.value = new.model_dump(mode="json")
        row.updated_by = user_id
    db.flush()
    return row


class LetterSettings(BaseModel):
    """Fachliche Einstellungen für Schreiben (Pflichtenheft §8): Absender und Rückmeldung."""

    sender_name: str = Field(default="Personalabteilung", min_length=1, max_length=200)
    sender_contact: str = Field(default="", max_length=300)
    response_contact: str = Field(default="", max_length=300)
    response_days: int = Field(default=14, ge=1, le=90)


_LETTER_KEY = "letters"


def get_letter_settings(db: Session) -> LetterSettings:
    row = db.get(Setting, _LETTER_KEY)
    data: dict[str, Any] = row.value if row and isinstance(row.value, dict) else {}
    return LetterSettings.model_validate(data)


def save_letter_settings(db: Session, new: LetterSettings, user_id: uuid.UUID | None) -> Setting:
    row = db.get(Setting, _LETTER_KEY)
    if row is None:
        row = Setting(key=_LETTER_KEY, value=new.model_dump(mode="json"), updated_by=user_id)
        db.add(row)
    else:
        row.value = new.model_dump(mode="json")
        row.updated_by = user_id
    db.flush()
    return row
