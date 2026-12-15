"""Schemas der Jahresplanung (Pflichtenheft §7.1)."""

import uuid
from datetime import date, datetime, time
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

ItemKind = Literal["praxistag", "zeitfenster", "ersatztermin"]
Party = Literal["betriebsarzt", "arbeitsschutz"]
ProposalParty = Literal["betriebsarzt", "arbeitsschutz", "bereichsleitung"]


class PlanIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    year: int = Field(ge=2000, le=2100)
    title: str | None = Field(None, max_length=200)


class PlanListItem(BaseModel):
    id: uuid.UUID
    year: int
    title: str
    status: str
    revision: int
    released_revision: int | None
    released_at: datetime | None
    items: int


class SeriesIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    interval: Literal["woechentlich", "zweiwoechentlich", "monatlich"]
    count: int = Field(ge=2, le=52)


class ItemFields(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: ItemKind
    provider_id: uuid.UUID
    day_from: date
    day_to: date | None = None
    location_id: uuid.UUID | None = None
    org_unit_id: uuid.UUID | None = None
    measure_id: uuid.UUID | None = None
    start_time: time | None = None
    end_time: time | None = None
    place: str | None = Field(None, max_length=300)
    capacity: int | None = Field(None, ge=1, le=500)
    note: str | None = Field(None, max_length=300)


class ChangeMeta(BaseModel):
    """Ob die Änderung wesentlich ist, entscheidet die Personalabteilung; ohne Angabe gilt der Vorschlag."""

    substantial: bool | None = None
    reason: str | None = Field(None, max_length=300)


class ItemIn(ItemFields, ChangeMeta):
    replaces_item_id: uuid.UUID | None = None
    series: SeriesIn | None = None


class ItemUpdate(ItemFields, ChangeMeta):
    version: int


class DropIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    reason: str = Field(min_length=5, max_length=300)
    substantial: bool | None = None


class SplitIn(ChangeMeta):
    model_config = ConfigDict(extra="forbid")
    day: date
    capacity: int | None = Field(None, ge=1, le=500)


class MergeIn(ChangeMeta):
    model_config = ConfigDict(extra="forbid")
    item_ids: list[uuid.UUID] = Field(min_length=1, max_length=20)


class ItemOut(BaseModel):
    id: uuid.UUID
    kind: str
    status: str
    provider_id: uuid.UUID
    provider_name: str
    location_id: uuid.UUID | None
    location_name: str | None
    org_unit_id: uuid.UUID | None
    org_unit_name: str | None
    measure_id: uuid.UUID | None
    measure_label: str | None
    day_from: date
    day_to: date
    start_time: time | None
    end_time: time | None
    place: str | None
    capacity: int | None
    note: str | None
    series_id: uuid.UUID | None
    replaces_item_id: uuid.UUID | None
    appointment_id: uuid.UUID | None
    appointment_status: str | None
    version: int


class ReviewIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    party: Party
    result: Literal["zugestimmt", "rueckmeldung"]
    channel: Literal["konto", "extern"]
    reviewed_on: date
    participant: str | None = Field(None, max_length=200)
    method: str | None = Field(None, max_length=100)
    comment: str | None = Field(None, max_length=500)


class ReviewOut(BaseModel):
    id: uuid.UUID
    revision: int
    party: str
    result: str
    channel: str
    participant: str | None
    method: str | None
    reviewed_on: date
    comment: str | None
    recorded_by: str | None
    created_at: datetime
    current: bool


class ProposedFields(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: ItemKind | None = None
    provider_id: uuid.UUID | None = None
    day_from: date | None = None
    day_to: date | None = None
    location_id: uuid.UUID | None = None
    measure_id: uuid.UUID | None = None
    start_time: time | None = None
    end_time: time | None = None
    place: str | None = Field(None, max_length=300)
    capacity: int | None = Field(None, ge=1, le=500)


class ProposalIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    party: ProposalParty
    kind: Literal["neu", "aenderung", "entfall"]
    item_id: uuid.UUID | None = None
    org_unit_id: uuid.UUID | None = None
    proposed: ProposedFields = Field(default_factory=ProposedFields)
    comment: str = Field(min_length=5, max_length=500)


class DecideIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    accept: bool
    apply: bool = True
    note: str | None = Field(None, max_length=500)
    substantial: bool | None = None


class ProposalOut(BaseModel):
    id: uuid.UUID
    revision: int
    party: str
    kind: str
    item_id: uuid.UUID | None
    org_unit_id: uuid.UUID | None
    org_unit_name: str | None
    proposed: dict
    comment: str
    status: str
    author: str | None
    created_at: datetime
    decided_by: str | None
    decided_at: datetime | None
    decision_note: str | None
    own: bool


class ChangeOut(BaseModel):
    id: uuid.UUID
    revision: int
    action: str
    item_id: uuid.UUID | None
    substantial: bool
    summary: str
    before: dict | None
    after: dict | None
    reason: str | None
    actor: str | None
    created_at: datetime


class ApprovalOut(BaseModel):
    party: str
    review: ReviewOut | None


class PlanCan(BaseModel):
    manage: bool
    release: bool
    propose: bool
    review_physician: bool
    review_safety: bool
    analysis: bool
    appointments: bool
    export: bool
    export_current: bool


class PlanOut(BaseModel):
    id: uuid.UUID
    year: int
    title: str
    status: str
    revision: int
    substantial_revision: int
    review_started_at: datetime | None
    released_revision: int | None
    released_at: datetime | None
    released_by: str | None
    approvals: list[ApprovalOut]
    release_blockers: list[str]
    items: list[ItemOut]
    reviews: list[ReviewOut]
    proposals: list[ProposalOut]
    changes: list[ChangeOut]
    can: PlanCan
    version: int


class ChangeResultOut(BaseModel):
    items: list[uuid.UUID]
    notices: list[uuid.UUID]


class MonthOut(BaseModel):
    month: str
    due: int
    covered: int
    scheduled: int
    uncovered: int
    capacity: int
    items: int
    items_without_capacity: int
    performed: int


class GapOut(BaseModel):
    month: str
    reason: str
    count: int
    earliest_due: date
    provider_id: uuid.UUID | None
    provider_name: str | None
    location_id: uuid.UUID | None
    location_name: str | None
    measure_id: uuid.UUID
    measure_label: str
    suggested_from: date | None
    suggested_to: date | None


class AnalysisOut(BaseModel):
    year: int
    today: date
    months: list[MonthOut]
    gaps: list[GapOut]
    overdue: int
    load: dict[str, int]
    overlaps: list[tuple[uuid.UUID, uuid.UUID]]
