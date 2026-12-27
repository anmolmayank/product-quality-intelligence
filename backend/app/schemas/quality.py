"""Risk, root-cause, and CAPA API schemas."""

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

RiskCategory = Literal["low", "medium", "high", "critical"]
ActionStatus = Literal[
    "planned",
    "open",
    "in_progress",
    "implemented",
    "verified",
    "ineffective",
    "cancelled",
]
ActionType = Literal["corrective", "preventive"]
Priority = Literal["low", "medium", "high", "critical"]
ConclusionType = Literal["fact", "inference", "hypothesis"]
RecordSeverity = Literal[
    "unknown",
    "low",
    "medium",
    "high",
    "critical",
    "safety_critical",
]
RootCauseStatus = Literal[
    "running",
    "insufficient_evidence",
    "pending_review",
    "approved",
    "rejected",
    "failed",
]


class GeneratedWhyStep(BaseModel):
    why_number: int = Field(ge=1, le=5)
    answer: str = Field(min_length=1)
    conclusion_type: ConclusionType
    evidence_record_ids: list[int] = Field(min_length=1)


class GeneratedCausalPath(BaseModel):
    path_number: int = Field(ge=1)
    steps: list[GeneratedWhyStep] = Field(min_length=1, max_length=5)

    @model_validator(mode="after")
    def require_consecutive_why_levels(self) -> "GeneratedCausalPath":
        why_numbers = [step.why_number for step in self.steps]
        if why_numbers != list(range(1, len(why_numbers) + 1)):
            raise ValueError("Each causal path must contain consecutive Why levels")
        return self


class GeneratedRootCause(BaseModel):
    evidence_sufficient: bool
    root_cause_assessment: str = Field(min_length=1)
    missing_evidence: list[str] = Field(default_factory=list)
    paths: list[GeneratedCausalPath] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_evidence_claims(self) -> "GeneratedRootCause":
        if self.evidence_sufficient and not self.paths:
            raise ValueError("Sufficient evidence requires at least one causal path")
        if not self.evidence_sufficient and self.paths:
            raise ValueError("Insufficient evidence must not assert causal paths")
        return self


class RiskAssessmentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    cluster_id: int | None
    source_record_id: int | None
    risk_score: float
    risk_category: RiskCategory
    frequency: int
    severity_score: int
    customer_impact_score: int
    business_impact_score: int
    safety_escalation: bool
    rule_version: str
    explanation: str
    created_at: datetime


class RiskAssessmentList(BaseModel):
    total: int
    items: list[RiskAssessmentResponse]


class RootCauseRequest(BaseModel):
    problem_statement: str = Field(min_length=1, max_length=4000)
    cluster_id: int | None = Field(default=None, ge=1)
    source_record_id: int | None = Field(default=None, ge=1)

    @model_validator(mode="after")
    def require_one_analysis_target(self) -> "RootCauseRequest":
        if (self.cluster_id is None) == (self.source_record_id is None):
            raise ValueError("Provide exactly one of cluster_id or source_record_id")
        return self


class FiveWhyStepResponse(BaseModel):
    path_number: int = Field(ge=1)
    why_number: int = Field(ge=1, le=5)
    question: str
    answer: str
    conclusion_type: ConclusionType
    evidence_record_ids: list[int] = Field(min_length=1)


class RootCauseAnalysisResponse(BaseModel):
    id: int
    cluster_id: int | None
    source_record_id: int | None
    problem_statement: str
    status: RootCauseStatus
    review_status: Literal["pending", "approved", "rejected"]
    evidence_record_ids: list[int]
    analysis_data: dict[str, object]
    model_name: str
    prompt_version: str
    generated_at: datetime
    approved_at: datetime | None
    steps: list[FiveWhyStepResponse]


class RootCauseAnalysisPage(BaseModel):
    total: int
    offset: int
    limit: int
    items: list[RootCauseAnalysisResponse]


class RootCauseReviewRequest(BaseModel):
    decision: Literal["approved", "rejected"]
    reviewer: str = Field(min_length=1, max_length=255)
    note: str | None = None


class CapaActionCreate(BaseModel):
    action_type: ActionType
    title: str = Field(min_length=1, max_length=255)
    description: str = Field(min_length=1)
    owner: str = Field(min_length=1, max_length=255)
    priority: Priority
    due_date: date
    success_criteria: str = Field(min_length=1)


class CapaActionUpdate(BaseModel):
    status: ActionStatus
    changed_by: str = Field(min_length=1, max_length=255)
    note: str | None = None
    verification_evidence: str | None = None


class CapaActionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    analysis_id: int
    action_type: ActionType
    title: str
    description: str
    owner: str
    priority: Priority
    due_date: date
    success_criteria: str
    status: ActionStatus
    verification_evidence: str | None
    created_at: datetime
    updated_at: datetime


class CapaActionPage(BaseModel):
    total: int
    offset: int
    limit: int
    items: list[CapaActionResponse]


class CapaActionHistoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    previous_status: str | None
    new_status: str
    changed_by: str
    note: str | None
    verification_evidence: str | None
    created_at: datetime


class CapaActionDetailResponse(CapaActionResponse):
    history: list[CapaActionHistoryResponse]


class AnalyticsSummaryResponse(BaseModel):
    total_records: int
    independent_records: int
    duplicate_submissions: int
    records_by_source_type: dict[str, int]
    active_clusters: int
    latest_risk_counts: dict[str, int]
    capa_status_counts: dict[str, int]


class TrendPoint(BaseModel):
    date: date
    count: int


class TrendResponse(BaseModel):
    source_type: str
    points: list[TrendPoint]


class ParetoItem(BaseModel):
    fingerprint: str
    description: str
    frequency: int
    cumulative_percent: float
    source_record_ids: list[int]
    cluster_ids: list[int]


class ParetoResponse(BaseModel):
    total_independent_records: int
    items: list[ParetoItem]


class SeverityDistributionResponse(BaseModel):
    total_independent_records: int
    counts: dict[RecordSeverity, int]


class CapaAnalyticsResponse(BaseModel):
    total_actions: int
    status_counts: dict[str, int]
    action_type_counts: dict[str, int]
    overdue_actions: int


class SourceRecordResponse(BaseModel):
    id: int
    source_file_id: int
    original_filename: str
    external_record_id: str | None
    source_data: dict[str, str]
    row_number: int
    record_type: str
    original_description: str
    normalized_description: str | None
    severity: str
    customer_impact: int
    business_impact: int
    content_fingerprint: str
    duplicate_of_id: int | None
    is_duplicate: bool
    created_at: datetime


class SourceRecordPage(BaseModel):
    total: int
    offset: int
    limit: int
    items: list[SourceRecordResponse]
