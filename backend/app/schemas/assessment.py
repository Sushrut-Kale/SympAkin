"""Strict Pydantic v2 schemas for SympAkin V3 API endpoints & state machine."""

from __future__ import annotations

from enum import Enum
from typing import Annotated, Any, Literal, Union

from pydantic import BaseModel, ConfigDict, Field

from backend.app.reasoning.schemas import ResearchMode


class AssessmentState(str, Enum):
    CREATED = "CREATED"
    SAFETY_SCREENING = "SAFETY_SCREENING"
    COLLECTING_EVIDENCE = "COLLECTING_EVIDENCE"
    QUESTION_PENDING = "QUESTION_PENDING"
    PROCESSING_ANSWER = "PROCESSING_ANSWER"
    ASSESSMENT_COMPLETE = "ASSESSMENT_COMPLETE"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"
    UNSUPPORTED_PRESENTATION = "UNSUPPORTED_PRESENTATION"
    ESCALATION_REQUIRED = "ESCALATION_REQUIRED"
    EXPIRED = "EXPIRED"
    FAILED = "FAILED"


TERMINAL_STATES = frozenset(
    {
        AssessmentState.ASSESSMENT_COMPLETE,
        AssessmentState.INSUFFICIENT_EVIDENCE,
        AssessmentState.UNSUPPORTED_PRESENTATION,
        AssessmentState.ESCALATION_REQUIRED,
        AssessmentState.EXPIRED,
        AssessmentState.FAILED,
    }
)

ALLOWED_TRANSITIONS: dict[AssessmentState, frozenset[AssessmentState]] = {
    AssessmentState.CREATED: frozenset({AssessmentState.SAFETY_SCREENING, AssessmentState.FAILED}),
    AssessmentState.SAFETY_SCREENING: frozenset(
        {
            AssessmentState.QUESTION_PENDING,
            AssessmentState.ASSESSMENT_COMPLETE,
            AssessmentState.INSUFFICIENT_EVIDENCE,
            AssessmentState.UNSUPPORTED_PRESENTATION,
            AssessmentState.ESCALATION_REQUIRED,
            AssessmentState.FAILED,
        }
    ),
    AssessmentState.COLLECTING_EVIDENCE: frozenset(
        {AssessmentState.SAFETY_SCREENING, AssessmentState.QUESTION_PENDING, AssessmentState.EXPIRED, AssessmentState.FAILED}
    ),
    AssessmentState.QUESTION_PENDING: frozenset(
        {
            AssessmentState.PROCESSING_ANSWER,
            AssessmentState.ASSESSMENT_COMPLETE,
            AssessmentState.INSUFFICIENT_EVIDENCE,
            AssessmentState.ESCALATION_REQUIRED,
            AssessmentState.EXPIRED,
            AssessmentState.FAILED,
        }
    ),
    AssessmentState.PROCESSING_ANSWER: frozenset(
        {AssessmentState.SAFETY_SCREENING, AssessmentState.QUESTION_PENDING, AssessmentState.FAILED}
    ),
    AssessmentState.ASSESSMENT_COMPLETE: frozenset(),
    AssessmentState.INSUFFICIENT_EVIDENCE: frozenset(),
    AssessmentState.UNSUPPORTED_PRESENTATION: frozenset(),
    AssessmentState.ESCALATION_REQUIRED: frozenset(),
    AssessmentState.EXPIRED: frozenset(),
    AssessmentState.FAILED: frozenset(),
}

PresenceStatusLiteral = Literal["PRESENT", "ABSENT", "UNKNOWN", "UNCERTAIN", "NOT_ASKED", "NOT_APPLICABLE"]


class StartAssessmentRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    age: float | None = Field(default=None, ge=0.0, le=120.0)
    sex: Literal["M", "F", "OTHER", "UNKNOWN"] | None = None
    chief_complaint: str = Field(min_length=1, max_length=300)
    max_questions: int | None = Field(default=None, ge=1, le=30)
    include_kg_context: bool = True
    research_mode: ResearchMode = Field(default=ResearchMode.LEGACY_BAYESIAN)
    license_profile: Literal["unrestricted", "research_only"] = "unrestricted"
    explicit_setting: Literal["ED", "AMBULATORY", "GENERAL"] | None = None


class QuestionPayload(BaseModel):
    evidence_id: str
    question_text: str
    data_type: str
    possible_values: list[Any] = Field(default_factory=list)
    expected_information_gain_bits: float
    reason: str


class SafetySummary(BaseModel):
    status: str
    escalation_required: bool
    triggered_rules: list[dict[str, str]]
    warnings: list[str]
    ood_detected: bool
    contradictory_evidence: bool
    requires_clinician_review: bool


class DifferentialCandidate(BaseModel):
    rank: int
    disease_id: str
    canonical_name: str
    calibrated_benchmark_score: float
    score_semantics: str
    kg_profile: dict[str, Any] | None = None


class StartAssessmentResponse(BaseModel):
    confirmation_required: bool = False
    pending_proposals: list[dict[str, Any]] = Field(default_factory=list)
    session_id: str
    session_token: str
    state: AssessmentState
    revision: int
    model_version: str
    dataset_version: str
    mapped_initial_evidence: list[dict[str, Any]]
    safety_screen: SafetySummary
    next_question: QuestionPayload | None = None
    shannon_entropy_bits: float
    research_disclaimer: str


class SubmitAnswerRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    evidence_id: str = Field(min_length=1, max_length=64)
    presence_status: PresenceStatusLiteral
    value: str | float | int | None = None
    free_text_note: str | None = Field(default=None, max_length=300)
    expected_revision: int | None = Field(default=None, ge=1)
    idempotency_key: str | None = Field(default=None, min_length=1, max_length=128)
    is_correction: bool = False


class SubmitAnswerResponse(BaseModel):
    session_id: str
    state: AssessmentState
    revision: int
    questions_asked: int
    shannon_entropy_bits: float
    safety_screen: SafetySummary
    next_question: QuestionPayload | None = None
    stopping_reason: str | None = None
    idempotent_replay: bool = False


class SessionStateResponse(BaseModel):
    session_id: str
    state: AssessmentState
    revision: int
    model_version: str
    dataset_version: str
    questions_asked: int
    observed_evidence_count: int
    pending_proposals_count: int = 0
    confirmation_policy: str = "POLICY_C_CONFIRMATION_FIRST"
    shannon_entropy_bits: float
    safety_screen: SafetySummary
    created_at: str
    updated_at: str
    expires_at: str


class DifferentialResponse(BaseModel):
    session_id: str
    state: AssessmentState
    shannon_entropy_bits: float
    abstained: bool
    stopping_reason: str | None
    candidates: list[DifferentialCandidate]
    tier_b_associations: list[dict[str, Any]] = Field(default_factory=list)
    research_disclaimer: str


class FinishAssessmentResponse(BaseModel):
    session_id: str
    state: AssessmentState
    revision: int
    stopping_reason: str


class ErrorResponse(BaseModel):
    correlation_id: str
    error_code: str
    message: str


class NLPExtractRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str = Field(min_length=1, max_length=4096)
    active_question: dict[str, Any] | None = None


class StartNLAssessmentRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    age: float | None = Field(default=None, ge=0.0, le=120.0)
    sex: Literal["M", "F", "OTHER", "UNKNOWN"] | None = None
    chief_complaint_text: str = Field(min_length=1, max_length=4096)
    max_questions: int | None = Field(default=None, ge=1, le=30)
    include_kg_context: bool = True
    research_mode: ResearchMode = Field(default=ResearchMode.LEGACY_BAYESIAN)
    license_profile: Literal["unrestricted", "research_only"] = "unrestricted"
    explicit_setting: Literal["ED", "AMBULATORY", "GENERAL"] | None = None


class SubmitNLAnswerRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    user_text: str = Field(min_length=1, max_length=4096)
    preview_only: bool = False
    expected_revision: int | None = Field(default=None, ge=1)
    idempotency_key: str | None = Field(default=None, min_length=1, max_length=128)


class ClarifyObservationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    clarification_id: str = Field(min_length=1, max_length=128)
    presence_status: PresenceStatusLiteral = "PRESENT"
    evidence_id: str | None = Field(default=None, max_length=64)
    selected_concept_id: str | None = Field(default=None, max_length=128)
    value: str | float | int | None = None
    expected_revision: int | None = Field(default=None, ge=1)
    idempotency_key: str | None = Field(default=None, min_length=1, max_length=128)


class ConfirmProposalItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    proposal_id: str = Field(min_length=1, max_length=128)
    action: Literal["CONFIRM"]


class RejectProposalItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    proposal_id: str = Field(min_length=1, max_length=128)
    action: Literal["REJECT"]
    reason: str | None = Field(default=None, max_length=256)


class CorrectProposalItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    action: Literal["CORRECT"]
    proposal_id: str | None = Field(default=None, min_length=1, max_length=128)
    evidence_id: str | None = Field(default=None, min_length=1, max_length=64)
    presence_status: PresenceStatusLiteral
    value: str | float | int | None = None
    reason: str | None = Field(default=None, max_length=256)


EvidenceConfirmItem = Annotated[
    Union[ConfirmProposalItem, RejectProposalItem, CorrectProposalItem],
    Field(discriminator="action"),
]


class ConfirmEvidenceBatchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    items: list[EvidenceConfirmItem] = Field(default_factory=list, max_length=25)
    batch_action: Literal["PROCESS_ITEMS", "CONFIRM_ALL", "REJECT_ALL"] = "PROCESS_ITEMS"
    expected_revision: int | None = Field(default=None, ge=1)
    idempotency_key: str | None = Field(default=None, min_length=1, max_length=128)


class ReasoningPreviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    age: float | None = Field(default=None, ge=0.0, le=120.0)
    sex: Literal["M", "F", "OTHER", "UNKNOWN"] | None = None
    chief_complaint: str = Field(default="", max_length=2000)
    observed_answers: dict[str, dict[str, Any]] = Field(default_factory=dict)
    research_mode: ResearchMode = Field(default=ResearchMode.LEGACY_BAYESIAN)
    license_profile: Literal["unrestricted", "research_only"] = "unrestricted"
    association_cohort: int = Field(default=4, ge=0, le=4)
    explicit_setting: Literal["ED", "AMBULATORY", "GENERAL"] | None = None
    top_k: int = Field(default=10, ge=1, le=50)
