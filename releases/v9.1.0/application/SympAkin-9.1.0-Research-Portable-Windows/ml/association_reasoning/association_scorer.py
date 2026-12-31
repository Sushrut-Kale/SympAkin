"""Transparent Positive/Negative/Conflict-Aware Association Scoring & 10 Baseline Comparators (Sections 24, 27, 44)."""

from __future__ import annotations

import hashlib
from typing import Any

import numpy as np

from ml.association_reasoning.candidate_index import CohortBundle
from ml.association_reasoning.conflict_resolver import compute_conflict_penalties_and_warnings
from ml.association_reasoning.negative_evidence import (
    compute_conservative_negative_penalties,
    compute_exclusion_contradictions,
)

RANKING_METHODS = (
    "random",
    "dataset_frequency",
    "raw_overlap",
    "jaccard",
    "cosine",
    "idf_weighted",
    "bm25",
    "frequency_aware",
    "source_aware",
    "combined_conflict_aware",
)


def score_candidates(
    bundle: CohortBundle,
    candidate_indices: np.ndarray,
    confirmed_present_symptom_ids: list[str],
    confirmed_absent_symptom_ids: list[str],
    method: str = "combined_conflict_aware",
    cfg: dict[str, Any] | None = None,
    use_idf: bool = True,
    use_frequency: bool = True,
    use_source_quality: bool = True,
    use_negative_evidence: bool = True,
    use_conflict_penalty: bool = True,
    use_coverage_bonus: bool = True,
) -> dict[str, Any]:
    """Compute bounded transparent association relevance scores (NEVER normalized as disease probabilities)."""
    n_c = len(candidate_indices)
    if n_c == 0 or not confirmed_present_symptom_ids:
        return {"scores": np.empty(0, dtype=np.float64), "components": {}}

    cols = [bundle.symptom_to_idx[s] for s in confirmed_present_symptom_ids if s in bundle.symptom_to_idx]
    if not cols:
        return {"scores": np.zeros(n_c, dtype=np.float64), "components": {}}

    scoring_cfg = (cfg or {}).get("scoring", {})
    bm25_k1 = float(scoring_cfg.get("bm25_k1", 1.2))
    bm25_b = float(scoring_cfg.get("bm25_b", 0.75))
    neg_w = float(scoring_cfg.get("negative_exclusion_penalty_weight", 0.50))
    confl_w = float(scoring_cfg.get("conflict_conservative_penalty", 0.25))

    m_pos = bundle.pos_csr[candidate_indices][:, cols].toarray().astype(np.float64)
    m_bin = (m_pos > 0).astype(np.float64)
    m_qual = bundle.qual_csr[candidate_indices][:, cols].toarray().astype(np.float64)
    idf_vec = bundle.idf_capped[cols] if use_idf else np.ones(len(cols), dtype=np.float64)
    dis_deg = np.maximum(1.0, bundle.disease_degree[candidate_indices].astype(np.float64))
    avg_deg = float(np.mean(np.maximum(1.0, bundle.disease_degree)))

    n_query = float(len(cols))
    matched_cnt = m_bin.sum(axis=1)
    coverage_ratio = matched_cnt / n_query

    if method == "random":
        # Deterministic seeded pseudo-random baseline by disease_id
        scores = np.array([int(hashlib.sha1(bundle.disease_ids[int(i)].encode()).hexdigest()[:8], 16) / 4294967295.0 for i in candidate_indices], dtype=np.float64)
        return {"scores": scores, "components": {"coverage_ratio": coverage_ratio}}

    if method == "dataset_frequency":
        scores = np.array([float(bundle.disease_meta[bundle.disease_ids[int(i)]].get("available_patient_case_count", 0)) for i in candidate_indices], dtype=np.float64)
        return {"scores": scores, "components": {"coverage_ratio": coverage_ratio}}

    if method == "raw_overlap":
        scores = matched_cnt
        return {"scores": scores, "components": {"coverage_ratio": coverage_ratio}}

    if method == "jaccard":
        union_cnt = dis_deg + n_query - matched_cnt
        scores = matched_cnt / np.maximum(1.0, union_cnt)
        return {"scores": scores, "components": {"coverage_ratio": coverage_ratio}}

    if method == "cosine":
        scores = (m_bin @ idf_vec) / (np.sqrt(dis_deg) * np.sqrt(np.sum(idf_vec ** 2)))
        return {"scores": scores, "components": {"coverage_ratio": coverage_ratio}}

    if method == "idf_weighted":
        scores = m_bin @ idf_vec
        return {"scores": scores, "components": {"coverage_ratio": coverage_ratio}}

    if method == "bm25":
        tf = m_bin
        denom = tf + bm25_k1 * (1.0 - bm25_b + bm25_b * (dis_deg[:, None] / max(1.0, avg_deg)))
        bm25_mat = (tf * (bm25_k1 + 1.0)) / np.maximum(1e-6, denom)
        scores = bm25_mat @ idf_vec
        return {"scores": scores, "components": {"coverage_ratio": coverage_ratio}}

    if method == "frequency_aware":
        scores = m_pos @ idf_vec
        return {"scores": scores, "components": {"coverage_ratio": coverage_ratio}}

    if method == "source_aware":
        scores = (m_bin * m_qual) @ idf_vec
        return {"scores": scores, "components": {"coverage_ratio": coverage_ratio}}

    # Default & flagship: combined_conflict_aware (supports clean ablations via boolean flags)
    rel_mat = m_pos if use_frequency else m_bin
    if use_source_quality:
        rel_mat = rel_mat * np.where(m_qual > 0, m_qual, 0.5)
    pos_rel_raw = rel_mat @ idf_vec
    # Normalize relative to max possible query specificity weight + mild coverage scaling (NOT a probability!)
    q_max = max(1e-6, float(np.sum(idf_vec)))
    pos_norm = pos_rel_raw / q_max
    if use_coverage_bonus:
        pos_norm = 0.80 * pos_norm + 0.20 * coverage_ratio

    neg_pen_abs = np.zeros(n_c, dtype=np.float64)
    neg_pen_excl = np.zeros(n_c, dtype=np.float64)
    contradictions: dict[int, list[str]] = {int(i): [] for i in candidate_indices}
    if use_negative_evidence:
        neg_pen_abs, _ = compute_conservative_negative_penalties(bundle, candidate_indices, confirmed_absent_symptom_ids, penalty_weight=neg_w)
        neg_pen_excl, contradictions = compute_exclusion_contradictions(bundle, candidate_indices, confirmed_present_symptom_ids, penalty_weight=neg_w)
        neg_pen_abs = neg_pen_abs / q_max
        neg_pen_excl = neg_pen_excl / q_max

    confl_pen = np.zeros(n_c, dtype=np.float64)
    confl_warnings: dict[int, list[str]] = {int(i): [] for i in candidate_indices}
    if use_conflict_penalty:
        confl_pen, confl_warnings = compute_conflict_penalties_and_warnings(bundle, candidate_indices, confirmed_present_symptom_ids, conflict_penalty_weight=confl_w)
        confl_pen = confl_pen / q_max

    final_score = np.maximum(0.0, pos_norm - (neg_pen_abs + neg_pen_excl) - confl_pen)
    return {
        "scores": final_score,
        "components": {
            "positive_relevance": pos_norm,
            "coverage_ratio": coverage_ratio,
            "negative_penalty": neg_pen_abs + neg_pen_excl,
            "conflict_penalty": confl_pen,
            "contradictions": contradictions,
            "conflict_warnings": confl_warnings,
            "freq_support": np.mean(np.where(m_bin > 0, m_pos, 0.0), axis=1),
        },
    }
