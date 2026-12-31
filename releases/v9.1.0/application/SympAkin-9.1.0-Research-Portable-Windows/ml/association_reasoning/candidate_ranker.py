"""Deterministic Candidate Ranker with Multi-Dimensional Tie-Breaking (Section 27)."""

from __future__ import annotations

from typing import Any

import numpy as np

from ml.association_reasoning.association_scorer import score_candidates
from ml.association_reasoning.candidate_index import CohortBundle
from ml.association_reasoning.candidate_retriever import retrieve_candidates


def rank_disease_candidates(
    bundle: CohortBundle,
    confirmed_present_symptom_ids: list[str],
    confirmed_absent_symptom_ids: list[str],
    retrieval_strategy: str = "combined",
    ranking_method: str = "combined_conflict_aware",
    top_k: int = 20,
    max_candidates: int = 500,
    cfg: dict[str, Any] | None = None,
    **ablation_kwargs: bool,
) -> dict[str, Any]:
    """Retrieve and deterministically rank candidate diseases without ever emitting probability labels."""
    cand_idx, _ = retrieve_candidates(bundle, confirmed_present_symptom_ids, strategy=retrieval_strategy, max_candidates=max_candidates)
    if len(cand_idx) == 0:
        return {"candidate_indices": cand_idx, "ranked_indices": cand_idx, "scores": np.empty(0), "components": {}}

    scored = score_candidates(
        bundle,
        cand_idx,
        confirmed_present_symptom_ids,
        confirmed_absent_symptom_ids,
        method=ranking_method,
        cfg=cfg,
        **ablation_kwargs,
    )
    scores = scored["scores"]
    cov = scored["components"].get("coverage_ratio", np.zeros(len(cand_idx)))
    dis_ids = np.array([bundle.disease_ids[int(i)] for i in cand_idx])
    order = np.lexsort((dis_ids, -cov, -scores))
    top_order = order[: max(1, int(top_k))]

    return {
        "candidate_indices": cand_idx,
        "ranked_indices": cand_idx[top_order],
        "ranked_scores": scores[top_order],
        "all_order": order,
        "scores": scores,
        "components": scored["components"],
    }
