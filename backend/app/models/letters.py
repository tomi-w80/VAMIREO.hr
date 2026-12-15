"""Termine, Textvorlagen, Briefpapier und Schreiben (Pflichtenheft §7, §8; Phase 2).

Angebots-, Termin- und Durchführungsstatus werden getrennt geführt (§7): Ein Schreiben ändert nie den
Durchführungsstatus, ein Termin nie die Fälligkeit. Freigegebene Schreiben werden als PDF eingefroren,
damit spätere Änderungen an Vorlage oder Briefpapier alte Schreiben nicht verändern (A11).
"""

import uuid
from datetime import date, datetime, time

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
    Time,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models._types import check_in, created_at, updated_at, uuid_pk

APPOINTMENT_STATUSES = ("geplant", "verschoben", "abgesagt")
#: Terminstatus je Vorsorgefall (§7); „nicht geplant“ = kein aktiver Eintrag.
ASSIGNMENT_STATUSES = ("geplant", "verschoben", "abgesagt", "nicht_wahrgenommen", "wahrgenommen")
ACTIVE_ASSIGNMENT_STATUSES = ("geplant", "verschoben")
#: Vorlagenarten (§8.2)
LETTER_KINDS = ("angebot", "pflicht", "freiwillig", "wunsch", "erinnerung", "terminaenderung", "absage")
TEMPLATE_VERSION_STATUSES = ("entwurf", "freigegeben", "ersetzt")
LETTER_CHANNELS = ("email", "papier")
#: Angebotsstatus eines Schreibens (§7). „erforderlich“ ergibt sich aus der Vorschlagsliste.
LETTER_STATUSES = ("entwurf", "freigegeben", "versandt", "anders_uebermittelt", "versandfehler", "storniert")
FOLLOW_PAGE_MODES = ("seite2", "seite1", "keine")


class Appointment(Base):
    """Termin eines arbeitsmedizinischen Dienstes (§7). Mehrere Anlässe können gebündelt werden."""

    __tablename__ = "appointments"
    __table_args__ = (
        CheckConstraint(check_in("status", APPOINTMENT_STATUSES), name="status"),
        CheckConstraint("capacity IS NULL OR capacity > 0", name="capacity"),
        CheckConstraint("end_time IS NULL OR start_time IS NULL OR end_time > start_time", name="times"),
    )
    id: Mapped[uuid.UUID] = uuid_pk()
    provider_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("providers.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    day: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    start_time: Mapped[time | None] = mapped_column(Time)
    end_time: Mapped[time | None] = mapped_column(Time)
    place: Mapped[str] = mapped_column(String(300), nullable=False)
    location_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("locations.id", ondelete="SET NULL"))
    capacity: Mapped[int | None] = mapped_column(Integer)
    # Organisatorischer Hinweis (z. B. Raum); keine medizinischen Angaben
    note: Mapped[str | None] = mapped_column(String(300))
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="geplant")
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = created_at()
    updated_at: Mapped[datetime] = updated_at()
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    __mapper_args__ = {"version_id_col": version}


class AppointmentChange(Base):
    """Versionierte Änderung bzw. Absage eines Termins (§7: Änderungen werden dokumentiert)."""

    __tablename__ = "appointment_changes"
    id: Mapped[uuid.UUID] = uuid_pk()
    appointment_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("appointments.id", ondelete="CASCADE"), nullable=False, index=True
    )
    kind: Mapped[str] = mapped_column(String(20), nullable=False)  # geaendert | abgesagt
    before: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    after: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    reason: Mapped[str] = mapped_column(String(300), nullable=False)
    changed_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = created_at()


class AppointmentCase(Base):
    """Zuordnung eines Vorsorgefalls zu einem Termin mit eigenem Terminstatus (§7, A13)."""

    __tablename__ = "appointment_cases"
    __table_args__ = (
        CheckConstraint(check_in("status", ASSIGNMENT_STATUSES), name="status"),
        UniqueConstraint("appointment_id", "case_id", name="uq_appointment_cases"),
        # Ein Fall hat höchstens einen aktiven Termin
        Index(
            "uq_appointment_cases_active",
            "case_id",
            unique=True,
            postgresql_where=text("status IN ('geplant', 'verschoben')"),
        ),
    )
    id: Mapped[uuid.UUID] = uuid_pk()
    appointment_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("appointments.id", ondelete="CASCADE"), nullable=False, index=True
    )
    case_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("care_cases.id", ondelete="CASCADE"), nullable=False, index=True
    )
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="geplant")
    status_changed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    assigned_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = created_at()

    appointment: Mapped[Appointment] = relationship()


