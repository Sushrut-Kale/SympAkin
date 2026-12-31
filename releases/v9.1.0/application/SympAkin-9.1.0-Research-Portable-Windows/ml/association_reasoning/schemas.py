"""Typed V5.0-B Canonical Input Contract, Score Semantics & Response Schemas (Sections 7, 10, 28, 30, 51)."""

from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class PresenceState(str, Enum):
    PRESENT = "PRESENT"
    ABSENT = "ABSENT"
    UNCERTAIN = "UNCERTAIN"
    UNKNOWN = "UNKNOWN"
    NOT_ASKED = "NOT_ASKED"
    NOT_APPLICABLE = "NOT_APPLICABLE"


class ReasoningCapability(str, Enum):
    PATIENT_LEVEL_PROBABILISTIC_RESEARCH = "PATIENT_LEVEL_PROBABILISTIC_RESEARCH"
    QUANTITATIVE_ASSOCIATION_RESEARCH = "QUANTITATIVE_ASSOCIATION_RESEARCH"
    QUALITATIVE_ASSOCIATION_RESEARCH = "QUALITATIVE_ASSOCIATION_RESEARCH"
    KNOWLEDGE_RETRIEVAL_ONLY = "KNOWLEDGE_RETRIEVAL_ONLY"
    UNSUPPORTED = "UNSUPPORTED"


class AssociationScoreType(str, Enum):
    ASSOCIATION_RELEVANCE_SCORE = "ASSOCIATION_RELEVANCE_SCORE"
    WEIGHTED_EVIDENCE_MATCH_SCORE = "WEIGHTED_EVIDENCE_MATCH_SCORE"
    GRAPH_RETRIEVAL_SCORE = "GRAPH_RETRIEVAL_SCORE"
    EVIDENCE_COVERAGE_RATIO = "EVIDENCE_COVERAGE_RATIO"
    SOURCE_SUPPORT_SCORE = "SOURCE_SUPPORT_SCORE"


class OpenSetStatus(str, Enum):
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"
    UNSUPPORTED_EVIDENCE = "UNSUPPORTED_EVIDENCE"
    AMBIGUOUS_CANDIDATES = "AMBIGUOUS_CANDIDATES"
    ASSOCIATION_RESULTS_AVAILABLE = "ASSOCIATION_RESULTS_AVAILABLE"
    REQUIRES_CLARIFICATION = "REQUIRES_CLARIFICATION"
    RESEARCH_SCOPE_LIMITATION = "RESEARCH_SCOPE_LIMITATION"


class ConfirmedEvidenceItem(BaseModel):
    """Canonical validated observation input contract (Section 10). Never accepts raw unconfirmed NLP confidence as disease weight."""

    model_config = ConfigDict(extra="forbid")

    canonical_evidence_id: str = Field(..., min_length=2, max_length=128)
    evidence_type: str = Field(default="SUBJECTIVE_SYMPTOM")
    evidence_state: PresenceState = Field(...)
    clinical_attributes: dict[str, Any] = Field(default_factory=dict)
    temporality: str = Field(default="CURRENT")
    experiencer: str = Field(default="PATIENT")
    source: str = Field(default="STRUCTURED_RESEARCH_INPUT")
    confirmation_status: str = Field(default="CONFIRMED")
    mapping_status: str = Field(default="VERIFIED")
    license_profile: str = Field(default="unrestricted")


class EvidenceCoverageReport(BaseModel):
    total_observations: int
    confirmed_observations: int
    unconfirmed_rejected: int
    historical_or_family_excluded_from_active: int
    supported_observations: int
    unsupported_observations: int
    positive_active_observations: int
    negative_active_observations: int
    uncertain_or_unknown_observations: int
    ambiguous_observations: int
    observations_contributing_to_ranking: int
    observations_excluded_from_ranking: int
    coverage_ratio: float


class ProvenanceTrace(BaseModel):
    relationship_id: str
    source_dataset_id: str
    source_record_id: str
    relationship_type: str
    evidence_origin: str
    license_profile: str
    lineage_group: str
    frequency_info: str | None = None


class CandidateDiseaseResult(BaseModel):
    canonical_disease_id: str
    preferred_name: str
    clinical_category: str
    eligibility_tier: str
    reasoning_capabilities: list[ReasoningCapability]
    clinical_validation_status: str = "UNVALIDATED_RESEARCH_ONLY_NOT_DIAGNOSIS"
    score_type: AssociationScoreType = AssociationScoreType.ASSOCIATION_RELEVANCE_SCORE
    association_score: float
    positive_relevance_score: float
    evidence_coverage_ratio: float
    independent_lineages_supporting: int
    frequency_support_score: float
    negative_exclusion_penalty: float
    conflict_penalty: float
    matched_present_evidence: list[str]
    unmatched_present_evidence: list[str]
    contradictory_excluded_evidence: list[str]
    unknown_relationship_evidence: list[str]
    conflict_warnings: list[str]
    source_provenance_traces: list[ProvenanceTrace]
    limitations: list[str]


class QuestionSuggestion(BaseModel):
    question_id: str
    normalized_question: str
    canonical_symptom_id: str
    answerability_class: str
    score_type: str = "ASSOCIATION_DISCRIMINATION_SCORE"
    discrimination_score: float
    candidate_partition_ratio: float
    license_profile: str


class AssociationRankingResponse(BaseModel):
    engine_id: str
    engine_version: str
    cohort_id: str
    license_profile: str
    activation_status: str
    is_hypothetical_preview: bool = False
    open_set_status: OpenSetStatus
    abstained: bool
    abstention_reason: str | None = None
    safety_qualification_notice: str = "RESEARCH_ASSOCIATION_ONLY_NOT_CLINICALLY_VALIDATED_NOT_EMERGENCY_TRIAGE"
    evidence_coverage: EvidenceCoverageReport
    candidates: list[CandidateDiseaseResult]
    suggested_questions: list[QuestionSuggestion] = Field(default_factory=list)
    latency_ms: float
