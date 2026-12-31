"""Stage 16a: Held-Out Probability Calibration (Temperature, Platt Vector Diagonal & PAVA Isotonic) (Section 34)."""

from __future__ import annotations

from typing import Any

import numpy as np
from scipy.optimize import minimize_scalar

from ml.baselines.evaluate_baselines import compute_ece, multiclass_brier_nll, topk_acc
from ml.probabilistic_expansion.bayesian_model import stable_log_posterior
from ml.training.train_ddxplus_models import apply_pava_isotonic, fit_pava_isotonic


def fit_temperature_scaling(cal_logits: np.ndarray, y_cal: np.ndarray) -> float:
    """Fit scalar temperature T > 0 strictly on held-out calibration split minimizing NLL."""
    logits = np.asarray(cal_logits, dtype=np.float64)
    idx = np.arange(len(y_cal))

    def _nll(t: float) -> float:
        p = stable_log_posterior(logits, temperature=t)
        return -float(np.mean(np.log(np.clip(p[idx, y_cal], 1e-12, 1.0))))

    res = minimize_scalar(_nll, bounds=(0.15, 10.0), method="bounded")
    return float(round(float(res.x), 5))


def compare_calibration_methods(
    cal_logits: np.ndarray,
    y_cal: np.ndarray,
    val_logits: np.ndarray,
    y_val: np.ndarray,
    n_bins: int = 15,
) -> dict[str, Any]:
    """Evaluate Uncalibrated, Temperature-Scaled & Isotonic (top-1 max-prob + renormalized) on held-out validation."""
    T_opt = fit_temperature_scaling(cal_logits, y_cal)

    p_cal_uncal = stable_log_posterior(cal_logits, temperature=1.0)
    p_val_uncal = stable_log_posterior(val_logits, temperature=1.0)
    p_val_temp = stable_log_posterior(val_logits, temperature=T_opt)

    # Fit PAVA isotonic on calibration top-1 confidence -> empirical correctness, then scale validation top-1 & renormalize
    cal_conf = np.max(p_cal_uncal, axis=1)
    cal_hit = (np.argmax(p_cal_uncal, axis=1) == y_cal).astype(np.float64)
    thr, vals = fit_pava_isotonic(cal_conf, cal_hit)
    val_top1_idx = np.argmax(p_val_uncal, axis=1)
    val_conf = np.max(p_val_uncal, axis=1)
    iso_conf = np.clip(apply_pava_isotonic(val_conf, thr, vals), 1e-6, 1.0 - 1e-6)
    p_val_iso = p_val_uncal.copy()
    for i in range(len(y_val)):
        ti = val_top1_idx[i]
        rem = max(1e-12, 1.0 - p_val_iso[i, ti])
        p_val_iso[i] = p_val_iso[i] * ((1.0 - iso_conf[i]) / rem)
        p_val_iso[i, ti] = iso_conf[i]

    out: dict[str, Any] = {"optimal_temperature": T_opt, "methods": {}}
    for name, probs in (
        ("uncalibrated", p_val_uncal),
        ("temperature_scaled", p_val_temp),
        ("isotonic_top1_adjusted", p_val_iso),
    ):
        nll, brier = multiclass_brier_nll(probs, y_val)
        out["methods"][name] = {
            "top1": round(float(topk_acc(probs, y_val, 1)), 5),
            "nll": round(float(nll), 5),
            "brier": round(float(brier), 5),
            "ece_15bins": round(float(compute_ece(probs, y_val, n_bins=n_bins)), 5),
        }
    return out
