"""Fachliches Datenmodell: arbeitsmedizinische Vorsorge und Gesundheitsangebote (Pflichtenheft §3–§9).

Die Anwendung ist eine organisatorische Vorsorgekartei des Arbeitgebers, keine Patientenakte:
Es gibt bewusst **keine** Felder für Diagnosen, Befunde, Impfstatus, Ablehnungsgründe oder
medizinische Freitexte (§9). Fachliche Statusschlüssel sind deutsch, Bezeichner englisch.
"""

import uuid
from datetime import date, datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    LargeBinary,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, CITEXT, JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models._types import check_in, created_at, updated_at, uuid_pk

EMPLOYEE_STATUSES = ("geplant", "aktiv", "ausgeschieden")
#: Maßnahmentypen (§2). Reihenfolge = Strenge, die strengste zuerst (§3.4).
MEASURE_TYPES = ("pflicht", "angebot", "wunsch", "freiwillig")
MEASURE_STATUSES = ("entwurf", "freigegeben", "deaktiviert")
CASE_ORIGINS = ("profil", "individuell")
CASE_STATUSES = ("aktiv", "nachgehend", "beendet")
HISTORY_STATES = ("neu", "unbekannt", "geklaert")
LIGHTS = ("gruen", "gelb", "rot", "grau")
OFFER_CHANNELS = ("email", "papier", "persoenlich", "sonstig")
OFFER_RESPONSES = ("offen", "angenommen", "abgelehnt")
COMPLETION_SOURCES = ("betriebsarzt_mobil", "betriebsarzt_desktop", "hr_nachweis")
EVIDENCE_BASES = ("vorsorgebescheinigung", "sonstiger_nachweis")
NEXT_DATE_MODES = ("datum", "keine_angabe")
CERTIFICATE_STATUSES = ("ausstehend", "vorhanden", "geprueft")


class Location(Base):
    """Standort (§3.1), unabhängig von der Organisationseinheit."""

    __tablename__ = "locations"
    id: Mapped[uuid.UUID] = uuid_pk()
    name: Mapped[str] = mapped_column(String(200), unique=True, nullable=False)
    street: Mapped[str | None] = mapped_column(String(300))
    postal_code: Mapped[str | None] = mapped_column(String(20))
    city: Mapped[str | None] = mapped_column(String(200))
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = created_at()
    updated_at: Mapped[datetime] = updated_at()


class Employee(Base):
    """Beschäftigte Person (§3.1). Eindeutig über die Personalnummer bzw. externe ID."""

    __tablename__ = "employees"
    __table_args__ = (
        CheckConstraint(check_in("status", EMPLOYEE_STATUSES), name="status"),
        CheckConstraint(
            "employment_end IS NULL OR employment_start IS NULL OR employment_end >= employment_start",
            name="employment_period",
        ),
    )
    id: Mapped[uuid.UUID] = uuid_pk()
    personnel_number: Mapped[str] = mapped_column(CITEXT, unique=True, nullable=False)
    salutation: Mapped[str | None] = mapped_column(String(50))
    first_name: Mapped[str] = mapped_column(String(200), nullable=False)
    last_name: Mapped[str] = mapped_column(String(200), nullable=False)
    email: Mapped[str | None] = mapped_column(String(320))
    street: Mapped[str | None] = mapped_column(String(300))
    postal_code: Mapped[str | None] = mapped_column(String(20))
    city: Mapped[str | None] = mapped_column(String(200))
    org_unit_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("org_units.id", ondelete="RESTRICT"), index=True)
    location_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("locations.id", ondelete="RESTRICT"))
    employment_start: Mapped[date | None] = mapped_column(Date)
    employment_end: Mapped[date | None] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="aktiv")
    created_at: Mapped[datetime] = created_at()
    updated_at: Mapped[datetime] = updated_at()
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    __mapper_args__ = {"version_id_col": version}

    profiles: Mapped[list["EmployeeProfile"]] = relationship(back_populates="employee", cascade="all, delete-orphan")

    @property
    def display_name(self) -> str:
        return f"{self.first_name} {self.last_name}".strip()


