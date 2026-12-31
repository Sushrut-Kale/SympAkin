"""Corpus-Level Symptom Specificity Weighting (Section 19): Raw, IDF, Capped-IDF, Smoothed-IDF."""

from __future__ import annotations

import math
from typing import Literal

import numpy as np

WeightMode = Literal["raw", "idf", "capped_idf", "smoothed_idf"]


def compute_symptom_idf_weights(
    num_diseases: int,
    symptom_df_counts: np.ndarray,
    mode: WeightMode = "capped_idf",
    idf_cap: float = 6.0,
) -> np.ndarray:
    """Compute information-retrieval specificity weights (NOT clinical likelihood ratios) per symptom."""
    n = max(1, int(num_diseases))
    df = np.maximum(0.0, np.asarray(symptom_df_counts, dtype=np.float64))
    if mode == "raw":
        return np.where(df > 0, 1.0, 0.0)
    raw_idf = np.log((n + 1.0) / (df + 1.0)) + 1.0
    if mode == "idf":
        return raw_idf
    if mode == "capped_idf":
        return np.minimum(raw_idf, float(idf_cap))
    if mode == "smoothed_idf":
        # Dampens hyper-rare/single-source edge spikes while keeping discriminative gradient
        return np.minimum(1.0 + 0.65 * np.log((n + 1.0) / (df + 3.0)), float(idf_cap))
    raise ValueError(f"Unknown specificity weight mode '{mode}'")


def scalar_idf(num_diseases: int, df_count: int, mode: WeightMode = "capped_idf", idf_cap: float = 6.0) -> float:
    n = max(1, int(num_diseases))
    if mode == "raw":
        return 1.0 if df_count > 0 else 0.0
    val = math.log((n + 1.0) / (max(0, df_count) + 1.0)) + 1.0
    if mode == "idf":
        return val
    if mode == "capped_idf":
        return min(val, float(idf_cap))
    return min(1.0 + 0.65 * math.log((n + 1.0) / (max(0, df_count) + 3.0)), float(idf_cap))
