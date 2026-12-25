"""Abstention Wrapper Providing Pre- and Post-Abstention Metrics (Section 31)."""

from __future__ import annotations

from typing import Any

from ml.association_reasoning.uncertainty_estimator import evaluate_uncertainty_and_open_set


def apply_abstention_policy(
    coverage_report: dict[str, Any],
    ranked_scores,
    total_candidates_retrieved: int,
    has_conflict_top1: bool = False,
    cfg: dict[str, Any] | None = None,
) -> dict[str, Any]:
    status, abstained, reason, stats = evaluate_uncertainty_and_open_set(
        coverage_report, ranked_scores, total_candidates_retrieved, has_conflict_top1, cfg=cfg
    )
    return {
        "open_set_status": status,
        "abstained": abstained,
        "abstention_reason": reason,
        "uncertainty_stats": stats,
    }
