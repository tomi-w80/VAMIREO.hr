"""Schnittstellenmodelle für Termine, Textvorlagen, Briefpapier und Schreiben (Pflichtenheft §7, §8)."""

import uuid
from datetime import date, datetime, time
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.common import ORM

LetterKind = Literal["angebot", "pflicht", "freiwillig", "wunsch", "erinnerung", "terminaenderung", "absage"]
LetterChannel = Literal["email", "papier"]


# --- Termine -----------------------------------------------------------------------------------------------


class AppointmentIn(BaseModel):
    provider_id: uuid.UUID
    day: date
    start_time: time | None = None
    end_time: time | None = None
    place: str = Field(min_length=2, max_length=300)
    location_id: uuid.UUID | None = None
    capacity: int | None = Field(None, ge=1, le=500)
    note: str | None = Field(None, max_length=500)


class AppointmentUpdate(AppointmentIn):
    version: int
    reason: str | None = Field(None, max_length=300)


class WarningOut(BaseModel):
    code: str
    text: str
    case_id: uuid.UUID | None = None


class AppointmentListItem(BaseModel):
    id: uuid.UUID
    provider_id: uuid.UUID
    provider_name: str
    day: date
    start_time: time | None
    end_time: time | None
    place: str
    location_name: str | None
    capacity: int | None
    status: str
    assigned: int
    warnings: list[WarningOut] = []


class AssignmentOut(BaseModel):
    id: uuid.UUID
    case_id: uuid.UUID
    employee_id: uuid.UUID
    employee_name: str
    personnel_number: str
    measure_title: str
    type: str
    due_date: date | None
    status: str
    status_changed_at: datetime


class AppointmentChangeOut(BaseModel):
    kind: str
    before: dict
    after: dict | None
    reason: str | None
    changed_at: datetime
    changed_by_name: str | None


class AppointmentOut(AppointmentListItem):
    note: str | None
    version: int
    assignments: list[AssignmentOut]
    hidden_assignments: int
    changes: list[AppointmentChangeOut]
    letters: list["LetterListItem"]


class AssignIn(BaseModel):
    case_ids: list[uuid.UUID] = Field(min_length=1, max_length=200)


class AssignOut(BaseModel):
    assigned: list[uuid.UUID]
    warnings: list[WarningOut]


class AssignmentStatusIn(BaseModel):
    status: Literal["abgesagt", "nicht_wahrgenommen", "wahrgenommen", "geplant"]


class AppointmentReasonIn(BaseModel):
    reason: str = Field(min_length=5, max_length=300)


class AppointmentChangeResult(BaseModel):
    message: str
    notices: list[uuid.UUID]


# --- Schreiben ---------------------------------------------------------------------------------------------


class LetterCaseOut(BaseModel):
    case_id: uuid.UUID
    measure_title: str
    type: str
    due_date: date | None
    offer_id: uuid.UUID | None


class LetterListItem(BaseModel):
    id: uuid.UUID
    reference: str
    employee_id: uuid.UUID
    employee_name: str
    personnel_number: str
    kind: str
    channel: str
    status: str
    appointment_id: uuid.UUID | None
    appointment_text: str | None
    response_by: date | None
    batch_id: uuid.UUID | None
    measures: list[str]
    created_at: datetime
    released_at: datetime | None
    sent_at: datetime | None
    handed_over_on: date | None
    failure_note: str | None


class QrOut(BaseModel):
    """Zustand des QR-Codes eines Schreibens. Der Code selbst ist nur im PDF enthalten."""

    status: str  # gueltig | abgelaufen | gesperrt
    valid_until: date
    issued_at: datetime
    revoked_at: datetime | None
    revoke_reason: str | None


class LetterOut(LetterListItem):
    version: int
    cases: list[LetterCaseOut]
    to_address: str | None
    email_subject: str | None
    email_body: str | None
    letterhead_id: uuid.UUID | None
    template_version_id: uuid.UUID | None
    template_label: str | None
    supersedes_id: uuid.UUID | None
    appointment_before: str | None
    send_attempt: int
    mail_status: str | None
    handover_note: str | None
    cancel_reason: str | None
    has_pdf: bool
    content_removed_at: datetime | None = None
    qr: QrOut | None = None


class DraftsIn(BaseModel):
    case_ids: list[uuid.UUID] = Field(min_length=1, max_length=500)
    appointment_id: uuid.UUID | None = None
    channel: LetterChannel | None = None
    response_by: date | None = None
    kind: LetterKind | None = None


class SkippedOut(BaseModel):
    case_id: uuid.UUID
    reason: str


class DraftsOut(BaseModel):
    letters: list[uuid.UUID]
    batch_id: uuid.UUID | None
    skipped: list[SkippedOut]
    warnings: list[str]


class LetterUpdate(BaseModel):
    version: int
    channel: LetterChannel
    response_by: date | None = None
    letterhead_id: uuid.UUID | None = None


