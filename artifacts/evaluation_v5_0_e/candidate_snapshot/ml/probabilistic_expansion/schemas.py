"""Strict Pydantic Data & Integration Schemas for V5.0-C (Sections 7, 15, 20, 44, 48)."""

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


class BridgeClassification(str, Enum):
    VERIFIED_EXACT = "VERIFIED_EXACT"
    VERIFIED_EQUIVALENT = "VERIFIED_EQUIVALENT"
    VERIFIED_COMPOSITE = "VERIFIED_COMPOSITE"
    PARTIAL_MAPPING = "PARTIAL_MAPPING"
    AMBIGUOUS = "AMBIGUOUS"
    UNSUPPORTED = "UNSUPPORTED"


class StatisticalEligibilityClass(str, Enum):
    MULTICLASS_MODEL_ELIGIBLE = "MULTICLASS_MODEL_ELIGIBLE"
    MULTILABEL_MODEL_ELIGIBLE = "MULTILABEL_MODEL_ELIGIBLE"
    SOURCE_SPECIFIC_BINARY_ELIGIBLE = "SOURCE_SPECIFIC_BINARY_ELIGIBLE"
    CONDITIONAL_FEATURE_ESTIMATION_ONLY = "CONDITIONAL_FEATURE_ESTIMATION_ONLY"
    POSITIVE_CASE_PROFILE_ONLY = "POSITIVE_CASE_PROFILE_ONLY"
    INSUFFICIENT_DATA = "INSUFFICIENT_DATA"
    MAPPING_UNRESOLVED = "MAPPING_UNRESOLVED"
    LICENSE_RESTRICTED = "LICENSE_RESTRICTED"


class PriorSemanticsType(str, Enum):
    SYNTHETIC_SIMULATOR_PRIOR = "SYNTHETIC_SIMULATOR_PRIOR"
    CLINICAL_ENCOUNTER_FREQUENCY = "CLINICAL_ENCOUNTER_FREQUENCY"
    CASE_SERIES_ASCERTAINMENT_NOT_PRIOR = "CASE_SERIES_ASCERTAINMENT_NOT_PRIOR"
    RESEARCH_UNIFORM_ASSUMPTION = "RESEARCH_UNIFORM_ASSUMPTION"


class DDXPlusEvidenceCrosswalkRow(BaseModel):
    model_config = ConfigDict(extra="forbid")

    original_source_key: str
    ddxplus_evidence_id: str
    french_label: str
    english_label: str
    evidence_type: str
    data_type: str
    is_antecedent: bool
    code_question: str
    parent_evidence: str | None = None
    possible_values: list[str] = Field(default_factory=list)
    value_token_mappings: dict[str, dict[str, Any]] = Field(default_factory=dict)
    canonical_symptom_ids: list[str] = Field(default_factory=list)
    canonical_concept_ids: list[str] = Field(default_factory=list)
    mapping_relationship: str
    bridge_classification: BridgeClassification
    mapping_method: str
    source_record: str
    mapping_reliability: float
    review_status: str
    license: str
    provenance: str
    train_fit_support_jaccard: float


class PredictionTaskSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")

    task_id: str
    target_variable: str
    eligible_population: str
    input_observations: list[str]
    prediction_time: str
    outcome_definition: str
    comparator_population: str
    class_count: int
    class_ids: list[str]
    exclusion_criteria: list[str]
    missingness_policy: str
    score_interpretation: str
    prior_semantics: PriorSemanticsType
    license_profile: str
    intended_research_use: str
    status: str


class ProbabilisticEvidenceItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    evidence_id: str
    evidence_state: PresenceState
    confirmation_status: str
    value_token: str | None = None
    temporality: str = "CURRENT"
    experiencer: str = "PATIENT"
    license_profile: str = "unrestricted"


class ProbabilisticCandidateResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    class_id: str
    class_name: str
    probability: float
    uncalibrated_probability: float
    score_semantics: str
    prior_semantics: PriorSemanticsType
    matched_evidence_count: int
    explicit_absent_count: int
    limitations: list[str] = Field(default_factory=list)


class ProbabilisticInferenceResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    model_id: str
    model_version: str
    task_id: str
    license_profile: str
    activation_status: str
    abstained: bool
    abstention_reason: str | None = None
    open_set_status: str
    entropy: float
    max_probability: float
    margin_top1_top2: float
    prior_semantics: PriorSemanticsType
    observed_present_count: int
    observed_absent_count: int
    rejected_unconfirmed_count: int
    safety_notice: str
    candidates: list[ProbabilisticCandidateResult]
    latency_ms: float


class ConditionalPhenotypeProfile(BaseModel):
    model_config = ConfigDict(extra="forbid")

    model_id: str
    omim_id: str
    disease_name: str
    case_count: int
    is_classifier: bool = False
    score_semantics: str = "CONDITIONAL_PHENOTYPE_FREQUENCY_NOT_DISEASE_PROBABILITY"
    features: list[dict[str, Any]]
    limitations: list[str]
