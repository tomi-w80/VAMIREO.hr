"""Schnittstellenmodelle des Anwendungsbereichs (Vorsorge)."""

import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import ORM

MeasureType = Literal["pflicht", "angebot", "wunsch", "freiwillig"]
Channel = Literal["email", "papier", "persoenlich", "sonstig"]
Response = Literal["offen", "angenommen", "abgelehnt"]
NextDateMode = Literal["datum", "keine_angabe"]
EvidenceBasis = Literal["vorsorgebescheinigung", "sonstiger_nachweis"]
CertificateStatus = Literal["ausstehend", "vorhanden", "geprueft"]


class LocationIn(BaseModel):
    name: str = Field(max_length=200)
    street: str | None = Field(None, max_length=300)
    postal_code: str | None = Field(None, max_length=20)
    city: str | None = Field(None, max_length=200)
    active: bool = True


class LocationOut(ORM):
    id: uuid.UUID
    name: str
    street: str | None
    postal_code: str | None
    city: str | None
    active: bool


class ProviderIn(BaseModel):
    name: str = Field(max_length=200)
    contact_person: str | None = Field(None, max_length=200)
    phone: str | None = Field(None, max_length=50)
    email: str | None = Field(None, max_length=320)
    street: str | None = Field(None, max_length=300)
    postal_code: str | None = Field(None, max_length=20)
    city: str | None = Field(None, max_length=200)
    exam_locations: list[str] = Field(default_factory=list, max_length=30)
    booking_instructions: str | None = Field(None, max_length=2000)
    active: bool = True


