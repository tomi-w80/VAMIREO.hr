"""Anpassbare Jahresplanung (Pflichtenheft §7.1; Phase 4).

Ein Jahresplan enthält organisatorische Planeinträge (Praxistage, Zeitfenster, Ersatztermine) – niemals
Personen, Diagnosen oder medizinische Freitexte. Fälligkeiten der Vorsorgefälle werden durch den Plan nicht
verändert; Termine entstehen erst ausdrücklich über die Terminverwaltung (app/services/appointments.py).

Planstände: Jede Änderung an einem Stand, dem bereits zugestimmt oder der bereits freigegeben wurde, eröffnet
einen neuen Stand (`revision`). Zustimmungen gelten je Stand; die Freigabe prüft, ob nach der letzten
wesentlichen Änderung beide Beteiligten zugestimmt haben.
"""

import uuid
from datetime import date, datetime, time

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Time,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models._types import check_in, created_at, updated_at, uuid_pk

PLAN_STATUSES = ("entwurf", "in_abstimmung", "abgestimmt", "freigegeben", "geaendert")
PLAN_ITEM_KINDS = ("praxistag", "zeitfenster", "ersatztermin")
PLAN_ITEM_STATUSES = ("aktiv", "entfallen")
#: Beteiligte der Abstimmung (§7.1)
REVIEW_PARTIES = ("betriebsarzt", "arbeitsschutz")
REVIEW_RESULTS = ("zugestimmt", "rueckmeldung")
REVIEW_CHANNELS = ("konto", "extern")
PROPOSAL_PARTIES = ("betriebsarzt", "arbeitsschutz", "bereichsleitung")
PROPOSAL_KINDS = ("neu", "aenderung", "entfall")
PROPOSAL_STATUSES = ("offen", "uebernommen", "abgelehnt")


class AnnualPlan(Base):
    __tablename__ = "annual_plans"
    __table_args__ = (
        CheckConstraint(check_in("status", PLAN_STATUSES), name="status"),
        CheckConstraint("year BETWEEN 2000 AND 2100", name="year"),
        CheckConstraint("revision >= 1", name="revision"),
    )
    id: Mapped[uuid.UUID] = uuid_pk()
    year: Mapped[int] = mapped_column(Integer, nullable=False, unique=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="entwurf")
    revision: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    # Stand, dem zuletzt zugestimmt oder der freigegeben wurde – Änderungen danach eröffnen einen neuen Stand
    frozen_revision: Mapped[int | None] = mapped_column(Integer)
    # Stand der letzten wesentlichen Änderung nach Beginn der Abstimmung
    substantial_revision: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    review_started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    released_revision: Mapped[int | None] = mapped_column(Integer)
    released_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    released_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    # Planeinträge des zuletzt freigegebenen Stands (Export für Rollen ohne Bearbeitungsrecht, A28)
    released_snapshot: Mapped[list | None] = mapped_column(JSONB)
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = created_at()
    updated_at: Mapped[datetime] = updated_at()
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    __mapper_args__ = {"version_id_col": version}


class PlanItem(Base):
    """Praxistag, Zeitfenster oder Ersatztermin. Organisatorische Angaben, keine Personen."""

    __tablename__ = "plan_items"
    __table_args__ = (
        CheckConstraint(check_in("kind", PLAN_ITEM_KINDS), name="kind"),
        CheckConstraint(check_in("status", PLAN_ITEM_STATUSES), name="status"),
        CheckConstraint("capacity IS NULL OR capacity > 0", name="capacity"),
        CheckConstraint("end_time IS NULL OR start_time IS NULL OR end_time > start_time", name="times"),
        CheckConstraint("day_to >= day_from", name="period"),
        CheckConstraint("kind = 'zeitfenster' OR day_to = day_from", name="single_day"),
        CheckConstraint("kind <> 'ersatztermin' OR replaces_item_id IS NOT NULL", name="replacement"),
    )
    id: Mapped[uuid.UUID] = uuid_pk()
    plan_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("annual_plans.id", ondelete="CASCADE"), nullable=False, index=True
    )
    kind: Mapped[str] = mapped_column(String(20), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="aktiv")
    provider_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("providers.id", ondelete="RESTRICT"), nullable=False)
    location_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("locations.id", ondelete="SET NULL"))
    org_unit_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("org_units.id", ondelete="SET NULL"))
    measure_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("measures.id", ondelete="SET NULL"))
    day_from: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    day_to: Mapped[date] = mapped_column(Date, nullable=False)
    start_time: Mapped[time | None] = mapped_column(Time)
    end_time: Mapped[time | None] = mapped_column(Time)
    place: Mapped[str | None] = mapped_column(String(300))
    capacity: Mapped[int | None] = mapped_column(Integer)
    # Organisatorischer Hinweis (z. B. Raum); keine medizinischen Angaben
    note: Mapped[str | None] = mapped_column(String(300))
    series_id: Mapped[uuid.UUID | None] = mapped_column(index=True)
    replaces_item_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("plan_items.id", ondelete="SET NULL"))
    appointment_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("appointments.id", ondelete="SET NULL"), unique=True
    )
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = created_at()
    updated_at: Mapped[datetime] = updated_at()
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    __mapper_args__ = {"version_id_col": version}


