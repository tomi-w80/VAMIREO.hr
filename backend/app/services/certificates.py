"""Arbeitgeberseitige Vorsorgebescheinigung als Datei (Pflichtenheft §7.2, §9; TA-X02).

* Nur die **arbeitgeberseitige** Bescheinigung (§ 6 Abs. 3 Nr. 3 ArbMedVV), kein allgemeiner medizinischer
  Dokumentenupload: höchstens eine aktive Datei je Quittierung.
* Erst Virenprüfung, dann Formatprüfung. Erlaubt sind PDF (nicht verschlüsselt, höchstens 10 Seiten) sowie
  Fotos als JPEG oder PNG. Fotos werden neu kodiert; dabei fallen Metadaten wie Aufnahmeort und Gerät weg.
* Hochladen dürfen die Personalabteilung (Recht `certificate.manage`) und der zuständige Betriebsarzt für
  die eigene Quittierung. Ansehen darf nur die Personalabteilung; jeder Abruf wird protokolliert.
* „Entfernen“ ist für Fehlablagen gedacht (z. B. versehentlich ein Befund): Der Dateiinhalt wird gelöscht,
  übrig bleiben nur Zeitpunkt, Person und organisatorischer Grund (§9).
"""

import hashlib
import io
import uuid
from dataclasses import dataclass
from datetime import date

from PIL import Image, ImageOps, UnidentifiedImageError
from pypdf import PdfReader
from pypdf.errors import PdfReadError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.authz.policy import PHYSICIAN_PERMISSION, can_case
from app.authz.principal import Principal
from app.core.errors import AppError, bad_request, conflict, forbidden
from app.core.time import berlin_today, utcnow
from app.models import CareCase, Certificate, Completion
from app.services import audit, clamav

PERMISSION = "certificate.manage"
MAX_BYTES = 10 * 1024 * 1024
MAX_PDF_PAGES = 10
MAX_IMAGE_PIXELS = 40_000_000
MAX_IMAGE_EDGE = 3000


@dataclass(frozen=True)
class Prepared:
    data: bytes
    mime: str


def _prepare(data: bytes) -> Prepared:
    """Formatprüfung nach Inhalt (nicht nach Dateiname); Fotos ohne Metadaten neu kodieren."""
    if data.startswith(b"%PDF-"):
        try:
            reader = PdfReader(io.BytesIO(data), strict=False)
            if reader.is_encrypted:
                raise bad_request("Verschlüsselte PDF-Dateien werden nicht angenommen.", {"file": "verschlüsselt"})
            pages = len(reader.pages)
        except (PdfReadError, ValueError, KeyError, OSError):
            raise bad_request("Die PDF-Datei ist beschädigt.", {"file": "beschädigt"}, code="invalid_file") from None
        if pages < 1 or pages > MAX_PDF_PAGES:
            raise bad_request(
                f"Die Bescheinigung darf höchstens {MAX_PDF_PAGES} Seiten haben.",
                {"file": "Seiten"},
                code="invalid_file",
            )
        return Prepared(data, "application/pdf")
    if data.startswith(b"\xff\xd8\xff") or data.startswith(b"\x89PNG\r\n\x1a\n"):
        try:
            with Image.open(io.BytesIO(data)) as img:
                if img.width * img.height > MAX_IMAGE_PIXELS:
                    raise bad_request("Das Foto ist zu groß.", {"file": "zu groß"}, code="invalid_file")
                img.load()
                clean = ImageOps.exif_transpose(img).convert("RGB")
        except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
            raise bad_request("Das Foto ist beschädigt.", {"file": "beschädigt"}, code="invalid_file") from None
        clean.thumbnail((MAX_IMAGE_EDGE, MAX_IMAGE_EDGE))
        out = io.BytesIO()
        clean.save(out, "JPEG", quality=85, optimize=True)  # ohne EXIF: keine Ortsdaten, kein Gerät
        return Prepared(out.getvalue(), "image/jpeg")
    raise bad_request(
        "Bitte eine PDF-Datei oder ein Foto (JPEG, PNG) hochladen.", {"file": "Dateityp"}, code="invalid_file"
    )


def active_of(db: Session, completion_id: uuid.UUID) -> Certificate | None:
    return db.execute(
        select(Certificate).where(Certificate.completion_id == completion_id, Certificate.removed_at.is_(None))
    ).scalar_one_or_none()


def _uploaded_via(db: Session, principal: Principal, case: CareCase, comp: Completion) -> str:
    if principal.holds(PERMISSION) and can_case(db, principal, PERMISSION, case.id):
        return "personalabteilung"
    if (
        principal.holds(PHYSICIAN_PERMISSION)
        and can_case(db, principal, PHYSICIAN_PERMISSION, case.id)
        and comp.source.startswith("betriebsarzt")
    ):
        return "betriebsarzt"
    raise forbidden()