class ActivityProfile(Base):
    """Tätigkeitsprofil (§3.2) – fachliche Rolle mit Bezug zur Gefährdungsbeurteilung; verleiht keine Rechte."""

    __tablename__ = "activity_profiles"
    id: Mapped[uuid.UUID] = uuid_pk()
    name: Mapped[str] = mapped_column(String(200), unique=True, nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    gbu_reference: Mapped[str | None] = mapped_column(String(200))
    valid_from: Mapped[date | None] = mapped_column(Date)
    valid_until: Mapped[date | None] = mapped_column(Date)
    released: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    released_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    released_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = created_at()
    updated_at: Mapped[datetime] = updated_at()
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    __mapper_args__ = {"version_id_col": version}

    measures: Mapped[list["ProfileMeasure"]] = relationship(back_populates="profile", cascade="all, delete-orphan")


class Provider(Base):
    """Arbeitsmedizinischer Dienst (§7)."""

    __tablename__ = "providers"
    id: Mapped[uuid.UUID] = uuid_pk()
    name: Mapped[str] = mapped_column(String(200), unique=True, nullable=False)
    contact_person: Mapped[str | None] = mapped_column(String(200))
    phone: Mapped[str | None] = mapped_column(String(50))
    email: Mapped[str | None] = mapped_column(String(320))
    street: Mapped[str | None] = mapped_column(String(300))
    postal_code: Mapped[str | None] = mapped_column(String(20))
    city: Mapped[str | None] = mapped_column(String(200))
    # Weitere Untersuchungsorte, je Eintrag eine Anschrift
    exam_locations: Mapped[list[str]] = mapped_column(ARRAY(Text), nullable=False, default=list)
    booking_instructions: Mapped[str | None] = mapped_column(Text)
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = created_at()
    updated_at: Mapped[datetime] = updated_at()


class ProviderMember(Base):
    """Personenbezogenes Betriebsarzt-Konto eines Dienstes (§4). Endet mit der Beauftragung."""

    __tablename__ = "provider_members"
    __table_args__ = (UniqueConstraint("provider_id", "user_id", name="uq_provider_members"),)
    id: Mapped[uuid.UUID] = uuid_pk()
    provider_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("providers.id", ondelete="CASCADE"), nullable=False)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    valid_until: Mapped[date | None] = mapped_column(Date)
    created_at: Mapped[datetime] = created_at()


class Measure(Base):
    """Eintrag im Maßnahmenkatalog (§3.3). Fristen in Monaten, Erinnerungen in Tagen."""

    __tablename__ = "measures"
    __table_args__ = (
        CheckConstraint(check_in("type", MEASURE_TYPES), name="type"),
        CheckConstraint(check_in("status", MEASURE_STATUSES), name="status"),
        CheckConstraint("lead_months BETWEEN 0 AND 12", name="lead_months"),
        CheckConstraint("second_months IS NULL OR second_months BETWEEN 1 AND 120", name="second_months"),
        CheckConstraint("repeat_months IS NULL OR repeat_months BETWEEN 1 AND 120", name="repeat_months"),
    )
    id: Mapped[uuid.UUID] = uuid_pk()
    code: Mapped[str] = mapped_column(CITEXT, unique=True, nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    hazard: Mapped[str] = mapped_column(String(300), nullable=False, default="")
    type: Mapped[str] = mapped_column(String(20), nullable=False)
    subsequent: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_vaccination_offer: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_health_offer: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    legal_basis: Mapped[str | None] = mapped_column(String(300))
    gbu_reference: Mapped[str | None] = mapped_column(String(200))
    lead_months: Mapped[int] = mapped_column(Integer, nullable=False, default=3)
    second_months: Mapped[int | None] = mapped_column(Integer, default=12)
    repeat_months: Mapped[int | None] = mapped_column(Integer, default=36)
    reminder_days: Mapped[list[int]] = mapped_column(ARRAY(Integer), nullable=False, default=lambda: [90, 60, 30])
    provider_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("providers.id", ondelete="SET NULL"))
    valid_from: Mapped[date | None] = mapped_column(Date)
    valid_until: Mapped[date | None] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="entwurf")
    # Fachliche Fassung: steigt bei jeder freigegebenen Änderung von Typ oder Fristen
    revision: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    released_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    released_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = created_at()
    updated_at: Mapped[datetime] = updated_at()
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    __mapper_args__ = {"version_id_col": version}