class LetterTemplate(Base):
    """Textvorlage je Art, optional überschrieben für eine Maßnahme und/oder einen Standort (§8.2)."""

    __tablename__ = "letter_templates"
    __table_args__ = (
        CheckConstraint(check_in("kind", LETTER_KINDS), name="kind"),
        Index(
            "uq_letter_templates_scope",
            "kind",
            text("coalesce(measure_id, '00000000-0000-0000-0000-000000000000'::uuid)"),
            text("coalesce(location_id, '00000000-0000-0000-0000-000000000000'::uuid)"),
            unique=True,
        ),
    )
    id: Mapped[uuid.UUID] = uuid_pk()
    kind: Mapped[str] = mapped_column(String(20), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    measure_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("measures.id", ondelete="RESTRICT"))
    location_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("locations.id", ondelete="RESTRICT"))
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = created_at()
    updated_at: Mapped[datetime] = updated_at()


class LetterTemplateVersion(Base):
    """Fassung einer Textvorlage. Freigegebene Fassungen sind unveränderlich (§8.2 Versionierung)."""

    __tablename__ = "letter_template_versions"
    __table_args__ = (
        CheckConstraint(check_in("status", TEMPLATE_VERSION_STATUSES), name="status"),
        UniqueConstraint("template_id", "number", name="uq_letter_template_versions"),
        Index(
            "uq_letter_template_versions_draft",
            "template_id",
            unique=True,
            postgresql_where=text("status = 'entwurf'"),
        ),
        Index(
            "uq_letter_template_versions_released",
            "template_id",
            unique=True,
            postgresql_where=text("status = 'freigegeben'"),
        ),
    )
    id: Mapped[uuid.UUID] = uuid_pk()
    template_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("letter_templates.id", ondelete="CASCADE"), nullable=False, index=True
    )
    number: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="entwurf")
    # PDF-Inhalt als bereinigtes HTML, E-Mail-Betreff und -Text als reiner Text (§8.2)
    pdf_body: Mapped[str] = mapped_column(Text, nullable=False, default="")
    email_subject: Mapped[str] = mapped_column(String(300), nullable=False, default="")
    email_body: Mapped[str] = mapped_column(Text, nullable=False, default="")
    # Bei Angebotsvorsorge: ausdrücklich bestätigte AMR-5.1-Inhalte (fachliche Freigabe, keine Textprüfung)
    release_checklist: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    released_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    released_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = created_at()
    updated_at: Mapped[datetime] = updated_at()
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    __mapper_args__ = {"version_id_col": version}


class Letterhead(Base):
    """PDF-Briefpapier (DIN A4) als Hintergrund (§8.1). Die Datei ist unveränderlich; Maße in Millimetern."""

    __tablename__ = "letterheads"
    __table_args__ = (
        CheckConstraint(check_in("follow_page", FOLLOW_PAGE_MODES), name="follow_page"),
        CheckConstraint("valid_until IS NULL OR valid_from IS NULL OR valid_until >= valid_from", name="period"),
    )
    id: Mapped[uuid.UUID] = uuid_pk()
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    valid_from: Mapped[date | None] = mapped_column(Date)
    valid_until: Mapped[date | None] = mapped_column(Date)
    org_unit_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("org_units.id", ondelete="SET NULL"))
    location_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("locations.id", ondelete="SET NULL"))
    data: Mapped[bytes] = mapped_column(LargeBinary, nullable=False, deferred=True)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    size: Mapped[int] = mapped_column(Integer, nullable=False)
    page_count: Mapped[int] = mapped_column(Integer, nullable=False)
    # Layout (DIN 5008 Form B als Vorgabe)
    address_left: Mapped[int] = mapped_column(Integer, nullable=False, default=20)
    address_top: Mapped[int] = mapped_column(Integer, nullable=False, default=45)
    margin_left: Mapped[int] = mapped_column(Integer, nullable=False, default=25)
    margin_right: Mapped[int] = mapped_column(Integer, nullable=False, default=20)
    first_top: Mapped[int] = mapped_column(Integer, nullable=False, default=100)
    first_bottom: Mapped[int] = mapped_column(Integer, nullable=False, default=25)
    follow_top: Mapped[int] = mapped_column(Integer, nullable=False, default=25)
    follow_bottom: Mapped[int] = mapped_column(Integer, nullable=False, default=25)
    follow_page: Mapped[str] = mapped_column(String(10), nullable=False, default="seite2")
    # QR-Code zur Quittierung (§8.2 einladung.qr_code): linke obere Ecke und Kantenlänge in mm
    qr_left: Mapped[int] = mapped_column(Integer, nullable=False, default=165)
    qr_top: Mapped[int] = mapped_column(Integer, nullable=False, default=50)
    qr_size: Mapped[int] = mapped_column(Integer, nullable=False, default=25)
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = created_at()
    updated_at: Mapped[datetime] = updated_at()
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    __mapper_args__ = {"version_id_col": version}


