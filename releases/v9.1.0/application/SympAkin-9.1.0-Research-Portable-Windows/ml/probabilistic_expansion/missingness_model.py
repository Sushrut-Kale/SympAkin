"""Stage 10: Explicit Six-State Missingness Semantics & Sensitivity Auditing (Section 20)."""

from __future__ import annotations

from typing import Any

from ml.probabilistic_expansion.schemas import PresenceState, ProbabilisticEvidenceItem


def filter_and_partition_evidence(
    evidence_items: list[dict[str, Any] | ProbabilisticEvidenceItem],
    allowed_license: str = "unrestricted",
) -> dict[str, Any]:
    """Validate structured evidence via confirmation-first & six-state presence rules without mutating sessions."""
    present: list[ProbabilisticEvidenceItem] = []
    absent: list[ProbabilisticEvidenceItem] = []
    uncertain_or_unknown: list[ProbabilisticEvidenceItem] = []
    unasked_or_na: list[ProbabilisticEvidenceItem] = []
    rejected_unconfirmed: list[dict[str, Any]] = []
    excluded_context: list[ProbabilisticEvidenceItem] = []

    for raw in evidence_items:
        item = raw if isinstance(raw, ProbabilisticEvidenceItem) else ProbabilisticEvidenceItem(**raw)
        if item.license_profile == "unverified_quarantine" or (allowed_license == "unrestricted" and item.license_profile != "unrestricted"):
            raise PermissionError(f"Cross-license evidence rejected: {item.evidence_id} ({item.license_profile})")
        if str(item.confirmation_status).upper() != "CONFIRMED":
            rejected_unconfirmed.append({"evidence_id": item.evidence_id, "reason": f"CONFIRMATION_STATUS:{item.confirmation_status}"})
            continue
        if str(item.temporality).upper() != "CURRENT" or str(item.experiencer).upper() != "PATIENT":
            excluded_context.append(item)
            continue

        if item.evidence_state == PresenceState.PRESENT:
            present.append(item)
        elif item.evidence_state == PresenceState.ABSENT:
            absent.append(item)
        elif item.evidence_state in (PresenceState.UNCERTAIN, PresenceState.UNKNOWN):
            uncertain_or_unknown.append(item)
        else:
            unasked_or_na.append(item)

    return {
        "present": present,
        "absent": absent,
        "uncertain_or_unknown": uncertain_or_unknown,
        "unasked_or_na": unasked_or_na,
        "rejected_unconfirmed": rejected_unconfirmed,
        "excluded_context": excluded_context,
    }
