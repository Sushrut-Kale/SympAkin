"""Association Uncertainty & Open-Set Ambiguity Estimator (Sections 30 & 31)."""

from __future__ import annotations

from typing import Any

import numpy as np

from ml.association_reasoning.schemas import OpenSetStatus


def evaluate_uncertainty_and_open_set(
    coverage_report: dict[str, Any],
    ranked_scores: np.ndarray,
    total_candidates_retrieved: int,
    has_conflict_top1: bool = False,
    cfg: dict[str, Any] | None = None,
) -> tuple[OpenSetStatus, bool, str | None, dict[str, Any]]:
    """Determine open-set status and conservative abstention decision without pretending probabilities."""
    ab_cfg = (cfg or {}).get("abstention", {})
    min_pos = int(ab_cfg.get("min_supported_positive_observations", 1))
    min_score = float(ab_cfg.get("min_top_score", 0.15))
    min_margin = float(ab_cfg.get("min_top1_top2_margin_for_confident_ambig", 0.02))
    min_cov = float(ab_cfg.get("min_evidence_coverage_ratio", 0.25))

    cov = coverage_report["coverage"]
    if cov.positive_active_observations == 0 and cov.unsupported_observations > 0:
        return OpenSetStatus.UNSUPPORTED_EVIDENCE, True, "ALL_OBSERVATIONS_OUTSIDE_SUPPORTED_SCHEMA", {"top1_score": 0.0, "margin": 0.0}
    if cov.positive_active_observations < min_pos:
        return OpenSetStatus.INSUFFICIENT_EVIDENCE, True, "NO_CONFIRMED_CURRENT_PATIENT_POSITIVE_SYMPTOMS", {"top1_score": 0.0, "margin": 0.0}
    if cov.coverage_ratio < min_cov:
        return OpenSetStatus.UNSUPPORTED_EVIDENCE, True, "LOW_SCHEMA_EVIDENCE_COVERAGE_RATIO", {"top1_score": float(ranked_scores[0]) if len(ranked_scores) else 0.0, "margin": 0.0}
    if total_candidates_retrieved == 0 or len(ranked_scores) == 0:
        return OpenSetStatus.RESEARCH_SCOPE_LIMITATION, True, "NO_MATCHING_DISEASE_CANDIDATES_IN_COHORT", {"top1_score": 0.0, "margin": 0.0}

    top1 = float(ranked_scores[0])
    top2 = float(ranked_scores[1]) if len(ranked_scores) > 1 else 0.0
    margin = round(top1 - top2, 6)

    if top1 < min_score:
        return OpenSetStatus.INSUFFICIENT_EVIDENCE, True, "TOP_ASSOCIATION_SCORE_BELOW_THRESHOLD", {"top1_score": top1, "margin": margin}
    if len(ranked_scores) >= 2 and margin < min_margin:
        status = OpenSetStatus.REQUIRES_CLARIFICATION if has_conflict_top1 else OpenSetStatus.AMBIGUOUS_CANDIDATES
        return status, False, f"CLOSE_CANDIDATE_SEPARATION_MARGIN_{margin}", {"top1_score": top1, "margin": margin}
    return OpenSetStatus.ASSOCIATION_RESULTS_AVAILABLE, False, None, {"top1_score": top1, "margin": margin}
