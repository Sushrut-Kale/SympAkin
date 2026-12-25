"""Versioned Pydantic v2 & Typed Schemas for SympAkin V4.1 Conversational Intelligence."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Annotated, Any, Literal, Union

from pydantic import BaseModel, ConfigDict, Field

from backend.app.reasoning.schemas import ResearchMode


class DialogueState(str, Enum):
    SESSION_INITIALIZED = "SESSION_INITIALIZED"
    AWAITING_INITIAL_COMPLAINT = "AWAITING_INITIAL_COMPLAINT"
    EXTRACTING_OBSERVATIONS = "EXTRACTING_OBSERVATIONS"
    AWAITING_EVIDENCE_CONFIRMATION = "AWAITING_EVIDENCE_CONFIRMATION"
    AWAITING_CLARIFICATION = "AWAITING_CLARIFICATION"
    AWAITING_MEDICAL_ANSWER = "AWAITING_MEDICAL_ANSWER"
    PROCESSING_CORRECTION = "PROCESSING_CORRECTION"
    RESOLVING_CONTRADICTION = "RESOLVING_CONTRADICTION"
    UPDATING_CONFIRMED_EVIDENCE = "UPDATING_CONFIRMED_EVIDENCE"
    SELECTING_NEXT_QUESTION = "SELECTING_NEXT_QUESTION"
    ASSESSMENT_PAUSED = "ASSESSMENT_PAUSED"
    ASSESSMENT_COMPLETE = "ASSESSMENT_COMPLETE"
    INSUFFICIENT_INFORMATION = "INSUFFICIENT_INFORMATION"
    ESCALATION_REQUIRED = "ESCALATION_REQUIRED"
    SESSION_EXPIRED = "SESSION_EXPIRED"
    SESSION_TERMINATED = "SESSION_TERMINATED"


TERMINAL_DIALOGUE_STATES = frozenset({
    DialogueState.ASSESSMENT_COMPLETE,
    DialogueState.INSUFFICIENT_INFORMATION,
    DialogueState.ESCALATION_REQUIRED,
    DialogueState.SESSION_EXPIRED,
    DialogueState.SESSION_TERMINATED,
})


class PatientIntent(str, Enum):
    INITIAL_COMPLAINT = "INITIAL_COMPLAINT"
    ADD_SYMPTOM = "ADD_SYMPTOM"
    ANSWER_YES = "ANSWER_YES"
    ANSWER_NO = "ANSWER_NO"
    ANSWER_UNCERTAIN = "ANSWER_UNCERTAIN"
    ANSWER_CATEGORICAL = "ANSWER_CATEGORICAL"
    ANSWER_MULTI_SELECT = "ANSWER_MULTI_SELECT"
    ANSWER_NUMERIC = "ANSWER_NUMERIC"
    ANSWER_DURATION = "ANSWER_DURATION"
    ANSWER_SEVERITY = "ANSWER_SEVERITY"
    ANSWER_FREQUENCY = "ANSWER_FREQUENCY"
    ANSWER_LOCATION = "ANSWER_LOCATION"
    CONFIRM_PROPOSAL = "CONFIRM_PROPOSAL"
    REJECT_PROPOSAL = "REJECT_PROPOSAL"
    CONFIRM_ALL = "CONFIRM_ALL"
    CORRECT_OBSERVATION = "CORRECT_OBSERVATION"
    CLARIFY_OBSERVATION = "CLARIFY_OBSERVATION"
    EXPRESS_UNCERTAINTY = "EXPRESS_UNCERTAINTY"
    SKIP_QUESTION = "SKIP_QUESTION"
    ASK_QUESTION_MEANING = "ASK_QUESTION_MEANING"
    REQUEST_REPEAT = "REQUEST_REPEAT"
    REQUEST_SUMMARY = "REQUEST_SUMMARY"
    REQUEST_EXPLANATION = "REQUEST_EXPLANATION"
    REQUEST_STOP = "REQUEST_STOP"
    REQUEST_PAUSE = "REQUEST_PAUSE"
    REQUEST_RESUME = "REQUEST_RESUME"
    REPORT_NEW_URGENT_SYMPTOM = "REPORT_NEW_URGENT_SYMPTOM"
    GREETING = "GREETING"
    OUT_OF_SCOPE = "OUT_OF_SCOPE"
    UNRECOGNIZED = "UNRECOGNIZED"


class ResponseType(str, Enum):
    GREETING = "GREETING"
    INITIAL_COMPLAINT_REQUEST = "INITIAL_COMPLAINT_REQUEST"
    ACKNOWLEDGMENT = "ACKNOWLEDGMENT"
    EVIDENCE_CONFIRMATION = "EVIDENCE_CONFIRMATION"
    CLARIFICATION = "CLARIFICATION"
    CORRECTION_CONFIRMATION = "CORRECTION_CONFIRMATION"
    CONTRADICTION_RESOLUTION = "CONTRADICTION_RESOLUTION"
    MEDICAL_QUESTION = "MEDICAL_QUESTION"
    QUESTION_EXPLANATION = "QUESTION_EXPLANATION"
    ASSESSMENT_SUMMARY = "ASSESSMENT_SUMMARY"
    INSUFFICIENT_INFORMATION = "INSUFFICIENT_INFORMATION"
    UNSUPPORTED_CONCEPT_EXPLANATION = "UNSUPPORTED_CONCEPT_EXPLANATION"
    SAFETY_ESCALATION = "SAFETY_ESCALATION"
    PAUSE = "PAUSE"
    RESUME = "RESUME"
    SESSION_COMPLETION = "SESSION_COMPLETION"


@dataclass
class IntentRecognitionResult:
    intents: list[PatientIntent]
    primary_intent: PatientIntent
    confidences: dict[str, float]
    priority_ordered_intents: list[PatientIntent]
    detector_sources: dict[str, str] = field(default_factory=dict)
    ambiguous_conflict: bool = False
    conflict_prompt: str | None = None


@dataclass
class ReferenceResolution:
    reference_phrase: str
    resolved_entity: str | None
    resolved_evidence_id: str | None
    resolved_concept_id: str | None
    ambiguous: bool
    candidates: list[str] = field(default_factory=list)
    confidence: float = 0.0
    provenance: str = "short_term_anchor_resolver"


class ConversationStartRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    age: float | None = Field(default=None, ge=0.0, le=120.0)
    sex: Literal["M", "F", "OTHER", "UNKNOWN"] | None = None
    initial_message: str | None = Field(default=None, min_length=1, max_length=4096)
    max_questions: int | None = Field(default=None, ge=1, le=30)
    include_kg_context: bool = True
    research_mode: ResearchMode = Field(default=ResearchMode.LEGACY_BAYESIAN)
    license_profile: Literal["unrestricted", "research_only"] = "unrestricted"
    explicit_setting: Literal["ED", "AMBULATORY", "GENERAL"] | None = None


class ConfirmProposalAction(BaseModel):
    model_config = ConfigDict(extra="forbid")

    proposal_id: str = Field(min_length=1, max_length=128)
    action: Literal["CONFIRM"]


class RejectProposalAction(BaseModel):
    model_config = ConfigDict(extra="forbid")

    proposal_id: str = Field(min_length=1, max_length=128)
    action: Literal["REJECT"]
    reason: str | None = Field(default=None, max_length=256)


class CorrectProposalAction(BaseModel):
    model_config = ConfigDict(extra="forbid")

    action: Literal["CORRECT"]
    proposal_id: str | None = Field(default=None, min_length=1, max_length=128)
    evidence_id: str | None = Field(default=None, min_length=1, max_length=64)
    presence_status: Literal["PRESENT", "ABSENT", "UNKNOWN", "UNCERTAIN"]
    value: str | float | int | None = None
    reason: str | None = Field(default=None, max_length=256)


ProposalSelectionAction = Annotated[
    Union[ConfirmProposalAction, RejectProposalAction, CorrectProposalAction],
    Field(discriminator="action"),
]


class ConversationMessageRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    message: str = Field(min_length=1, max_length=4096)
    expected_revision: int | None = Field(default=None, ge=1)
    idempotency_key: str | None = Field(default=None, min_length=1, max_length=128)
    proposal_actions: list[ProposalSelectionAction] | None = Field(default=None, max_length=25)


class ConversationActionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    expected_revision: int | None = Field(default=None, ge=1)
    idempotency_key: str | None = Field(default=None, min_length=1, max_length=128)


class ConversationResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    contract_version: str = "4.1.0"
    session_id: str
    session_token: str | None = None
    revision: int
    turn_id: int
    dialogue_state: DialogueState
    recognized_intents: list[PatientIntent]
    assistant_message: str
    speech_friendly_text: str
    response_type: ResponseType
    pending_question: dict[str, Any] | None = None
    pending_proposals: list[dict[str, Any]] = Field(default_factory=list)
    clarification_request: dict[str, Any] | None = None
    confirmed_evidence_count: int
    unsupported_observations: list[dict[str, Any]] = Field(default_factory=list)
    safety_status: dict[str, Any]
    assessment_status: str
    allowed_actions: list[str]
    requires_confirmation: bool
    degraded_mode: bool = False
    model_versions: dict[str, Any] = Field(default_factory=dict)
    differential_summary: list[dict[str, Any]] = Field(default_factory=list)
    research_disclaimer: str
    presentation_metadata: dict[str, Any] = Field(default_factory=dict)
    idempotent_replay: bool = False
