"""QR-Referenzen für Schreiben (Pflichtenheft §7.2, A19, A20, A29).

* Der Code ist eine zufällige, nicht sprechende Kennung (128 Bit). Er enthält keine personenbezogenen
  Daten, keine Anlässe und keine Zugangsberechtigung: Wer ihn scannt, muss angemeldet und für mindestens
  einen Anlass des Schreibens als Betriebsarzt zuständig sein.
* Gespeichert wird nur der SHA-256-Wert. Den Code selbst gibt es nur im eingefrorenen PDF.
* Gültig bis „Termin (bzw. Freigabe, falls später) + eingestellte Tage“. Gesperrt wird ein Code, wenn das
  Schreiben storniert, durch eine Änderungsmitteilung/Absage ersetzt, wieder in den Entwurf gesetzt oder
  von der Personalabteilung ausdrücklich gesperrt wird. Abgelaufene oder gesperrte Codes lassen keine
  Quittierung zu; die autorisierte Suche (Referenz, Terminliste, Name) bleibt möglich.
* Testvorschauen tragen einen festen Vorschau-Code, der nie zu einer Quittierung führt.
"""

import base64
import hashlib
import re
import secrets
import uuid
from dataclasses import dataclass
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import AppError, not_found
from app.core.time import berlin_today, to_berlin, utcnow
from app.models import Appointment, Letter, LetterQrCode
from app.services import audit
from app.services.audit import Actor
from app.services.settings import get_system_settings

#: Inhalt des QR-Codes in Vorschauen – wird von der App erkannt und nie aufgelöst.
PREVIEW_PAYLOAD = "VAMIREO-HR-VORSCHAU"
#: Präfix, falls keine Basisadresse eingestellt ist (dann kann nur die App den Code lesen).
PLAIN_PREFIX = "VHR1:"
TOKEN_RE = re.compile(r"^[A-Z2-7]{26}$")
#: Arten mit QR-Code: alles außer der Terminabsage
QR_KINDS = frozenset({"angebot", "pflicht", "freiwillig", "wunsch", "erinnerung", "terminaenderung"})


def new_token() -> str:
    return base64.b32encode(secrets.token_bytes(16)).decode("ascii").rstrip("=")


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("ascii")).hexdigest()


def payload(db: Session, token: str) -> str:
    """Inhalt des QR-Codes: Link in die App, wenn die Basisadresse gesetzt ist; sonst nur für die App lesbar."""
    base = get_system_settings(db).app_base_url
    return f"{base}/app/q/{token}" if base else f"{PLAIN_PREFIX}{token}"


def issue(db: Session, actor: Actor, letter: Letter, token: str) -> LetterQrCode:
    """Speichert den Code eines frisch freigegebenen Schreibens (alter Code desselben Schreibens wird gesperrt)."""
    revoke_for_letter(db, actor, letter, "neu freigegeben")
    qr = LetterQrCode(id=uuid.uuid4(), letter_id=letter.id, token_hash=token_hash(token))
    db.add(qr)
    db.flush()
    audit.record(db, "qr.issued", actor, object_type="letter", object_id=letter.id)
    return qr


def active_for_letter(db: Session, letter_id: uuid.UUID) -> LetterQrCode | None:
    return db.execute(
        select(LetterQrCode).where(LetterQrCode.letter_id == letter_id, LetterQrCode.revoked_at.is_(None))
    ).scalar_one_or_none()


def latest_for_letter(db: Session, letter_id: uuid.UUID) -> LetterQrCode | None:
    return db.execute(
        select(LetterQrCode).where(LetterQrCode.letter_id == letter_id).order_by(LetterQrCode.issued_at.desc()).limit(1)
    ).scalar_one_or_none()


def revoke_for_letter(db: Session, actor: Actor, letter: Letter, reason: str) -> bool:
    qr = active_for_letter(db, letter.id)
    if qr is None:
        return False
    qr.revoked_at, qr.revoked_by, qr.revoke_reason = utcnow(), actor.user_id, reason.strip()[:300]
    db.flush()
    audit.record(db, "qr.revoked", actor, object_type="letter", object_id=letter.id, details={"reason": reason[:300]})
    return True


def valid_until(db: Session, qr: LetterQrCode, letter: Letter) -> date:
    start = to_berlin(qr.issued_at).date()
    if letter.appointment_id:
        appt = db.get(Appointment, letter.appointment_id)
        if appt and appt.day > start:
            start = appt.day
    return start + timedelta(days=get_system_settings(db).qr_validity_days)


@dataclass(frozen=True)
class QrState:
    status: str  # gueltig | abgelaufen | gesperrt
    valid_until: date
    issued_at: object
    revoked_at: object | None
    revoke_reason: str | None


def state(db: Session, qr: LetterQrCode, letter: Letter) -> QrState:
    until = valid_until(db, qr, letter)
    if qr.revoked_at is not None:
        status = "gesperrt"
    elif until < berlin_today():
        status = "abgelaufen"
    else:
        status = "gueltig"
    return QrState(status, until, qr.issued_at, qr.revoked_at, qr.revoke_reason)


def find(db: Session, token: str) -> tuple[LetterQrCode, Letter]:
    """Code → (QR, Schreiben). Unbekannt oder falsches Format: 404 ohne weitere Angaben (A19)."""
    token = token.strip().upper()
    if not TOKEN_RE.fullmatch(token):
        raise not_found()
    qr = db.execute(select(LetterQrCode).where(LetterQrCode.token_hash == token_hash(token))).scalar_one_or_none()
    if qr is None:
        raise not_found()
    letter = db.get(Letter, qr.letter_id)
    if letter is None:
        raise not_found()
    return qr, letter


def require_usable(db: Session, qr: LetterQrCode, letter: Letter) -> None:
    """Nur gültige Codes erlauben eine Quittierung (A29). Aufrufer prüft vorher die Zuständigkeit."""
    st = state(db, qr, letter)
    if st.status == "gesperrt":
        raise AppError(
            410,
            "qr_revoked",
            "Dieser QR-Code ist gesperrt, weil das Schreiben ersetzt oder widerrufen wurde. "
            "Bitte die Person über die Suche oder die Terminliste aufrufen.",
        )
    if st.status == "abgelaufen":
        raise AppError(
            410,
            "qr_expired",
            "Dieser QR-Code ist abgelaufen. Bitte die Person über die Suche oder die Terminliste aufrufen.",
        )