class PlanProposal(Base):
    """Organisatorischer Vorschlag von Betriebsarzt, Arbeitsschutz oder Bereichsleitung (§4, §7.1)."""

    __tablename__ = "plan_proposals"
    __table_args__ = (
        CheckConstraint(check_in("party", PROPOSAL_PARTIES), name="party"),
        CheckConstraint(check_in("kind", PROPOSAL_KINDS), name="kind"),
        CheckConstraint(check_in("status", PROPOSAL_STATUSES), name="status"),
        CheckConstraint("kind = 'neu' OR item_id IS NOT NULL", name="target"),
    )
    id: Mapped[uuid.UUID] = uuid_pk()
    plan_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("annual_plans.id", ondelete="CASCADE"), nullable=False, index=True
    )
    item_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("plan_items.id", ondelete="SET NULL"))
    revision: Mapped[int] = mapped_column(Integer, nullable=False)
    party: Mapped[str] = mapped_column(String(20), nullable=False)
    kind: Mapped[str] = mapped_column(String(20), nullable=False)
    org_unit_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("org_units.id", ondelete="SET NULL"))
    # Vorgeschlagene Planangaben (Tag/Zeitraum, Dienst, Standort, Maßnahme, Kapazität)
    proposed: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    comment: Mapped[str] = mapped_column(String(500), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="offen")
    author_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = created_at()
    decided_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    decision_note: Mapped[str | None] = mapped_column(String(500))
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    __mapper_args__ = {"version_id_col": version}


class PlanReview(Base):
    """Dokumentierte Abstimmung eines Beteiligten zu einem Planstand (eigene Erklärung oder durch HR erfasst)."""

    __tablename__ = "plan_reviews"
    __table_args__ = (
        CheckConstraint(check_in("party", REVIEW_PARTIES), name="party"),
        CheckConstraint(check_in("result", REVIEW_RESULTS), name="result"),
        CheckConstraint(check_in("channel", REVIEW_CHANNELS), name="channel"),
        CheckConstraint("channel = 'konto' OR participant IS NOT NULL", name="external_participant"),
    )
    id: Mapped[uuid.UUID] = uuid_pk()
    plan_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("annual_plans.id", ondelete="CASCADE"), nullable=False, index=True
    )
    revision: Mapped[int] = mapped_column(Integer, nullable=False)
    party: Mapped[str] = mapped_column(String(20), nullable=False)
    result: Mapped[str] = mapped_column(String(20), nullable=False)
    channel: Mapped[str] = mapped_column(String(20), nullable=False)
    # Bei externer Abstimmung: Name und Art (Besprechung, E-Mail, Telefon) der Beteiligten
    participant: Mapped[str | None] = mapped_column(String(200))
    method: Mapped[str | None] = mapped_column(String(100))
    reviewed_on: Mapped[date] = mapped_column(Date, nullable=False)
    comment: Mapped[str | None] = mapped_column(String(500))
    user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = created_at()


class PlanChange(Base):
    """Änderungshistorie des Plans (§7.1). Unveränderlich."""

    __tablename__ = "plan_changes"
    id: Mapped[uuid.UUID] = uuid_pk()
    plan_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("annual_plans.id", ondelete="CASCADE"), nullable=False, index=True
    )
    revision: Mapped[int] = mapped_column(Integer, nullable=False)
    action: Mapped[str] = mapped_column(String(40), nullable=False)
    item_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("plan_items.id", ondelete="SET NULL"))
    substantial: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    summary: Mapped[str] = mapped_column(String(500), nullable=False)
    before: Mapped[dict | None] = mapped_column(JSONB)
    after: Mapped[dict | None] = mapped_column(JSONB)
    reason: Mapped[str | None] = mapped_column(String(300))
    actor_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = created_at()
