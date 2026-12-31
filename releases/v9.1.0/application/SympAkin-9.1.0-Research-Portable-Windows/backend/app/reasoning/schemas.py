"""Strict Pydantic v2 Contracts for V5.0-D Canonical Evidence Ledger, Engines, Questions & Summaries."""

from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class ResearchMode(str, Enum):
    LEGACY_BAYESIAN = "LEGACY_BAYESIAN"
    BAYESIAN_WITH_ASSOCIATION_SHADOW = "BAYESIAN_WITH_ASSOCIATION_SHADOW"
    EXPANDED_ASSOCIATION_RESEARCH = "EXPANDED_ASSOCIATION_RESEARCH"
    DDXPLUS_MODEL_COMPARISON = "DDXPLUS_MODEL_COMPARISON"
    NHAMCS_ED_RESEARCH = "NHAMCS_ED_RESEARCH"
    NAMCS_AMBULATORY_RESEARCH = "NAMCS_AMBULATORY_RESEARCH"
    PHENOTYPE_EXPLORATION_RESEARCH = "PHENOTYPE_EXPLORATION_RESEARCH"
    MULTI_ENGINE_RESEARCH = "MULTI_ENGINE_RESEARCH"


class ScoreType(str, Enum):
    CLOSED_SET_MODEL_PROBABILITY = "CLOSED_SET_MODEL_PROBABILITY"
    SOURCE_SPECIFIC_CLASS_PROBABILITY = "SOURCE_SPECIFIC_CLASS_PROBABILITY"
    CONDITIONAL_PHENOTYPE_FREQUENCY = "CONDITIONAL_PHENOTYPE_FREQUENCY"
    ASSOCIATION_RELEVANCE_SCORE = "ASSOCIATION_RELEVANCE_SCORE"
    GRAPH_RELATIONSHIP_SUPPORT = "GRAPH_RELATIONSHIP_SUPPORT"
    QUESTION_INFORMATION_GAIN_BITS = "QUESTION_INFORMATION_GAIN_BITS"
    HEURISTIC_QUESTION_UTILITY = "HEURISTIC_QUESTION_UTILITY"
    UNSUPPORTED = "UNSUPPORTED"
    ABSTAINED = "ABSTAINED"


class RoutingStatus(str, Enum):
    ELIGIBLE = "ELIGIBLE"
    INELIGIBLE_SCOPE = "INELIGIBLE_SCOPE"
    INELIGIBLE_FEATURES = "INELIGIBLE_FEATURES"
    INELIGIBLE_LICENSE = "INELIGIBLE_LICENSE"
    INELIGIBLE_MAPPING = "INELIGIBLE_MAPPING"
    MODEL_UNAVAILABLE = "MODEL_UNAVAILABLE"
    ARTIFACT_INVALID = "ARTIFACT_INVALID"
    RESEARCH_MODE_REQUIRED = "RESEARCH_MODE_REQUIRED"
    ABSTAINED = "ABSTAINED"


class EvidenceState(str, Enum):
    PRESENT = "PRESENT"
    ABSENT = "ABSENT"
    UNCERTAIN = "UNCERTAIN"
    UNKNOWN = "UNKNOWN"
    NOT_ASKED = "NOT_ASKED"
    NOT_APPLICABLE = "NOT_APPLICABLE"


class QuestionPriorityTier(int, Enum):
    URGENT_SAFETY = 1
    CONTRADICTION_OR_AMBIGUITY_CLARIFICATION = 2
    PENDING_PROPOSAL_CONFIRMATION = 3
    REQUIRED_PREREQUISITE = 4
    BAYESIAN_EIG = 5
    ASSOCIATION_EXPLORATION = 6
    OPTIONAL_CONTEXT = 7


class CanonicalEvidenceObservation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    observation_id: str
    session_id: str
    canonical_concept_id: str
    original_source_concept: str
    evidence_state: EvidenceState
    original_text_span: str | None = None
    confirmation_status: str  # CONFIRMED, PENDING, REJECTED, CLARIFICATION_REQUIRED
    experiencer: str = "PATIENT"
    temporality: str = "CURRENT"
    anatomical_location: str | None = None
    laterality: str | None = None
    severity: str | None = None
    duration: str | None = None
    frequency: str | None = None
    onset: str | None = None
    trigger: str | None = None
    measurement_value: Any | None = None
    measurement_unit: str | None = None
    provenance: str
    mapping_reliability: float = 1.0
    source_license: str = "unrestricted"
    model_compatibility: list[str] = Field(default_factory=list)
    creation_revision: int = 0
    correction_revision: int | None = None
    timestamp: str
    supersession_status: str = "ACTIVE"  # ACTIVE | SUPERSEDED


class ProjectedFeatureRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    observation_id: str
    target_engine: str
    target_feature: str | None = None
    mapping_method: str
    mapping_reliability: float
    value_conversion: Any | None = None
    eligible: bool
    license_profile: str
    dependency_group: str | None = None
    rejection_reason: str | None = None


