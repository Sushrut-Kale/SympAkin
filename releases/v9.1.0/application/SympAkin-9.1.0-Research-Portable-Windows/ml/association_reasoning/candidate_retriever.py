"""Seven Candidate Retrieval Strategies Over SciPy Sparse CSR Indexes (Section 18)."""

from __future__ import annotations

from typing import Literal

import numpy as np

from ml.association_reasoning.candidate_index import CohortBundle

RetrievalStrategy = Literal[
    "union",
    "intersection",
    "weighted_overlap",
    "idf_weighted",
    "frequency_aware",
    "source_quality_aware",
    "combined",
]


def retrieve_candidates(
    bundle: CohortBundle,
    confirmed_present_symptom_ids: list[str],
    strategy: RetrievalStrategy = "combined",
    max_candidates: int = 500,
) -> tuple[np.ndarray, np.ndarray]:
    """Retrieve deterministic candidate disease row indices & initial retrieval scores (NEVER misses via forced intersection)."""
    cols = [bundle.symptom_to_idx[s] for s in confirmed_present_symptom_ids if s in bundle.symptom_to_idx]
    if not cols or bundle.pos_csr.shape[0] == 0:
        return np.empty(0, dtype=np.int32), np.empty(0, dtype=np.float64)

    sub_pos = bundle.pos_csr[:, cols]
    nnz_per_row = np.diff(sub_pos.indptr)
    if strategy == "intersection":
        mask = nnz_per_row == len(cols)
        idx = np.flatnonzero(mask).astype(np.int32)
        scores = np.ones(len(idx), dtype=np.float64) * len(cols)
    else:
        mask = nnz_per_row > 0
        idx = np.flatnonzero(mask).astype(np.int32)
        if len(idx) == 0:
            return idx, np.empty(0, dtype=np.float64)
        m_sub = sub_pos[idx].toarray().astype(np.float64)
        bin_sub = (m_sub > 0).astype(np.float64)
        if strategy == "union":
            scores = np.ones(len(idx), dtype=np.float64)
        elif strategy == "weighted_overlap":
            scores = bin_sub.sum(axis=1)
        elif strategy == "idf_weighted":
            scores = bin_sub @ bundle.idf_capped[cols]
        elif strategy == "frequency_aware":
            scores = m_sub.sum(axis=1)
        elif strategy == "source_quality_aware":
            q_sub = bundle.qual_csr[idx][:, cols].toarray().astype(np.float64)
            scores = (bin_sub * q_sub).sum(axis=1)
        elif strategy == "combined":
            q_sub = bundle.qual_csr[idx][:, cols].toarray().astype(np.float64)
            scores = (m_sub * q_sub) @ bundle.idf_capped[cols]
        else:
            raise ValueError(f"Unknown retrieval strategy '{strategy}'")

    # Deterministic descending score, tie-broken by lexicographic canonical disease ID
    dis_names = np.array([bundle.disease_ids[i] for i in idx])
    order = np.lexsort((dis_names, -scores))
    top_order = order[: max(1, int(max_candidates))]
    return idx[top_order].astype(np.int32), scores[top_order]