def upload(
    db: Session,
    principal: Principal,
    case: CareCase,
    comp: Completion,
    data: bytes,
    certificate_date: date | None = None,
) -> Certificate:
    if comp.case_id != case.id or comp.superseded_at is not None:
        raise conflict("Diese Quittierung ist nicht mehr aktuell.", code="completion_superseded")
    via = _uploaded_via(db, principal, case, comp)
    if active_of(db, comp.id) is not None:
        raise conflict(
            "Zu dieser Quittierung ist bereits eine Bescheinigung hinterlegt. Bitte zuerst entfernen.",
            code="certificate_exists",
        )
    if not data:
        raise bad_request("Die Datei ist leer.", {"file": "leer"}, code="invalid_file")
    if len(data) > MAX_BYTES:
        raise bad_request("Die Datei darf höchstens 10 MB groß sein.", {"file": "zu groß"}, code="invalid_file")
    if certificate_date is not None and (certificate_date > berlin_today() or certificate_date < comp.performed_on):
        raise bad_request(
            "Das Datum der Bescheinigung muss zwischen Durchführung und heute liegen.", {"certificate_date": "Ungültig"}
        )
    # Erst Virenprüfung, dann Formatprüfung: verdächtige Dateien werden nicht geparst
    try:
        scan = clamav.scan_bytes(data)
    except clamav.ScannerUnavailable:
        raise AppError(
            503,
            "scanner_unavailable",
            "Die Virenprüfung ist gerade nicht erreichbar. Bitte versuchen Sie es später erneut.",
        ) from None
    if not scan.clean:
        audit.record(
            db,
            "certificate.rejected",
            principal.actor,
            object_type="completion",
            object_id=comp.id,
            details={"signature": scan.signature},
        )
        db.commit()
        raise bad_request(
            "In der Datei wurde Schadsoftware gefunden. Sie wurde nicht gespeichert.",
            {"file": "Befund"},
            code="infected",
        )
    prepared = _prepare(data)
    cert = Certificate(
        id=uuid.uuid4(),
        completion_id=comp.id,
        case_id=case.id,
        mime=prepared.mime,
        size=len(prepared.data),
        sha256=hashlib.sha256(prepared.data).hexdigest(),
        data=prepared.data,
        uploaded_via=via,
        uploaded_by=principal.user.id,
    )
    db.add(cert)
    if comp.certificate_status == "ausstehend":
        comp.certificate_status = "vorhanden"
        comp.certificate_date = certificate_date or berlin_today()
    db.flush()
    audit.record(
        db,
        "certificate.uploaded",
        principal.actor,
        object_type="completion",
        object_id=comp.id,
        details={"certificate_id": str(cert.id), "via": via, "mime": prepared.mime, "sha256": cert.sha256},
    )
    return cert


def read(db: Session, principal: Principal, case: CareCase, cert: Certificate) -> bytes:
    """Abruf nur durch die Personalabteilung; protokolliert (§9: Zugriffe auf schutzbedürftige Daten)."""
    if not (principal.holds(PERMISSION) and can_case(db, principal, PERMISSION, case.id)):
        raise forbidden()
    if cert.case_id != case.id or cert.removed_at is not None or cert.data is None:
        raise conflict("Die Datei ist nicht mehr vorhanden.", code="certificate_removed")
    audit.record(db, "certificate.viewed", principal.actor, object_type="certificate", object_id=cert.id)
    return cert.data


def remove(db: Session, principal: Principal, case: CareCase, cert: Certificate, reason: str) -> None:
    """Fehlablage entfernen: Inhalt löschen, nur Metadaten bleiben (§9)."""
    if not (principal.holds(PERMISSION) and can_case(db, principal, PERMISSION, case.id)):
        raise forbidden()
    if cert.case_id != case.id or cert.removed_at is not None:
        raise conflict("Die Datei ist bereits entfernt.", code="certificate_removed")
    reason = reason.strip()
    if len(reason) < 5:
        raise bad_request("Bitte einen organisatorischen Grund angeben.", {"reason": "Grund fehlt"})
    cert.data = None
    cert.removed_at, cert.removed_by, cert.removal_reason = utcnow(), principal.user.id, reason[:300]
    comp = db.get(Completion, cert.completion_id)
    if comp is not None and comp.certificate_status != "ausstehend":
        # Ohne Datei ist der Nachweis wieder offen; die Personalabteilung setzt ihn bei Bedarf neu
        comp.certificate_status, comp.certificate_date = "ausstehend", None
    db.flush()
    audit.record(
        db,
        "certificate.removed",
        principal.actor,
        object_type="certificate",
        object_id=cert.id,
        details={"reason": reason[:300]},
    )
