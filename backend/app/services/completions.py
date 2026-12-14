"""Quittierung tatsächlich durchgeführter Maßnahmen (Pflichtenheft §4, §7.2, A18–A23, A27).

Ausschließlich die Personalabteilung (auf Nachweisgrundlage) und der zuständige Betriebsarzt (für Fälle
der eigenen Dienste) dürfen quittieren oder berichtigen. Die Prüfung steht **hier**, nicht im Router, damit
sie für jeden Zugangsweg gilt: Oberfläche, mobile Anwendung, Sammelbearbeitung und künftige Importe.
Eine administrative Rolle kann sie nicht umgehen (Rollen mit Sys- und Quittierungsrechten sind unzulässig).
"""

import uuid
from dataclasses import dataclass
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.authz.permissions import admin_permissions
from app.authz.policy import PHYSICIAN_PERMISSION, can_case
from app.authz.principal import Principal
from app.core.errors import bad_request, conflict, forbidden
from app.core.time import berlin_today, utcnow
from app.models import CareCase, Completion
from app.services import audit, cases, certificates

HR_PERMISSION = "completion.confirm_hr"


@dataclass(frozen=True)
class CompletionInput:
    performed_on: date
    next_date: date | None
    next_date_mode: str  # datum | keine_angabe
    evidence_basis: str | None = None
    evidence_reference: str | None = None
    idempotency_key: str | None = None
    invitation_id: uuid.UUID | None = None


def source_for(db: Session, principal: Principal, case: CareCase, *, mobile: bool = False) -> str:
    """Ermittelt die Herkunft der Quittierung und prüft die Berechtigung für genau diesen Fall."""
    if admin_permissions(principal.permissions) and not (
        principal.holds(HR_PERMISSION) or principal.holds(PHYSICIAN_PERMISSION)
    ):
        raise forbidden("Die Administration darf keine Durchführung quittieren.")
    if principal.holds(PHYSICIAN_PERMISSION) and can_case(db, principal, PHYSICIAN_PERMISSION, case.id):
        return "betriebsarzt_mobil" if mobile else "betriebsarzt_desktop"
    if not mobile and principal.holds(HR_PERMISSION) and can_case(db, principal, HR_PERMISSION, case.id):
        return "hr_nachweis"
    raise forbidden("Quittieren dürfen nur die Personalabteilung und der zuständige Betriebsarzt.")


def _validate(case: CareCase, data: CompletionInput, source: str) -> None:
    if case.status == "beendet":
        raise conflict("Der Fall ist beendet.", code="case_closed")
    if data.performed_on > berlin_today():
        raise bad_request("Das Durchführungsdatum darf nicht in der Zukunft liegen.", {"performed_on": "Zukunft"})
    if data.next_date_mode == "datum":
        if data.next_date is None:
            raise bad_request("Bitte das ärztlich angegebene Folgedatum eintragen.", {"next_date": "Fehlt"})
        if data.next_date <= data.performed_on:
            raise bad_request("Das Folgedatum muss nach dem Durchführungsdatum liegen.", {"next_date": "Ungültig"})
    elif data.next_date is not None:
        raise bad_request("Ohne Folgedatum darf kein Datum angegeben werden.", {"next_date": "Ungültig"})
    if source == "hr_nachweis" and not data.evidence_basis:
        raise bad_request(
            "Die Personalabteilung quittiert nur anhand eines Durchführungsnachweises.",
            {"evidence_basis": "Nachweis fehlt"},
        )


