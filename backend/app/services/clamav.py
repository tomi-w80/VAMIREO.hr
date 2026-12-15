"""Client für clamd (INSTREAM-Protokoll, TA-X02). Inhalte werden gestreamt, nicht über Pfade geteilt."""

import socket
import struct
import uuid
from dataclasses import dataclass
from typing import TYPE_CHECKING

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError, bad_request

if TYPE_CHECKING:
    from app.services.audit import Actor

_CHUNK = 64 * 1024


class ScannerUnavailable(Exception):
    pass


@dataclass(frozen=True)
class ScanResult:
    clean: bool
    signature: str | None = None


def scan_bytes(data: bytes) -> ScanResult:
    s = get_settings()
    try:
        with socket.create_connection((s.clamav_host, s.clamav_port), timeout=s.clamav_timeout) as sock:
            sock.sendall(b"zINSTREAM\0")
            for start in range(0, len(data), _CHUNK):
                chunk = data[start : start + _CHUNK]
                sock.sendall(struct.pack("!L", len(chunk)) + chunk)
            sock.sendall(struct.pack("!L", 0))
            reply = b""
            while not reply.endswith(b"\0"):
                part = sock.recv(4096)
                if not part:
                    break
                reply += part
    except OSError as exc:
        raise ScannerUnavailable(type(exc).__name__) from None
    text = reply.rstrip(b"\0").decode(errors="replace").strip()
    if text.endswith(" OK"):
        return ScanResult(True)
    if text.endswith(" FOUND"):
        signature = text.removeprefix("stream:").removesuffix("FOUND").strip()
        return ScanResult(False, signature[:200])
    raise ScannerUnavailable("Unerwartete Antwort des Virenscanners")


def ping() -> bool:
    s = get_settings()
    try:
        with socket.create_connection((s.clamav_host, s.clamav_port), timeout=5) as sock:
            sock.sendall(b"zPING\0")
            return sock.recv(16).startswith(b"PONG")
    except OSError:
        return False


def ensure_clean(
    db: Session,
    actor: "Actor",
    data: bytes,
    *,
    action: str,
    object_type: str,
    object_id: uuid.UUID | str | None = None,
) -> None:
    """Prüft einen Upload vor jeder weiteren Verarbeitung (TA-X02), fail closed.

    Scanner nicht erreichbar → 503, nichts wird gespeichert. Befund → Ablehnung; die Datei wird verworfen
    (keine Quarantäne-Ablage im System), protokolliert wird nur die Signatur im Audit-Protokoll.
    """
    from app.services import audit  # spät importiert: audit nutzt keine Uploads, vermeidet Importzyklen

    try:
        scan = scan_bytes(data)
    except ScannerUnavailable:
        raise AppError(
            503,
            "scanner_unavailable",
            "Die Virenprüfung ist gerade nicht erreichbar. Bitte versuchen Sie es später erneut.",
        ) from None
    if scan.clean:
        return
    audit.record(db, action, actor, object_type=object_type, object_id=object_id, details={"signature": scan.signature})
    db.commit()
    raise bad_request(
        "In der Datei wurde Schadsoftware gefunden. Sie wurde nicht gespeichert.",
        {"file": "Befund"},
        code="infected",
    )
