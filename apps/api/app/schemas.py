from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models import AssignmentStatus, CaseStatus, DuplicateDecisionType, Priority


class ContactInput(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    phone: str = Field(pattern=r"^\+?[0-9][0-9 -]{6,20}$")
    preferred_language: str = Field(default="en", pattern=r"^[a-z]{2,3}(-[A-Z]{2})?$")

    @field_validator("name", "phone", mode="before")
    @classmethod
    def strip_text(cls, value: str) -> str:
        return value.strip()


class NeedInput(BaseModel):
    category: str = Field(min_length=2, max_length=60)
    description: str = Field(min_length=3, max_length=500)
    quantity: int | None = Field(default=None, ge=1, le=10000)


class ReportCreate(BaseModel):
    head_name: str = Field(min_length=2, max_length=160)
    household_size: int = Field(ge=1, le=100)
    vulnerable_count: int = Field(default=0, ge=0, le=100)
    district: str = Field(min_length=2, max_length=120)
    locality: str = Field(min_length=2, max_length=180)
    landmark: str | None = Field(default=None, max_length=255)
    summary: str = Field(min_length=10, max_length=3000)
    source: str = Field(default="PUBLIC_WEB", pattern=r"^(PUBLIC_WEB|ASSISTED_INTAKE)$")
    locale: str = Field(default="en", pattern=r"^[a-z]{2,3}(-[A-Z]{2})?$")
    contact: ContactInput
    needs: list[NeedInput] = Field(min_length=1, max_length=20)

    @field_validator("head_name", "district", "locality", "summary", mode="before")
    @classmethod
    def normalize(cls, value: str) -> str:
        return " ".join(value.strip().split())


class ReportCreated(BaseModel):
    report_id: UUID
    case_id: UUID
    tracking_code: str
    status: CaseStatus
    created_at: datetime


class PublicStatus(BaseModel):
    tracking_code: str
    status: CaseStatus
    last_updated: datetime
    message: str


class NeedView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    category: str
    description: str
    quantity: int | None


class CaseSummary(BaseModel):
    id: UUID
    tracking_code: str
    status: CaseStatus
    priority: Priority
    district: str
    locality: str
    household_size: int
    summary: str
    version: int
    created_at: datetime


class CaseDetail(CaseSummary):
    head_name: str
    vulnerable_count: int
    landmark: str | None
    contact_name: str
    contact_phone: str
    preferred_language: str
    coordinator_notes: str | None
    needs: list[NeedView]


class CaseList(BaseModel):
    items: list[CaseSummary]
    next_cursor: str | None


class CasePatch(BaseModel):
    version: int = Field(ge=1)
    head_name: str | None = Field(default=None, min_length=2, max_length=160)
    household_size: int | None = Field(default=None, ge=1, le=100)
    vulnerable_count: int | None = Field(default=None, ge=0, le=100)
    district: str | None = Field(default=None, min_length=2, max_length=120)
    locality: str | None = Field(default=None, min_length=2, max_length=180)
    landmark: str | None = Field(default=None, max_length=255)
    summary: str | None = Field(default=None, min_length=10, max_length=3000)
    coordinator_notes: str | None = Field(default=None, max_length=3000)


class VerifyRequest(BaseModel):
    version: int = Field(ge=1)
    reason: str = Field(min_length=5, max_length=500)


class TimelineEvent(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    from_status: CaseStatus | None
    to_status: CaseStatus
    reason: str
    created_at: datetime


class DuplicateEvidence(BaseModel):
    phone: float
    location: float
    name: float
    household_size: float
    time_window: float
    described_needs: float
    explanations: list[str]


class DuplicateCandidateView(BaseModel):
    id: UUID
    score: float
    evidence: DuplicateEvidence
    decision: DuplicateDecisionType | None
    candidate: CaseSummary


class DuplicateDecisionRequest(BaseModel):
    candidate_id: UUID
    decision: DuplicateDecisionType
    reason: str = Field(min_length=5, max_length=500)
    version: int = Field(ge=1)


class DuplicateDecisionResponse(BaseModel):
    candidate_id: UUID
    decision: DuplicateDecisionType
    case_status: CaseStatus
    case_version: int
    decided_at: datetime


class TriageRuleView(BaseModel):
    code: str
    explanation: str


class TriageView(BaseModel):
    assessment_id: UUID
    recommended_priority: Priority
    effective_priority: Priority
    rationale: str
    rules: list[TriageRuleView]
    override_reason: str | None = None


class PriorityOverrideRequest(BaseModel):
    version: int = Field(ge=1)
    priority: Priority
    reason: str = Field(min_length=10, max_length=500)


class MatchRecommendation(BaseModel):
    center_id: UUID
    center_name: str
    team_id: UUID
    team_name: str
    score: float
    explanations: list[str]


class AssignmentCreate(BaseModel):
    case_id: UUID
    center_id: UUID
    team_id: UUID
    case_version: int = Field(ge=1)
    inventory_versions: dict[UUID, int]


class AssignmentView(BaseModel):
    id: UUID
    case_id: UUID
    center_id: UUID
    team_id: UUID
    status: AssignmentStatus
    version: int
    created_at: datetime


class AssignmentStatusRequest(BaseModel):
    version: int = Field(ge=1)
    status: AssignmentStatus
    reason: str = Field(min_length=5, max_length=500)


class ResourceAvailability(BaseModel):
    inventory_item_id: UUID
    center_id: UUID
    center_name: str
    district: str
    category: str
    available_quantity: int
    reserved_quantity: int
    version: int


class LoginRequest(BaseModel):
    email: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
