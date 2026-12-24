"""Canonical Typed Schemas for SympAkin V4.0-B Rule-Based NLP Output & V3.1 Contract Compatibility."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class CandidateConcept:
    canonical_id: str
    preferred_term: str
    matched_alias: str
    entity_type: str
    source: str
    matching_method: str
    lexical_score: float
    score_type: str = "HEURISTIC_LEXICAL_SCORE_NOT_PROBABILITY"
    ambiguity_status: str = "UNAMBIGUOUS"
    license_tier: str = "unrestricted"


@dataclass
class ExtractedObservation:
    entity_type: str
    original_text: str
    normalized_text: str
    start: int
    end: int
    canonical_id: str | None
    canonical_name: str | None
    assertion: str  # PRESENT | ABSENT | UNCERTAIN | UNKNOWN
    temporality: str  # CURRENT | HISTORICAL | FUTURE | HYPOTHETICAL | UNKNOWN
    experiencer: str  # PATIENT | FAMILY_MEMBER | OTHER_PERSON | UNKNOWN
    attributes: dict[str, Any] = field(default_factory=dict)
    mapping_status: str = "UNSUPPORTED"  # SUPPORTED | AMBIGUOUS | UNSUPPORTED | CLARIFICATION_REQUIRED | NOT_APPLICABLE
    backend_evidence_id: str | None = None
    mapped_value_code: str | None = None
    extraction_method: str = "trie_and_context_rules"
    heuristic_confidence: float = 0.0
    score_type: str = "HEURISTIC_RULE_SCORE_NOT_PROBABILITY"
    candidates: list[CandidateConcept] = field(default_factory=list)
    clarification_required: bool = False
    ambiguity_reason: str | None = None
    license_tier: str = "unrestricted"
    source_dataset: str = "local_lexicon"
    context_cues: dict[str, Any] = field(default_factory=dict)

    def to_v31_contract_observation(self) -> dict[str, Any]:
        """Convert to V3.1 NLP_INTEGRATION_CONTRACT NLPSymptomObservation JSON."""
        dur = self.attributes.get("duration")
        sev = self.attributes.get("severity")
        loc = self.attributes.get("location")
        return {
            "mention_text": self.original_text,
            "normalized_evidence_id": self.backend_evidence_id,
            "ontology_codes": [self.canonical_id] if self.canonical_id else [],
            "presence_status": self.assertion,
            "negation_flag": self.assertion == "ABSENT",
            "uncertainty_flag": self.assertion == "UNCERTAIN",
            "temporality": self.temporality,
            "experiencer": self.experiencer,
            "severity": sev,
            "duration": dur.get("text") if isinstance(dur, dict) else dur,
            "anatomical_location": loc,
            "mapped_value_code": self.mapped_value_code,
            "extraction_confidence": self.heuristic_confidence,
            "ambiguity_candidates": [asdict(c) for c in self.candidates[:5]],
            "source_span": {"start_char": self.start, "end_char": self.end},
            "requires_user_clarification": self.clarification_required,
        }


@dataclass
class ClarificationRequest:
    clarification_id: str
    trigger_text: str
    reason: str
    prompt: str
    options: list[dict[str, Any]] = field(default_factory=list)


@dataclass
class AnswerParseResult:
    parsed_type: str  # BINARY | CATEGORICAL | MULTI_CHOICE | NUMERICAL | CORRECTION | SKIPPED | UNKNOWN | MULTIPLE
    presence_status: str | None
    value: Any = None
    normalized_units: dict[str, Any] | None = None
    is_correction: bool = False
    is_ambiguous: bool = False
    clarification_prompt: str | None = None
    additional_observations_present: bool = False
    notes: str | None = None


@dataclass
class NLPPipelineOutput:
    pipeline_version: str
    language: str
    normalized_text: str
    observations: list[ExtractedObservation] = field(default_factory=list)
    clarifications: list[ClarificationRequest] = field(default_factory=list)
    unsupported_observations: list[ExtractedObservation] = field(default_factory=list)
    answer_parse: AnswerParseResult | None = None
    safety_bridge: dict[str, Any] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)
    latency_ms: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
