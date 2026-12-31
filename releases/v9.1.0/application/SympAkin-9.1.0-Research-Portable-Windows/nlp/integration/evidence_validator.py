"""Stage 25: Strict Pre-Inference Evidence Validator."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from nlp.core.schemas import ExtractedObservation
from nlp.entity_recognition.trie_matcher import LocalTerminologyIndex


@dataclass
class ValidationReport:
    committable_updates: list[dict[str, Any]] = field(default_factory=list)
    skipped_unsupported: list[ExtractedObservation] = field(default_factory=list)
    blocked_clarifications: list[ExtractedObservation] = field(default_factory=list)
    rejected_invalid: list[str] = field(default_factory=list)


def validate_for_inference(
    observations: list[ExtractedObservation],
    index: LocalTerminologyIndex,
    confidence_threshold: float = 0.70,
) -> ValidationReport:
    """Validate mapped observations before allowing submission to AssessmentService."""
    rep = ValidationReport()
    seen_eids: dict[str, str] = {}

    for obs in observations:
        if obs.mapping_status == "CLARIFICATION_REQUIRED" or obs.clarification_required:
            rep.blocked_clarifications.append(obs)
            continue
        if obs.heuristic_confidence < confidence_threshold:
            rep.blocked_clarifications.append(obs)
            continue
        if obs.mapping_status in ("UNSUPPORTED", "NOT_APPLICABLE"):
            rep.skipped_unsupported.append(obs)
            continue
        if not obs.backend_evidence_id or obs.backend_evidence_id not in index.ddxplus_evidence_questions:
            rep.rejected_invalid.append(f"UNKNOWN_EVIDENCE:{obs.original_text}")
            continue
        if obs.assertion not in ("PRESENT", "ABSENT", "UNCERTAIN", "UNKNOWN"):
            rep.rejected_invalid.append(f"INVALID_ASSERTION:{obs.assertion}")
            continue

        # Validate categorical/multi-choice value against DDXPlus schema
        em = index.ddxplus_evidence_questions[obs.backend_evidence_id]
        if obs.assertion == "PRESENT" and obs.mapped_value_code is not None and em.get("data_type") in ("C", "M"):
            poss = [str(x) for x in (em.get("possible_values") or [])]
            if poss and str(obs.mapped_value_code) not in poss:
                rep.rejected_invalid.append(f"INVALID_VALUE_CODE:{obs.mapped_value_code}")
                continue

        # Detect same-utterance conflicting assertions for identical evidence_id
        prev_st = seen_eids.get(obs.backend_evidence_id)
        if prev_st and prev_st != obs.assertion:
            rep.blocked_clarifications.append(obs)
            continue
        seen_eids[obs.backend_evidence_id] = obs.assertion

        # If E_55 chest pain is confirmed PRESENT, also emit E_53=PRESENT so generic pain status stays consistent!
        if obs.backend_evidence_id == "E_55" and obs.assertion == "PRESENT" and "E_53" not in seen_eids:
            rep.committable_updates.append({
                "evidence_id": "E_53",
                "presence_status": "PRESENT",
                "value": None,
                "source_observation": obs.original_text,
                "license_tier": obs.license_tier,
            })
            seen_eids["E_53"] = "PRESENT"

        rep.committable_updates.append({
            "evidence_id": obs.backend_evidence_id,
            "presence_status": obs.assertion,
            "value": obs.mapped_value_code if obs.assertion == "PRESENT" else None,
            "source_observation": obs.original_text,
            "license_tier": obs.license_tier,
        })

    return rep
