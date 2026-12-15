"""Löschkonzept, Auszüge, Prüfeinsicht und Löschnachweis (Phase 5, Pflichtenheft §9, docs/DATENMODELL.md §2.5).

Tabellen mit Personenbezug hängen per ``ON DELETE CASCADE`` bzw. ``SET NULL`` an den Beschäftigten.
``deletion_log`` überdauert jede Löschung und enthält keine personenbezogenen Daten; die Laufzeitrolle darf
dort nur einfügen und lesen (app/services/bootstrap.py).
"""

import uuid
from datetime import date, datetime

from sqlalchemy import CheckConstraint, Date, DateTime, ForeignKey, Index, Integer, String, text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models._types import check_in, created_at, updated_at, uuid_pk

#: Kategorien des Löschkonzepts mit Frist in der Anwendung (Monate).
RETENTION_CATEGORIES = ("kartei", "schreiben", "versandnachweise", "bescheinigungen", "importprotokolle")
RETENTION_STATUSES = ("entwurf", "freigegeben")
EXTRACT_KINDS = ("auszug", "behoerde", "verzicht")
#: Vorschläge (Entwurf) – Festlegung durch den Auftraggeber (docs/OFFENE_ENTSCHEIDUNGEN.md OE-05)
RETENTION_DEFAULTS: dict[str, tuple[int, str]] = {
    "kartei": (
        3,
        "Löschung nach Beschäftigungsende, sofern keine abweichenden Vorschriften entgegenstehen (Pflichtenheft "
        "§9). Vorschlag: 3 Monate für Auszug und Klärung nachgehender Vorsorge.",
    ),
    "schreiben": (36, "Vorschlag: 36 Monate (längster üblicher Wiederholungszeitraum der Angebotsvorsorge)."),
    "versandnachweise": (60, "Vorschlag: 60 Monate; der Angebotsnachweis in der Kartei bleibt unberührt."),
    "bescheinigungen": (0, "0 = keine eigene Frist, Dateien werden mit der Vorsorgekartei gelöscht."),
    "importprotokolle": (3, "Vorschlag: 3 Monate; Fehlerlisten enthalten Zeilen der Importdatei."),
}
DELETION_KINDS = ("kartei", "schreiben", "versandnachweise", "bescheinigungen", "importprotokolle", "journal")


class RetentionRule(Base):
    """Aufbewahrungsfrist je Kategorie. Gelöscht wird nur nach einer freigegebenen Regel."""

    __tablename__ = "retention_rules"
    __table_args__ = (
        CheckConstraint(check_in("category", RETENTION_CATEGORIES), name="category"),
        CheckConstraint(check_in("status", RETENTION_STATUSES), name="status"),
        CheckConstraint("months BETWEEN 0 AND 600", name="months"),
    )
    category: Mapped[str] = mapped_column(String(30), primary_key=True)
    months: Mapped[int] = mapped_column(Integer, nullable=False)
    basis: Mapped[str] = mapped_column(String(500), nullable=False, default="")
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="entwurf")
    released_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    released_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    updated_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    updated_at: Mapped[datetime] = updated_at()
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    __mapper_args__ = {"version_id_col": version}


class LegalHold(Base):
    """Löschsperre wegen abweichender Aufbewahrungspflicht: begründet, mit Prüfdatum, protokolliert."""

    __tablename__ = "legal_holds"
    __table_args__ = (Index("ix_legal_holds_active", "employee_id", postgresql_where=text("released_at IS NULL")),)
    id: Mapped[uuid.UUID] = uuid_pk()
    employee_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("employees.id", ondelete="CASCADE"), nullable=False)
    reason: Mapped[str] = mapped_column(String(300), nullable=False)
    review_on: Mapped[date] = mapped_column(Date, nullable=False)
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = created_at()
    released_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    released_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    release_reason: Mapped[str | None] = mapped_column(String(300))


class RecordExtract(Base):
    """Nachweis eines Auszugs der Vorsorgekartei, eines Behördenexports oder des Verzichts darauf.

    Das PDF selbst wird nicht gespeichert (keine Exportablage); festgehalten werden Art, Zweck und Prüfsumme.
    """

    __tablename__ = "record_extracts"
    __table_args__ = (CheckConstraint(check_in("kind", EXTRACT_KINDS), name="kind"),)
    id: Mapped[uuid.UUID] = uuid_pk()
    employee_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True
    )
    kind: Mapped[str] = mapped_column(String(20), nullable=False)
    authority: Mapped[str | None] = mapped_column(String(200))
    reference: Mapped[str | None] = mapped_column(String(100))
    note: Mapped[str | None] = mapped_column(String(300))
    sha256: Mapped[str | None] = mapped_column(String(64))
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = created_at()


class PrivacyInspection(Base):
    """Anlassbezogene Einsicht des Datenschutzes in eine Vorsorgekartei (§4: „anlassbezogen protokolliert lesen“)."""

    __tablename__ = "privacy_inspections"
    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    employee_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("employees.id", ondelete="SET NULL"), index=True)
    reason: Mapped[str] = mapped_column(String(300), nullable=False)
    reference: Mapped[str | None] = mapped_column(String(100))
    created_at: Mapped[datetime] = created_at()


class DeletionLog(Base):
    """Personenfreier Löschnachweis: was wann nach welcher Regel gelöscht wurde, nur Kennungen und Zählwerte."""

    __tablename__ = "deletion_log"
    __table_args__ = (CheckConstraint(check_in("kind", DELETION_KINDS), name="kind"),)
    id: Mapped[uuid.UUID] = uuid_pk()
    # Interne Kennung der gelöschten Person (keine Personalnummer, kein Name); leer bei Sammellöschungen
    employee_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), index=True)
    deleted_at: Mapped[datetime] = created_at()
    kind: Mapped[str] = mapped_column(String(30), nullable=False)
    rule: Mapped[str] = mapped_column(String(100), nullable=False)
    executed_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    items: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