class ProfileMeasure(Base):
    """Profil–Maßnahme (n:m) mit optionalen, fachlich freigegebenen kürzeren Fristen und eigenem Typ."""

    __tablename__ = "profile_measures"
    __table_args__ = (
        UniqueConstraint("profile_id", "measure_id", name="uq_profile_measures"),
        CheckConstraint("type_override IS NULL OR " + check_in("type_override", MEASURE_TYPES), name="type_override"),
    )
    id: Mapped[uuid.UUID] = uuid_pk()
    profile_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("activity_profiles.id", ondelete="CASCADE"), nullable=False, index=True
    )
    measure_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("measures.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    type_override: Mapped[str | None] = mapped_column(String(20))
    second_months_override: Mapped[int | None] = mapped_column(Integer)
    repeat_months_override: Mapped[int | None] = mapped_column(Integer)
    created_at: Mapped[datetime] = created_at()

    profile: Mapped[ActivityProfile] = relationship(back_populates="measures")
    measure: Mapped[Measure] = relationship()


class EmployeeProfile(Base):
    """Beschäftigte–Profil (n:m) mit Gültigkeit; `valid_from` ist der Beginn der Tätigkeit bzw. Exposition."""

    __tablename__ = "employee_profiles"
    __table_args__ = (
        CheckConstraint("valid_until IS NULL OR valid_from IS NULL OR valid_until >= valid_from", name="period"),
    )
    id: Mapped[uuid.UUID] = uuid_pk()
    employee_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True
    )
    profile_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("activity_profiles.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    valid_from: Mapped[date | None] = mapped_column(Date)
    valid_until: Mapped[date | None] = mapped_column(Date)
    is_primary: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = created_at()

    employee: Mapped[Employee] = relationship(back_populates="profiles")
    profile: Mapped[ActivityProfile] = relationship()


class CareCase(Base):
    """Personenbezogene Anforderung je Vorsorgeanlass (§3.4). Höchstens ein offener Fall je Person und Anlass.

    Die Spalten `due_date` bis `computed_at` sind eine gespeicherte Momentaufnahme der Fristberechnung
    (app/services/deadlines.py) für Listen und Dashboard; maßgeblich ist immer die Neuberechnung.
    """

    __tablename__ = "care_cases"
    __table_args__ = (
        CheckConstraint(check_in("type", MEASURE_TYPES), name="type"),
        CheckConstraint(check_in("origin", CASE_ORIGINS), name="origin"),
        CheckConstraint(check_in("status", CASE_STATUSES), name="status"),
        CheckConstraint(check_in("history", HISTORY_STATES), name="history"),
        CheckConstraint("light IS NULL OR " + check_in("light", LIGHTS), name="light"),
        CheckConstraint("origin = 'profil' OR reason IS NOT NULL", name="individual_reason"),
        Index(
            "uq_care_cases_open",
            "employee_id",
            "measure_id",
            unique=True,
            postgresql_where=text("status <> 'beendet'"),
        ),
    )
    id: Mapped[uuid.UUID] = uuid_pk()
    employee_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True
    )
    measure_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("measures.id", ondelete="RESTRICT"), nullable=False)
    origin: Mapped[str] = mapped_column(String(20), nullable=False)
    reason: Mapped[str | None] = mapped_column(String(500))
    type: Mapped[str] = mapped_column(String(20), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="aktiv")
    activity_start: Mapped[date | None] = mapped_column(Date)
    activity_end: Mapped[date | None] = mapped_column(Date)
    second_months: Mapped[int | None] = mapped_column(Integer)
    repeat_months: Mapped[int | None] = mapped_column(Integer)
    source_profile_ids: Mapped[list[uuid.UUID]] = mapped_column(ARRAY(UUID(as_uuid=True)), nullable=False, default=list)
    # Unterschiedliche Typen/Fristen aus mehreren Profilen (§3.4); bis zur Bestätigung sichtbar
    conflict: Mapped[str | None] = mapped_column(String(500))
    conflict_confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    conflict_confirmed_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    # Vorsorgehistorie vor Einführung: „unbekannt“ erzeugt einen Klärfall statt fiktiver Erledigung (§5.1, A14)
    history: Mapped[str] = mapped_column(String(20), nullable=False, default="neu")
    # Individuell gesetzte Zieldatum (z. B. Wunschvorsorge, anlassbezogene Vorsorge)
    target_date: Mapped[date | None] = mapped_column(Date)
    provider_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("providers.id", ondelete="SET NULL"), index=True)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    end_reason: Mapped[str | None] = mapped_column(String(300))
    due_date: Mapped[date | None] = mapped_column(Date, index=True)
    light: Mapped[str | None] = mapped_column(String(10))
    clarifications: Mapped[list[str]] = mapped_column(ARRAY(Text), nullable=False, default=list)
    computed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = created_at()
    updated_at: Mapped[datetime] = updated_at()
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    __mapper_args__ = {"version_id_col": version}

    employee: Mapped[Employee] = relationship()
    measure: Mapped[Measure] = relationship()


class Offer(Base):
    """Dokumentierte Angebotsunterbreitung bzw. Veranlassung (§7). Keine Ablehnungsgründe (§9)."""

    __tablename__ = "offers"
    __table_args__ = (
        CheckConstraint(check_in("channel", OFFER_CHANNELS), name="channel"),
        CheckConstraint(check_in("response", OFFER_RESPONSES), name="response"),
    )
    id: Mapped[uuid.UUID] = uuid_pk()
    case_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("care_cases.id", ondelete="CASCADE"), nullable=False, index=True
    )
    offered_on: Mapped[date] = mapped_column(Date, nullable=False)
    channel: Mapped[str] = mapped_column(String(20), nullable=False)
    response: Mapped[str] = mapped_column(String(20), nullable=False, default="offen")
    response_on: Mapped[date | None] = mapped_column(Date)
    recorded_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = created_at()
    voided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    voided_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    void_reason: Mapped[str | None] = mapped_column(String(300))


