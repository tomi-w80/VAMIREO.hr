import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field


class RetentionRuleOut(BaseModel):
    category: str
    label: str
    start: str
    months: int
    min_months: int
    basis: str
    status: str
    released_at: datetime | None
    released_by_name: str | None
    updated_at: datetime
    updated_by_name: str | None
    version: int


class RetentionInfo(BaseModel):
    label: str
    value: str
    where: str


class RetentionOut(BaseModel):
    rules: list[RetentionRuleOut]
    info: list[RetentionInfo]
    can_manage: bool
    can_release: bool


class RetentionRuleIn(BaseModel):
    months: int = Field(ge=0, le=600)
    basis: str = Field(default="", max_length=500)
    version: int


class VersionIn(BaseModel):
    version: int


class CheckOut(BaseModel):
    key: str
    label: str
    ok: bool
    detail: str


class HoldOut(BaseModel):
    id: uuid.UUID
    reason: str
    review_on: date
    created_at: datetime
    created_by_name: str | None


class HoldIn(BaseModel):
    reason: str = Field(max_length=300)
    review_on: date


class ReasonIn(BaseModel):
    reason: str = Field(max_length=300)


class ExtractOut(BaseModel):
    id: uuid.UUID
    kind: str
    authority: str | None
    reference: str | None
    note: str | None
    sha256: str | None
    created_at: datetime
    created_by_name: str | None


class ExtractIn(BaseModel):
    kind: Literal["auszug", "behoerde", "verzicht"]
    authority: str | None = Field(default=None, max_length=200)
    reference: str | None = Field(default=None, max_length=100)
    note: str | None = Field(default=None, max_length=300)


class DeletionCandidate(BaseModel):
    employee_id: uuid.UUID
    name: str
    personnel_number: str
    org_unit_name: str | None
    employment_end: date | None
    due_on: date | None
    ready: bool
    open_checks: list[str]


class ReviewOut(BaseModel):
    employee_id: uuid.UUID
    name: str
    personnel_number: str
    org_unit_name: str | None
    employment_end: date | None
    due_on: date | None
    ready: bool
    checks: list[CheckOut]
    holds: list[HoldOut]
    extracts: list[ExtractOut]
    can_manage_holds: bool


class ExecuteIn(BaseModel):
    confirm: str = Field(max_length=100)


class DeletionLogOut(BaseModel):
    id: uuid.UUID
    employee_id: uuid.UUID | None
    deleted_at: datetime
    kind: str
    rule: str
    executed_by_name: str | None
    items: dict


class InspectionIn(BaseModel):
    personnel_number: str = Field(min_length=1, max_length=50)
    reason: str = Field(max_length=300)
    reference: str | None = Field(default=None, max_length=100)


class InspectionOut(BaseModel):
    id: uuid.UUID
    created_at: datetime
    user_name: str | None
    employee_id: uuid.UUID | None
    reason: str
    reference: str | None


class TableOut(BaseModel):
    title: str
    columns: list[str]
    rows: list[list[str | int | None]]
    empty_text: str


class DocumentOut(BaseModel):
    title: str
    lines: list[str]
    tables: list[TableOut]


class InspectionResult(BaseModel):
    inspection: InspectionOut
    record: DocumentOut


class ReportInfo(BaseModel):
    key: str
    title: str
    description: str
    personal: bool
    filters: list[str]