class LetterCheckOut(BaseModel):
    problems: list[str]
    warnings: list[str]
    subject: str
    body: str
    template_label: str | None
    letterhead_name: str | None


class LetterIdsIn(BaseModel):
    letter_ids: list[uuid.UUID] = Field(min_length=1, max_length=500)


class BatchItemOut(BaseModel):
    letter_id: uuid.UUID
    reference: str
    employee_name: str
    ok: bool
    status: str
    message: str


class BatchOut(BaseModel):
    items: list[BatchItemOut]


class HandoverIn(BaseModel):
    on: date
    how: Literal["papier", "persoenlich"]
    note: str | None = Field(None, max_length=300)


class NoteIn(BaseModel):
    note: str = Field(min_length=5, max_length=400)


class CancelIn(BaseModel):
    reason: str = Field(min_length=5, max_length=300)


class SuggestionOut(BaseModel):
    case_id: uuid.UUID
    employee_id: uuid.UUID
    employee_name: str
    personnel_number: str
    org_unit_name: str | None
    location_name: str | None
    measure_title: str
    type: str
    due_date: date | None
    light: str
    provider_id: uuid.UUID | None
    provider_name: str | None
    has_email: bool
    has_address: bool
    appointment_text: str | None


# --- Textvorlagen ------------------------------------------------------------------------------------------


class TemplateIn(BaseModel):
    kind: LetterKind
    name: str = Field(min_length=2, max_length=200)
    measure_id: uuid.UUID | None = None
    location_id: uuid.UUID | None = None


class TemplateListItem(BaseModel):
    id: uuid.UUID
    kind: str
    name: str
    measure_id: uuid.UUID | None
    measure_title: str | None
    location_id: uuid.UUID | None
    location_name: str | None
    active: bool
    released_number: int | None
    released_at: datetime | None
    has_draft: bool


class TemplateVersionOut(ORM):
    id: uuid.UUID
    number: int
    status: str
    pdf_body: str
    email_subject: str
    email_body: str
    release_checklist: dict
    released_at: datetime | None
    released_by_name: str | None = None
    created_at: datetime
    version: int


class TemplateOut(TemplateListItem):
    versions: list[TemplateVersionOut]
    used: int


class TemplateDraftIn(BaseModel):
    version: int
    pdf_body: str = Field(max_length=60000)
    email_subject: str = Field(max_length=300)
    email_body: str = Field(max_length=20000)


class TemplateReleaseIn(BaseModel):
    version: int
    checklist: dict[str, bool] = {}


class ActiveIn(BaseModel):
    active: bool


class TemplatePreviewIn(BaseModel):
    pdf_body: str = Field("", max_length=60000)
    email_subject: str = Field("", max_length=300)
    email_body: str = Field("", max_length=20000)
    letterhead_id: uuid.UUID | None = None


class TemplatePreviewTextOut(BaseModel):
    problems: list[str]
    subject: str
    body: str


class VariableOut(BaseModel):
    name: str
    label: str


class TemplateMetaOut(BaseModel):
    variables: list[VariableOut]
    amr51: list[VariableOut]


class LetterSettingsIO(BaseModel):
    sender_name: str = Field(min_length=2, max_length=200)
    sender_contact: str = Field("", max_length=300)
    response_contact: str = Field("", max_length=300)
    response_days: int = Field(14, ge=1, le=90)


# --- Briefpapier -------------------------------------------------------------------------------------------


class LetterheadOut(ORM):
    id: uuid.UUID
    name: str
    valid_from: date | None
    valid_until: date | None
    org_unit_id: uuid.UUID | None
    location_id: uuid.UUID | None
    sha256: str
    size: int
    page_count: int
    address_left: int
    address_top: int
    margin_left: int
    margin_right: int
    first_top: int
    first_bottom: int
    follow_top: int
    follow_bottom: int
    follow_page: str
    qr_left: int
    qr_top: int
    qr_size: int
    active: bool
    created_at: datetime
    version: int


class LetterheadUpdate(BaseModel):
    version: int
    name: str = Field(min_length=1, max_length=200)
    valid_from: date | None = None
    valid_until: date | None = None
    org_unit_id: uuid.UUID | None = None
    location_id: uuid.UUID | None = None
    address_left: int
    address_top: int
    margin_left: int
    margin_right: int
    first_top: int
    first_bottom: int
    follow_top: int
    follow_bottom: int
    follow_page: Literal["seite2", "seite1", "keine"]
    qr_left: int = 165
    qr_top: int = 50
    qr_size: int = 25
    active: bool


# --- Versandprotokoll (TA-M06) -----------------------------------------------------------------------------


class MailLogItem(BaseModel):
    id: uuid.UUID
    created_at: datetime
    status: str
    audience: str
    to_masked: str
    subject: str
    template_key: str
    attempts: int
    last_error: str | None
    sent_at: datetime | None
    related_type: str | None
    can_retry: bool


AppointmentOut.model_rebuild()