class ProviderMemberOut(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    user_name: str
    valid_until: date | None


class ProviderOut(ORM):
    id: uuid.UUID
    name: str
    contact_person: str | None
    phone: str | None
    email: str | None
    street: str | None
    postal_code: str | None
    city: str | None
    exam_locations: list[str]
    booking_instructions: str | None
    active: bool
    members: list[ProviderMemberOut] = []


class ProviderMemberIn(BaseModel):
    user_id: uuid.UUID
    valid_until: date | None = None


class MeasureIn(BaseModel):
    code: str = Field(max_length=50)
    title: str = Field(max_length=200)
    description: str | None = Field(None, max_length=4000)
    hazard: str = Field("", max_length=300)
    type: MeasureType
    subsequent: bool = False
    is_vaccination_offer: bool = False
    is_health_offer: bool = False
    legal_basis: str | None = Field(None, max_length=300)
    gbu_reference: str | None = Field(None, max_length=200)
    lead_months: int = Field(3, ge=0, le=12)
    second_months: int | None = Field(12, ge=1, le=120)
    repeat_months: int | None = Field(36, ge=1, le=120)
    reminder_days: list[int] = Field(default_factory=lambda: [90, 60, 30], max_length=6)
    provider_id: uuid.UUID | None = None
    valid_from: date | None = None
    valid_until: date | None = None


class MeasureOut(ORM):
    id: uuid.UUID
    code: str
    title: str
    description: str | None
    hazard: str
    type: str
    subsequent: bool
    is_vaccination_offer: bool
    is_health_offer: bool
    legal_basis: str | None
    gbu_reference: str | None
    lead_months: int
    second_months: int | None
    repeat_months: int | None
    reminder_days: list[int]
    provider_id: uuid.UUID | None
    valid_from: date | None
    valid_until: date | None
    status: str
    revision: int
    released_at: datetime | None
    version: int
    profile_names: list[str] = []


class MeasureStatusIn(BaseModel):
    status: Literal["entwurf", "freigegeben", "deaktiviert"]


class ImpactOut(BaseModel):
    employees: int
    open_cases: int


class SyncOut(BaseModel):
    employees: int = 0
    created: int = 0
    updated: int = 0
    ended: int = 0
    subsequent: int = 0


class ProfileMeasureIn(BaseModel):
    measure_id: uuid.UUID
    type_override: MeasureType | None = None
    second_months_override: int | None = Field(None, ge=1, le=120)
    repeat_months_override: int | None = Field(None, ge=1, le=120)


class ProfileMeasureOut(BaseModel):
    measure_id: uuid.UUID
    code: str
    title: str
    type: str
    type_override: str | None
    second_months: int | None
    repeat_months: int | None
    second_months_override: int | None
    repeat_months_override: int | None
    measure_status: str


class ProfileIn(BaseModel):
    name: str = Field(max_length=200)
    description: str | None = Field(None, max_length=4000)
    gbu_reference: str | None = Field(None, max_length=200)
    valid_from: date | None = None
    valid_until: date | None = None


class ProfileOut(ORM):
    id: uuid.UUID
    name: str
    description: str | None
    gbu_reference: str | None
    valid_from: date | None
    valid_until: date | None
    released: bool
    released_at: datetime | None
    measures: list[ProfileMeasureOut] = []
    employee_count: int = 0


class ReleaseIn(BaseModel):
    released: bool


# --- Beschäftigte -------------------------------------------------------------------------------------------


class EmployeeIn(BaseModel):
    personnel_number: str = Field(max_length=50)
    salutation: str | None = Field(None, max_length=50)
    first_name: str = Field(max_length=200)
    last_name: str = Field(max_length=200)
    email: str | None = Field(None, max_length=320)
    street: str | None = Field(None, max_length=300)
    postal_code: str | None = Field(None, max_length=20)
    city: str | None = Field(None, max_length=200)
    org_unit_id: uuid.UUID | None = None
    location_id: uuid.UUID | None = None
    employment_start: date | None = None
    employment_end: date | None = None


class EmployeeUpdate(EmployeeIn):
    version: int


class EmployeeProfileOut(BaseModel):
    id: uuid.UUID
    profile_id: uuid.UUID
    profile_name: str
    valid_from: date | None
    valid_until: date | None
    is_primary: bool
    active: bool


class EmployeeListItem(BaseModel):
    id: uuid.UUID
    personnel_number: str
    first_name: str
    last_name: str
    org_unit_name: str | None
    location_name: str | None
    status: str
    profile_names: list[str]
    clarifications: list[str]
    worst_light: str | None = None


class EmployeeOut(EmployeeListItem):
    model_config = ConfigDict(from_attributes=True)
    salutation: str | None
    email: str | None
    street: str | None
    postal_code: str | None
    city: str | None
    org_unit_id: uuid.UUID | None
    location_id: uuid.UUID | None
    employment_start: date | None
    employment_end: date | None
    version: int
    profiles: list[EmployeeProfileOut]
    can_manage: bool = False
    can_read_cases: bool = False


class EmployeeProfileIn(BaseModel):
    profile_id: uuid.UUID
    valid_from: date | None = None
    valid_until: date | None = None
    is_primary: bool = False


class EmployeeProfileEnd(BaseModel):
    valid_until: date


class ImportRowOut(BaseModel):
    line: int
    personnel_number: str | None
    action: str
    errors: list[str]
    changes: list[str]
    profiles_added: list[str]


class ImportOut(BaseModel):
    headers: list[str]
    mapping: dict[str, str]
    fields: dict[str, str]
    rows: list[ImportRowOut]
    applied: bool
    summary: dict[str, int]


# --- Fälle --------------------------------------------------------------------------------------------------


class StepOut(BaseModel):
    text: str
    source: str


class CaseListItem(BaseModel):
    id: uuid.UUID
    employee_id: uuid.UUID
    employee_name: str
    personnel_number: str
    org_unit_name: str | None
    location_name: str | None
    measure_id: uuid.UUID
    measure_code: str
    measure_title: str
    type: str
    origin: str
    status: str
    due_date: date | None
    light: str | None
    clarifications: list[str]
    provider_name: str | None
    last_offer_on: date | None = None
    last_participation_on: date | None = None
    open_response: bool = False
    certificate_missing: bool = False


class OfferOut(ORM):
    id: uuid.UUID
    offered_on: date
    channel: str
    response: str
    response_on: date | None
    created_at: datetime
    voided_at: datetime | None
    void_reason: str | None
    recorded_by_name: str | None = None


class CertificateMeta(BaseModel):
    """Nur Metadaten der hochgeladenen Bescheinigung; der Inhalt wird gesondert und protokolliert abgerufen."""

    id: uuid.UUID
    mime: str
    size: int
    uploaded_via: str
    uploaded_at: datetime


class CertificateRemoveIn(BaseModel):
    reason: str = Field(min_length=5, max_length=500)


class CompletionOut(ORM):
    id: uuid.UUID
    performed_on: date
    source: str
    evidence_basis: str | None
    evidence_reference: str | None
    next_date: date | None
    next_date_mode: str
    certificate_status: str
    certificate_date: date | None
    created_at: datetime
    superseded_at: datetime | None
    corrects_id: uuid.UUID | None
    correction_reason: str | None
    recorded_by_name: str | None = None
    letter_reference: str | None = None
    certificate: CertificateMeta | None = None


class CaseOut(CaseListItem):
    reason: str | None
    activity_start: date | None
    activity_end: date | None
    second_months: int | None
    repeat_months: int | None
    lead_months: int
    conflict: str | None
    conflict_confirmed_at: datetime | None
    history: str
    target_date: date | None
    provider_id: uuid.UUID | None
    end_reason: str | None
    phase: str
    planning_from: date | None
    physician_next_date: date | None
    hints: list[str]
    steps: list[StepOut]
    source_profiles: list[str]
    offers: list[OfferOut]
    completions: list[CompletionOut]
    measure_hazard: str
    measure_legal_basis: str | None
    subsequent: bool
    version: int
    permissions: list[str]


class CaseStatusItem(BaseModel):
    """Bereichsleitung: nur notwendige Organisationsinformationen bei Pflichtvorsorge (§4)."""

    id: uuid.UUID
    employee_name: str
    org_unit_name: str | None
    measure_title: str
    due_date: date | None
    light: str | None
    action_required: bool
    # Geplanter Termin (Organisationsinformation für die Freistellung, §7)
    appointment_day: date | None = None


class IndividualCaseIn(BaseModel):
    employee_id: uuid.UUID
    measure_id: uuid.UUID
    reason: str = Field(min_length=5, max_length=500)
    type: MeasureType | None = None
    activity_start: date | None = None
    target_date: date | None = None


class CaseUpdate(BaseModel):
    version: int
    activity_start: date | None = None
    target_date: date | None = None
    provider_id: uuid.UUID | None = None


class ReasonIn(BaseModel):
    reason: str = Field(min_length=5, max_length=300)


class OfferIn(BaseModel):
    offered_on: date
    channel: Channel


class OfferResponseIn(BaseModel):
    model_config = ConfigDict(extra="forbid")  # keine medizinischen Freitexte oder Ablehnungsgründe (§9)

    response: Response
    response_on: date | None = None


class CompletionIn(BaseModel):
    model_config = ConfigDict(extra="forbid")  # keine medizinischen Freitexte oder Ablehnungsgründe (§9)

    performed_on: date
    next_date_mode: NextDateMode
    next_date: date | None = None
    evidence_basis: EvidenceBasis | None = None
    evidence_reference: str | None = Field(None, max_length=200)
    idempotency_key: str | None = Field(None, min_length=8, max_length=200)


class CorrectionIn(BaseModel):
    model_config = ConfigDict(extra="forbid")  # keine medizinischen Freitexte oder Ablehnungsgründe (§9)

    reason: str = Field(min_length=5, max_length=300)
    withdraw: bool = False
    data: CompletionIn | None = None


class CertificateIn(BaseModel):
    status: CertificateStatus
    certificate_date: date | None = None


class BulkOfferIn(BaseModel):
    case_ids: list[uuid.UUID] = Field(min_length=1, max_length=500)
    offered_on: date
    channel: Channel


class BulkResult(BaseModel):
    done: int
    skipped: int
    errors: list[str]