class EngineCoverageReport(BaseModel):
    model_config = ConfigDict(extra="forbid")

    engine_id: str
    confirmed_observation_count: int
    supported_observation_count: int
    unsupported_observation_count: int
    ambiguous_observation_count: int
    partial_mapping_count: int
    required_feature_available: bool
    explicit_negative_count: int
    context_compatible_count: int
    projection_coverage: float


class EngineCapabilitySpec(BaseModel):
    model_config = ConfigDict(extra="forbid")

    engine_id: str
    version: str
    model_id: str
    supported_disease_count: int
    supported_evidence_count: int
    supported_feature_types: list[str]
    supported_evidence_states: list[str]
    required_observations: list[str]
    optional_observations: list[str]
    population_scope: str
    clinical_setting: str
    prediction_task: str
    score_type: ScoreType
    prior_semantics: str
    calibration_status: str
    license: str
    evaluation_status: str
    artifact_checksums: dict[str, Any]
    runtime_dependencies: list[str]
    activation_status: str
    known_limitations: list[str]


class EngineRoutingDecision(BaseModel):
    model_config = ConfigDict(extra="forbid")

    engine_id: str
    status: RoutingStatus
    eligible: bool
    reason: str
    license_profile: str
    projection_coverage: float = 0.0


class EngineCandidateScore(BaseModel):
    model_config = ConfigDict(extra="forbid")

    raw_class_id: str
    canonical_disease_id: str | None = None
    display_name: str
    disease_type: str
    score_value: float | None
    score_type: ScoreType
    prior_semantics: str | None = None
    supporting_observations: list[str] = Field(default_factory=list)
    contradicting_observations: list[str] = Field(default_factory=list)
    missing_information: list[str] = Field(default_factory=list)
    provenance: list[dict[str, Any]] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)


class EngineExecutionOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    engine_id: str
    engine_version: str
    eligibility_status: RoutingStatus
    execution_status: str  # EXECUTED | SKIPPED | TIMED_OUT | FAILED | ABSTAINED
    score_type: ScoreType
    population_scope: str
    class_set_size: int
    license_profile: str
    coverage: EngineCoverageReport
    abstained: bool = False
    abstention_reason: str | None = None
    uncertainty: dict[str, Any] = Field(default_factory=dict)
    candidates: list[EngineCandidateScore] = Field(default_factory=list)
    explanations: list[dict[str, Any]] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    model_evaluation_status: str
    latency_ms: float = 0.0
    error_detail: str | None = None


class UnifiedCandidateEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    canonical_disease_id: str
    display_name: str
    synonyms: list[str] = Field(default_factory=list)
    disease_type: str
    supporting_engines: list[str]
    per_engine_outputs: dict[str, dict[str, Any]]
    score_types: dict[str, ScoreType]
    supporting_observations: list[str] = Field(default_factory=list)
    contradicting_observations: list[str] = Field(default_factory=list)
    missing_information: list[str] = Field(default_factory=list)
    evidence_provenance: list[dict[str, Any]] = Field(default_factory=list)
    mapping_reliability: float = 1.0
    license: str = "unrestricted"
    evaluation_status: str = "UNVALIDATED_RESEARCH_PROTOTYPE"


class CoordinatedQuestionProposal(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question_id: str
    canonical_evidence_target: str
    question_text: str
    answer_schema: dict[str, Any]
    source_engine: str
    priority_tier: QuestionPriorityTier
    question_utility_type: ScoreType
    utility_value: float
    prerequisites: list[str] = Field(default_factory=list)
    expected_answerability: str = "PATIENT_ANSWERABLE"
    duplicate_status: str = "UNIQUE"
    safety_relevance: bool = False
    license: str = "unrestricted"
    provenance: str


class ResearchAssessmentSummary(BaseModel):
    model_config = ConfigDict(extra="forbid")

    session_id: str
    research_mode: ResearchMode
    license_profile: str
    safety_status: dict[str, Any]
    confirmed_observations: list[dict[str, Any]]
    unresolved_observations: list[dict[str, Any]]
    engine_routing_decisions: list[EngineRoutingDecision]
    engine_specific_results: dict[str, EngineExecutionOutput]
    candidate_identities: list[UnifiedCandidateEntry]
    evidence_coverage: dict[str, EngineCoverageReport]
    uncertainty: dict[str, Any]
    cross_engine_agreement: dict[str, Any]
    supporting_relationships: list[dict[str, Any]]
    contradicting_relationships: list[dict[str, Any]]
    questions_asked: list[dict[str, Any]]
    questions_remaining: list[CoordinatedQuestionProposal]
    stopping_reason: str | None
    known_limitations: list[str]
    model_versions: dict[str, str]
    research_use_disclaimer: str


class ReasoningOrchestrationResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    session_id: str
    revision: int
    research_mode: ResearchMode
    license_profile: str
    activation_policy: str
    safety_screen: dict[str, Any]
    routing_decisions: list[EngineRoutingDecision]
    engine_outputs: dict[str, EngineExecutionOutput]
    organized_candidates: list[UnifiedCandidateEntry]
    cross_engine_analysis: dict[str, Any]
    next_question: CoordinatedQuestionProposal | None = None
    stopping_reason: str | None = None
    explanations: list[dict[str, Any]] = Field(default_factory=list)
    latency_ms: float
    disclaimer: str