class Completion(Base):
    """Quittierung der tatsächlichen Durchführung (§4, §7.2). Berichtigungen erzeugen eine neue Zeile.

    Nur Personalabteilung (auf Nachweisgrundlage) und zuständiger Betriebsarzt dürfen quittieren;
    das prüft app/services/completions.py für jeden Zugangsweg.
    """

    __tablename__ = "completions"
    __table_args__ = (
        CheckConstraint(check_in("source", COMPLETION_SOURCES), name="source"),
        CheckConstraint(check_in("next_date_mode", NEXT_DATE_MODES), name="next_date_mode"),
        CheckConstraint(check_in("certificate_status", CERTIFICATE_STATUSES), name="certificate_status"),
        CheckConstraint("evidence_basis IS NULL OR " + check_in("evidence_basis", EVIDENCE_BASES), name="evidence"),
        CheckConstraint("source <> 'hr_nachweis' OR evidence_basis IS NOT NULL", name="hr_needs_evidence"),
        CheckConstraint("next_date_mode = 'datum' OR next_date IS NULL", name="next_date"),
    )
    id: Mapped[uuid.UUID] = uuid_pk()
    case_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("care_cases.id", ondelete="CASCADE"), nullable=False, index=True
    )
    performed_on: Mapped[date] = mapped_column(Date, nullable=False)
    source: Mapped[str] = mapped_column(String(30), nullable=False)
    evidence_basis: Mapped[str | None] = mapped_column(String(30))
    evidence_reference: Mapped[str | None] = mapped_column(String(200))
    next_date: Mapped[date | None] = mapped_column(Date)
    next_date_mode: Mapped[str] = mapped_column(String(20), nullable=False, default="keine_angabe")
    certificate_status: Mapped[str] = mapped_column(String(20), nullable=False, default="ausstehend")
    certificate_date: Mapped[date | None] = mapped_column(Date)
    recorded_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = created_at()
    # Doppelte Übermittlung (z. B. wiederholter Scan) erzeugt keine zweite Quittierung (§7.2 Nr. 5)
    idempotency_key: Mapped[str | None] = mapped_column(String(200), unique=True)
    corrects_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("completions.id", ondelete="SET NULL"))
    correction_reason: Mapped[str | None] = mapped_column(String(300))
    superseded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Bezug zur Einladung (QR-Code oder Referenzsuche, §7.2 Nr. 5)
    letter_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("letters.id", ondelete="SET NULL"), index=True)


CERTIFICATE_UPLOADERS = ("personalabteilung", "betriebsarzt")


class Certificate(Base):
    """Arbeitgeberseitige Vorsorgebescheinigung als Datei (§7.2, §9) – kein allgemeiner Dokumentenupload.

    Höchstens eine aktive Datei je Quittierung. „Entfernen“ (z. B. versehentlich eingegangener Befund)
    löscht den Dateiinhalt und behält nur die Angaben, wer wann aus welchem organisatorischen Grund
    entfernt hat (§9: separieren und löschen).
    """

    __tablename__ = "certificates"
    __table_args__ = (
        CheckConstraint(check_in("uploaded_via", CERTIFICATE_UPLOADERS), name="uploaded_via"),
        CheckConstraint("removed_at IS NOT NULL OR data IS NOT NULL", name="data_until_removed"),
        Index(
            "uq_certificates_active",
            "completion_id",
            unique=True,
            postgresql_where=text("removed_at IS NULL"),
        ),
    )
    id: Mapped[uuid.UUID] = uuid_pk()
    completion_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("completions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    case_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("care_cases.id", ondelete="CASCADE"), nullable=False, index=True
    )
    mime: Mapped[str] = mapped_column(String(50), nullable=False)
    size: Mapped[int] = mapped_column(Integer, nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    data: Mapped[bytes | None] = mapped_column(LargeBinary, deferred=True)
    uploaded_via: Mapped[str] = mapped_column(String(20), nullable=False)
    uploaded_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    uploaded_at: Mapped[datetime] = created_at()
    removed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    removed_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    removal_reason: Mapped[str | None] = mapped_column(String(300))


class ImportRun(Base):
    """Protokoll eines CSV-Imports (§3.1) – nur Zählwerte und Zeilenfehler, keine Kopie der Datei."""

    __tablename__ = "import_runs"
    id: Mapped[uuid.UUID] = uuid_pk()
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = created_at()
    created: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    updated: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    unchanged: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    errors: Mapped[list[dict]] = mapped_column(JSONB, nullable=False, default=list)
