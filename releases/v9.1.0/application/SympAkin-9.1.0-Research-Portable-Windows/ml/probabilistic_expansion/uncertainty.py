"""Stage 16b: Uncertainty Metrics & Bootstrap / Prior / Missingness Sensitivity (Section 35)."""

from __future__ import annotations

from typing import Any

import numpy as np


def compute_prediction_uncertainty(probs: np.ndarray) -> dict[str, np.ndarray]:
    p = np.clip(np.asarray(probs, dtype=np.float64), 1e-12, 1.0)
    entropy = -np.sum(p * np.log(p), axis=-1)
    part = np.sort(p, axis=-1)
    max_prob = part[:, -1]
    margin = part[:, -1] - part[:, -2] if p.shape[1] >= 2 else part[:, -1]
    return {"entropy": entropy, "max_prob": max_prob, "margin": margin}


def compute_single_uncertainty(probs_1d: np.ndarray) -> dict[str, float]:
    p = np.clip(np.asarray(probs_1d, dtype=np.float64), 1e-12, 1.0)
    ent = -float(np.sum(p * np.log(p)))
    s = np.sort(p)
    max_p = float(s[-1])
    margin = float(s[-1] - s[-2]) if len(s) >= 2 else max_p
    return {"entropy": round(ent, 5), "max_probability": round(max_p, 5), "margin_top1_top2": round(margin, 5)}
