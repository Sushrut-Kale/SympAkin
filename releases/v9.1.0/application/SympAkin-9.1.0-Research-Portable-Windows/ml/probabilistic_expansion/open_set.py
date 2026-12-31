"""Stage 17: Open-Set Research Handling & Abstention Policy Comparison (Section 36)."""

from __future__ import annotations

from typing import Any

import numpy as np

from ml.probabilistic_expansion.uncertainty import compute_prediction_uncertainty


def evaluate_open_set_abstention(
    in_dist_probs: np.ndarray,
    in_dist_y: np.ndarray,
    ood_probs: np.ndarray,
    min_max_prob: float = 0.40,
    max_entropy: float = 2.20,
    min_margin: float = 0.12,
    in_dist_cov: np.ndarray | None = None,
    ood_cov: np.ndarray | None = None,
    min_cov: int = 1,
) -> dict[str, Any]:
    """Compare max_prob, entropy, margin, coverage, and combined abstention on closed-set vs OOD inputs."""
    u_id = compute_prediction_uncertainty(in_dist_probs)
    u_ood = compute_prediction_uncertainty(ood_probs)
    n_id = len(in_dist_y)
    n_ood = len(ood_probs)
    cov_id = np.ones(n_id) if in_dist_cov is None else np.asarray(in_dist_cov)
    cov_ood = np.ones(n_ood) if ood_cov is None else np.asarray(ood_cov)

    policies = {
        "max_prob": (u_id["max_prob"] < min_max_prob, u_ood["max_prob"] < min_max_prob),
        "entropy": (u_id["entropy"] > max_entropy, u_ood["entropy"] > max_entropy),
        "margin": (u_id["margin"] < min_margin, u_ood["margin"] < min_margin),
        "coverage": (cov_id < min_cov, cov_ood < min_cov),
        "combined": (
            (u_id["max_prob"] < min_max_prob) | (u_id["entropy"] > max_entropy) | (u_id["margin"] < min_margin) | (cov_id < min_cov),
            (u_ood["max_prob"] < min_max_prob) | (u_ood["entropy"] > max_entropy) | (u_ood["margin"] < min_margin) | (cov_ood < min_cov),
        ),
    }

    preds_id = np.argmax(in_dist_probs, axis=1)
    out: dict[str, Any] = {}
    for pname, (abs_id, abs_ood) in policies.items():
        keep = ~abs_id
        sel_acc = float(np.mean(preds_id[keep] == in_dist_y[keep])) if np.any(keep) else 0.0
        out[pname] = {
            "closed_set_abstention_false_reject_rate": round(float(np.mean(abs_id)), 4),
            "closed_set_selective_top1_accuracy": round(sel_acc, 4),
            "ood_abstention_detection_rate": round(float(np.mean(abs_ood)), 4),
            "ood_false_acceptance_rate": round(1.0 - float(np.mean(abs_ood)), 4),
        }
    return out
