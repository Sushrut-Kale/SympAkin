"""Conflict-Aware Association Handling Without Averaging Incompatible Values (Section 26)."""

from __future__ import annotations

from typing import Any

import numpy as np

from ml.association_reasoning.candidate_index import CohortBundle


def compute_conflict_penalties_and_warnings(
    bundle: CohortBundle,
    candidate_indices: np.ndarray,
    confirmed_present_symptom_ids: list[str],
    conflict_penalty_weight: float = 0.25,
) -> tuple[np.ndarray, dict[int, list[str]]]:
    """Flag unresolved cross-source polarity/frequency conflicts & compute conservative uncertainty penalty (not probability)."""
    n_c = len(candidate_indices)
    penalties = np.zeros(n_c, dtype=np.float64)
    warnings: dict[int, list[str]] = {int(i): [] for i in candidate_indices}
    pos_cols = [bundle.symptom_to_idx[s] for s in confirmed_present_symptom_ids if s in bundle.symptom_to_idx]
    pos_sids = [s for s in confirmed_present_symptom_ids if s in bundle.symptom_to_idx]
    if not pos_cols or bundle.conflict_csr.nnz == 0:
        return penalties, warnings

    sub_confl = bundle.conflict_csr[candidate_indices][:, pos_cols].toarray()
    sub_idf = bundle.idf_capped[pos_cols]
    penalties = (sub_confl @ sub_idf) * float(conflict_penalty_weight)
    for row_i, d_idx in enumerate(candidate_indices):
        did = bundle.disease_ids[int(d_idx)]
        for col_j, flag in enumerate(sub_confl[row_i]):
            if flag > 0.0:
                sid = pos_sids[col_j]
                warnings[int(d_idx)].append(f"Unresolved cross-source conflict for ({did}, {sid}); estimates not averaged.")
    return penalties, warnings
