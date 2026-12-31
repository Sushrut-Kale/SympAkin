"""Stage 12: Honest Disease Prior Estimation With Strict Source-Prior Semantics (Section 23)."""

from __future__ import annotations

import numpy as np

from ml.probabilistic_expansion.schemas import PriorSemanticsType


def estimate_source_class_priors(
    y_train: np.ndarray,
    num_classes: int,
    alpha: float = 1.0,
    prior_semantics: PriorSemanticsType = PriorSemanticsType.SYNTHETIC_SIMULATOR_PRIOR,
) -> dict[str, object]:
    """Estimate smoothed empirical class frequency strictly on training split & preserve provenance semantics."""
    if prior_semantics == PriorSemanticsType.CASE_SERIES_ASCERTAINMENT_NOT_PRIOR:
        raise ValueError("Positive-only case-series datasets cannot produce disease prior probabilities.")

    counts = np.bincount(y_train, minlength=num_classes).astype(np.float64)
    n = float(len(y_train))
    empirical = (counts + alpha) / (n + num_classes * alpha)
    uniform = np.full(num_classes, 1.0 / max(1, num_classes), dtype=np.float64)
    return {
        "prior_semantics": prior_semantics.value,
        "train_n": int(n),
        "class_counts": counts.astype(np.int64),
        "empirical_probs": empirical,
        "log_empirical_probs": np.log(np.clip(empirical, 1e-12, 1.0)),
        "uniform_assumption_probs": uniform,
        "log_uniform_assumption_probs": np.log(uniform),
        "is_general_population_prevalence": False,
        "note": "Smoothed empirical class frequency within training dataset cohort; NEVER real-world general population prevalence.",
    }