def confirm(
    db: Session, principal: Principal, case: CareCase, data: CompletionInput, *, mobile: bool = False
) -> tuple[Completion, bool]:
    """Quittierung speichern. Liefert (Quittierung, neu angelegt?). Doppelte Übermittlung ist idempotent."""
    source = source_for(db, principal, case, mobile=mobile)
    if data.idempotency_key:
        existing = db.execute(
            select(Completion).where(Completion.idempotency_key == data.idempotency_key)
        ).scalar_one_or_none()
        if existing is not None:
            if existing.case_id != case.id:
                raise conflict("Die Übermittlung passt nicht zu diesem Fall.", code="idempotency_mismatch")
            return existing, False
    _validate(case, data, source)
    # Erneuter Scan bzw. zweite Erfassung desselben Tages: keine doppelte Quittierung (§7.2 Nr. 5, A20)
    same_day = db.execute(
        select(Completion).where(
            Completion.case_id == case.id,
            Completion.performed_on == data.performed_on,
            Completion.superseded_at.is_(None),
        )
    ).scalar_one_or_none()
    if same_day is not None:
        if (same_day.next_date_mode, same_day.next_date) == (data.next_date_mode, data.next_date):
            return same_day, False
        raise conflict(
            "Für diesen Tag ist die Durchführung bereits mit anderen Angaben quittiert. "
            "Bitte die vorhandene Quittierung berichtigen.",
            code="already_confirmed",
        )
    if source.startswith("betriebsarzt"):
        evidence = None
        certificate = "ausstehend"  # ärztliche Bestätigung ersetzt nicht die Vorsorgebescheinigung (A27)
    else:
        evidence = data.evidence_basis
        certificate = "vorhanden" if evidence == "vorsorgebescheinigung" else "ausstehend"
    comp = Completion(
        id=uuid.uuid4(),
        case_id=case.id,
        performed_on=data.performed_on,
        source=source,
        evidence_basis=evidence,
        evidence_reference=(data.evidence_reference or "").strip()[:200] or None,
        next_date=data.next_date,
        next_date_mode=data.next_date_mode,
        certificate_status=certificate,
        certificate_date=data.performed_on if certificate == "vorhanden" else None,
        recorded_by=principal.user.id,
        idempotency_key=data.idempotency_key,
        letter_id=data.invitation_id,
    )
    db.add(comp)
    db.flush()
    cases.refresh(db, case)
    audit.record(
        db,
        "completion.recorded",
        principal.actor,
        object_type="completion",
        object_id=comp.id,
        details={"case_id": str(case.id), "source": source, "invitation_id": str(data.invitation_id or "")},
    )
    return comp, True


def correct(
    db: Session, principal: Principal, case: CareCase, old: Completion, data: CompletionInput | None, reason: str
) -> Completion | None:
    """Berichtigung: neue Zeile mit Verweis, alte bleibt als ersetzt sichtbar (keine stille Überschreibung).

    Ohne neue Angaben (`data is None`) wird die Quittierung nur zurückgenommen (z. B. falscher Fall).
    """
    if old.case_id != case.id or old.superseded_at is not None:
        raise conflict("Diese Quittierung ist nicht mehr aktuell.", code="completion_superseded")
    source = source_for(db, principal, case)
    if source.startswith("betriebsarzt") and old.source == "hr_nachweis":
        raise forbidden("Quittierungen der Personalabteilung berichtigt die Personalabteilung.")
    reason = reason.strip()
    if len(reason) < 5:
        raise bad_request("Bitte geben Sie einen organisatorischen Grund an.", {"reason": "Grund fehlt"})
    old.superseded_at = utcnow()
    new: Completion | None = None
    if data is not None:
        _validate(case, data, source)
        new = Completion(
            id=uuid.uuid4(),
            case_id=case.id,
            performed_on=data.performed_on,
            source=source,
            evidence_basis=data.evidence_basis if source == "hr_nachweis" else None,
            evidence_reference=(data.evidence_reference or "").strip()[:200] or None,
            next_date=data.next_date,
            next_date_mode=data.next_date_mode,
            certificate_status=old.certificate_status,
            certificate_date=old.certificate_date,
            recorded_by=principal.user.id,
            corrects_id=old.id,
            correction_reason=reason[:300],
        )
        db.add(new)
    db.flush()
    cases.refresh(db, case)
    audit.record(
        db,
        "completion.corrected",
        principal.actor,
        object_type="completion",
        object_id=old.id,
        details={
            "reason": reason[:300],
            "before": {"performed_on": str(old.performed_on), "next_date": str(old.next_date)},
            "after": None
            if data is None
            else {"performed_on": str(data.performed_on), "next_date": str(data.next_date)},
            "new_id": str(new.id) if new else None,
        },
    )
    return new


def set_certificate(
    db: Session, principal: Principal, case: CareCase, comp: Completion, status: str, certificate_date: date | None
) -> None:
    """Nachweisstatus der Vorsorgebescheinigung (getrennt von der Durchführung, §7, A27). Nur HR."""
    if not (principal.holds(HR_PERMISSION) and can_case(db, principal, HR_PERMISSION, case.id)):
        raise forbidden()
    if comp.case_id != case.id or comp.superseded_at is not None:
        raise conflict("Diese Quittierung ist nicht mehr aktuell.", code="completion_superseded")
    if status == "ausstehend" and certificates.active_of(db, comp.id) is not None:
        raise conflict(
            "Zu dieser Quittierung ist eine Bescheinigung hinterlegt. Bitte sie zuerst als Fehlablage entfernen.",
            code="certificate_exists",
        )
    if status != "ausstehend" and certificate_date is None:
        raise bad_request("Bitte das Datum der Bescheinigung angeben.", {"certificate_date": "Fehlt"})
    before = comp.certificate_status
    comp.certificate_status = status
    comp.certificate_date = certificate_date if status != "ausstehend" else None
    audit.record(
        db,
        "completion.certificate",
        principal.actor,
        object_type="completion",
        object_id=comp.id,
        details={"before": before, "after": status},
    )
