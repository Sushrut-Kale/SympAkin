"""Conservative Negative Evidence & Conflict-Aware Evaluation Helpers (Sections 25 & 26)."""

from __future__ import annotations

from typing import Any

import numpy as np

from ml.association_reasoning.candidate_index import CohortBundle


def compute_conservative_negative_penalties(
    bundle: CohortBundle,
    candidate_indices: np.ndarray,
    confirmed_absent_symptom_ids: list[str],
    penalty_weight: float = 0.50,
) -> tuple[np.ndarray, dict[int, list[str]]]:
    """Penalize ONLY explicit KB exclusions when patient confirms symptom PRESENT, or strong obligate exclusions.
    CRITICAL RULE: Missing disease-symptom edges are NEVER treated as negative evidence, and single absent
    associated symptoms never eliminate a candidate disease.
    """
    n_c = len(candidate_indices)
    penalties = np.zeros(n_c, dtype=np.float64)
    contradictions: dict[int, list[str]] = {int(i): [] for i in candidate_indices}
    if not confirmed_absent_symptom_ids:
        return penalties, contradictions

    # For ABSENT patient observations: check only OBLIGATE / >=0.95 symptoms (mild penalty), NOT missing edges!
    abs_cols = [bundle.symptom_to_idx[s] for s in confirmed_absent_symptom_ids if s in bundle.symptom_to_idx]
    if not abs_cols:
        return penalties, contradictions

    sub_flo = bundle.freq_lo_csr[candidate_indices][:, abs_cols].toarray()
    sub_idf = bundle.idf_capped[abs_cols]
    # Apply mild penalty ONLY if source explicitly marked lower_bound >= 0.80 ("VeryFrequent / Obligate")
    obligate_mask = (sub_flo >= 0.80).astype(np.float64)
    penalties = (obligate_mask @ sub_idf) * (0.25 * float(penalty_weight))
    return penalties, contradictions


def compute_exclusion_contradictions(
    bundle: CohortBundle,
    candidate_indices: np.ndarray,
    confirmed_present_symptom_ids: list[str],
    penalty_weight: float = 0.50,
) -> tuple[np.ndarray, dict[int, list[str]]]:
    """Check when a patient confirms a symptom PRESENT that is EXPLICITLY_EXCLUDED for a candidate disease."""
    n_c = len(candidate_indices)
    penalties = np.zeros(n_c, dtype=np.float64)
    contradicted: dict[int, list[str]] = {int(i): [] for i in candidate_indices}
    if not confirmed_present_symptom_ids or bundle.excl_csr.nnz == 0:
        return penalties, contradicted

    pos_cols = [bundle.symptom_to_idx[s] for s in confirmed_present_symptom_ids if s in bundle.symptom_to_idx]
    pos_sids = [s for s in confirmed_present_symptom_ids if s in bundle.symptom_to_idx]
    if not pos_cols:
        return penalties, contradicted

    sub_excl = bundle.excl_csr[candidate_indices][:, pos_cols].toarray()
    sub_idf = bundle.idf_capped[pos_cols]
    penalties = (sub_excl @ sub_idf) * float(penalty_weight)
    for row_i, d_idx in enumerate(candidate_indices):
        for col_j, val in enumerate(sub_excl[row_i]):
            if val > 0.0:
                contradicted[int(d_idx)].append(pos_sids[col_j])
    return penalties, contradicted
