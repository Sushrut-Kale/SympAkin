"""Canonical Evidence Input Validator & Channel Separator (Sections 10 & 11)."""

from __future__ import annotations

from typing import Any

from ml.association_reasoning.license_policy import is_edge_permitted, validate_license_profile
from ml.association_reasoning.schemas import ConfirmedEvidenceItem, EvidenceCoverageReport, PresenceState


def validate_and_partition_evidence(
    raw_items: list[dict[str, Any] | ConfirmedEvidenceItem],
    known_symptom_ids: set[str],
    requested_license_profile: str,
) -> dict[str, Any]:
    """Validate structured evidence contracts; reject/isolate unconfirmed, non-current, non-patient, or unpermitted observations."""
    req_lic = validate_license_profile(requested_license_profile)
    confirmed_current_present: list[str] = []
    confirmed_current_absent: list[str] = []
    uncertain_or_unknown: list[str] = []
    unsupported_ids: list[str] = []
    unconfirmed_rejected: list[dict[str, Any]] = []
    historical_or_family: list[dict[str, Any]] = []
    disallowed_license: list[str] = []

    seen_pos: set[str] = set()
    seen_neg: set[str] = set()

    for raw in raw_items:
        item = raw if isinstance(raw, ConfirmedEvidenceItem) else ConfirmedEvidenceItem(**raw)
        cid = item.canonical_evidence_id.strip()

        # Check license isolation
        if not is_edge_permitted(item.license_profile, req_lic):
            disallowed_license.append(cid)
            continue

        # Confirmation-first preservation (Section 10 & 11): unconfirmed NLP hypotheses NEVER rank candidates!
        if item.confirmation_status.upper() not in ("CONFIRMED", "CORRECTED", "EXPLICIT_CONFIRMED"):
            unconfirmed_rejected.append({"canonical_evidence_id": cid, "reason": f"UNCONFIRMED_STATUS:{item.confirmation_status}"})
            continue

        # Historical & family-history routed strictly to typed non-active channels
        if item.temporality.upper() != "CURRENT" or item.experiencer.upper() != "PATIENT" or item.evidence_type.upper() in ("FAMILY_HISTORY", "MEDICAL_HISTORY"):
            historical_or_family.append(item.model_dump())
            continue

        if cid not in known_symptom_ids:
            unsupported_ids.append(cid)
            continue

        if item.evidence_state == PresenceState.PRESENT:
            if cid not in seen_pos:
                confirmed_current_present.append(cid)
                seen_pos.add(cid)
        elif item.evidence_state == PresenceState.ABSENT:
            if cid not in seen_neg and cid not in seen_pos:
                confirmed_current_absent.append(cid)
                seen_neg.add(cid)
        elif item.evidence_state in (PresenceState.UNCERTAIN, PresenceState.UNKNOWN):
            uncertain_or_unknown.append(cid)

    # Detect exact same-ID contradiction in current query
    contradictory = [s for s in confirmed_current_present if s in seen_neg]
    tot = len(raw_items)
    contrib = len(confirmed_current_present) + len(confirmed_current_absent)
    sup = contrib + len(uncertain_or_unknown)
    excluded = tot - contrib
    cov_ratio = round(len(confirmed_current_present) / max(1, len(confirmed_current_present) + len(unsupported_ids)), 4)

    coverage = EvidenceCoverageReport(
        total_observations=tot,
        confirmed_observations=tot - len(unconfirmed_rejected),
        unconfirmed_rejected=len(unconfirmed_rejected),
        historical_or_family_excluded_from_active=len(historical_or_family),
        supported_observations=sup,
        unsupported_observations=len(unsupported_ids),
        positive_active_observations=len(confirmed_current_present),
        negative_active_observations=len(confirmed_current_absent),
        uncertain_or_unknown_observations=len(uncertain_or_unknown),
        ambiguous_observations=len(contradictory),
        observations_contributing_to_ranking=contrib,
        observations_excluded_from_ranking=excluded,
        coverage_ratio=cov_ratio,
    )
    return {
        "confirmed_present": confirmed_current_present,
        "confirmed_absent": confirmed_current_absent,
        "uncertain_or_unknown": uncertain_or_unknown,
        "unsupported": unsupported_ids,
        "unconfirmed_rejected": unconfirmed_rejected,
        "historical_or_family": historical_or_family,
        "disallowed_license": disallowed_license,
        "contradictions_in_input": contradictory,
        "coverage": coverage,
    }