class Letter(Base):
    """Personalisiertes Schreiben an eine beschäftigte Person (§7, §8.3) mit Versandnachweis.

    Ab der Freigabe sind PDF, Betreff und Text eingefroren; Vorlage und Briefpapier bleiben als
    Bezug erhalten. Eine erneute Übermittlung erzeugt keinen zweiten Versandauftrag ohne ausdrückliche
    Aktion (A09).
    """

    __tablename__ = "letters"
    __table_args__ = (
        CheckConstraint(check_in("kind", LETTER_KINDS), name="kind"),
        CheckConstraint(check_in("channel", LETTER_CHANNELS), name="channel"),
        CheckConstraint(check_in("status", LETTER_STATUSES), name="status"),
        CheckConstraint("status = 'entwurf' OR status = 'storniert' OR pdf_sha256 IS NOT NULL", name="frozen"),
    )
    id: Mapped[uuid.UUID] = uuid_pk()
    # Nicht sprechende Referenz für autorisierte Suche (§8.2 einladung.referenz)
    reference: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    employee_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True
    )
    kind: Mapped[str] = mapped_column(String(20), nullable=False)
    channel: Mapped[str] = mapped_column(String(10), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="entwurf")
    appointment_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("appointments.id", ondelete="SET NULL"), index=True
    )
    template_version_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("letter_template_versions.id", ondelete="RESTRICT")
    )
    letterhead_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("letterheads.id", ondelete="RESTRICT"))
    response_by: Mapped[date | None] = mapped_column(Date)
    # Änderungsmitteilung bzw. Absage zu einem früheren Schreiben
    supersedes_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("letters.id", ondelete="SET NULL"))
    # Bisheriger Termin als Text (Variable termin.vorher bei Änderungsmitteilung und Absage)
    appointment_before: Mapped[str | None] = mapped_column(String(300))
    batch_id: Mapped[uuid.UUID | None] = mapped_column(index=True)
    # Eingefrorener Inhalt ab Freigabe
    to_address: Mapped[str | None] = mapped_column(String(320))
    email_subject: Mapped[str | None] = mapped_column(String(300))
    email_body: Mapped[str | None] = mapped_column(Text)
    pdf_data: Mapped[bytes | None] = mapped_column(LargeBinary, deferred=True)
    pdf_sha256: Mapped[str | None] = mapped_column(String(64))
    # Inhalt (PDF, E-Mail-Text) nach Ablauf der Aufbewahrungsfrist entfernt; Versandnachweis bleibt (Phase 5)
    content_removed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    released_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    released_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    email_message_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("email_messages.id", ondelete="SET NULL"))
    send_attempt: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Dokumentierte Übergabe ohne E-Mail (Papier, persönlich)
    handed_over_on: Mapped[date | None] = mapped_column(Date)
    handover_note: Mapped[str | None] = mapped_column(String(300))
    # Versandfehler bzw. Rückläufer: Klärfall bis zur erneuten Übermittlung
    failure_note: Mapped[str | None] = mapped_column(String(500))
    failed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    cancel_reason: Mapped[str | None] = mapped_column(String(300))
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = created_at()
    updated_at: Mapped[datetime] = updated_at()
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    __mapper_args__ = {"version_id_col": version}

    cases: Mapped[list["LetterCase"]] = relationship(back_populates="letter", cascade="all, delete-orphan")


class LetterCase(Base):
    """Vorsorgeanlass in einem Schreiben; mehrere Anlässe je Schreiben möglich (A13, A21)."""

    __tablename__ = "letter_cases"
    __table_args__ = (UniqueConstraint("letter_id", "case_id", name="uq_letter_cases"),)
    id: Mapped[uuid.UUID] = uuid_pk()
    letter_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("letters.id", ondelete="CASCADE"), nullable=False)
    case_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("care_cases.id", ondelete="CASCADE"), nullable=False, index=True
    )
    # Angebotsnachweis, der mit Versand bzw. Übergabe entsteht
    offer_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("offers.id", ondelete="SET NULL"))

    letter: Mapped[Letter] = relationship(back_populates="cases")


class NotificationMailPreference(Base):
    """Benachrichtigung zusätzlich per E-Mail, je Person und Art an- oder abschaltbar (TA-M08)."""

    __tablename__ = "notification_mail_preferences"
    __table_args__ = (UniqueConstraint("user_id", "type", name="uq_notification_mail_preferences"),)
    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    type: Mapped[str] = mapped_column(String(50), nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    updated_at: Mapped[datetime] = updated_at()


class LetterQrCode(Base):
    """Nicht sprechende, widerrufbare QR-Referenz eines Schreibens (§7.2).

    Gespeichert wird nur der SHA-256-Wert des Codes; der Code selbst steht ausschließlich im
    eingefrorenen PDF. Höchstens ein gültiger Code je Schreiben; ein neu freigegebenes Schreiben
    erhält einen neuen Code, der alte wird gesperrt.
    """

    __tablename__ = "letter_qr_codes"
    __table_args__ = (
        Index(
            "uq_letter_qr_codes_active",
            "letter_id",
            unique=True,
            postgresql_where=text("revoked_at IS NULL"),
        ),
    )
    id: Mapped[uuid.UUID] = uuid_pk()
    letter_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("letters.id", ondelete="CASCADE"), nullable=False, index=True
    )
    token_hash: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    issued_at: Mapped[datetime] = created_at()
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revoked_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    revoke_reason: Mapped[str | None] = mapped_column(String(300))
