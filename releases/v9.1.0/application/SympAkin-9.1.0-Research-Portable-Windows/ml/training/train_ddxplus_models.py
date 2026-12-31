"""Phase 5: Train Probabilistic Bayesian+EIG Model on train_fit and Fit Calibration strictly on calibration."""

from __future__ import annotations

import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import lightgbm as lgb
import numpy as np
import scipy
from scipy import sparse
from scipy.optimize import minimize, minimize_scalar

ROOT = Path(r"S:\SympAkin")
ART_MODEL = ROOT / "artifacts" / "models" / "ddxplus_bayesian_eig_v3"
CAL_OUT = ROOT / "experiments" / "calibration"
sys.path.insert(0, str(ROOT))

from backend.app.inference.math_engine import (  # noqa: E402
    EPS,
    apply_temperature_scaling_log_probs,
    normalize_log_posterior,
)
from ml.baselines.evaluate_baselines import compute_ece, multiclass_brier_nll, topk_acc  # noqa: E402
from ml.model_registry.registry import save_bayesian_artifact  # noqa: E402
from ml.preprocessing.ddxplus_builder import build_split_arrays  # noqa: E402
from ml.preprocessing.leakage_prevention import LockedSplitGuard  # noqa: E402


AGE_EDGES = np.array([0.0, 5.0, 18.0, 40.0, 65.0, 200.0], dtype=np.float32)


def age_to_bucket(ages: np.ndarray) -> np.ndarray:
    idx = np.searchsorted(AGE_EDGES[1:-1], ages, side="right")
    return idx.astype(np.int32)


def fit_pava_isotonic(scores: np.ndarray, targets: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Pure-NumPy Pool-Adjacent-Violators Algorithm (PAVA) for isotonic probability calibration."""
    order = np.argsort(scores, kind="mergesort")
    x_s = scores[order]
    y_s = targets[order].astype(np.float64)
    blocks: list[list[float]] = []  # [sum_y, count, min_x, max_x]
    for xi, yi in zip(x_s, y_s):
        blocks.append([float(yi), 1.0, float(xi), float(xi)])
        while len(blocks) >= 2 and (blocks[-2][0] / blocks[-2][1]) > (blocks[-1][0] / blocks[-1][1]):
            b2 = blocks.pop()
            blocks[-1][0] += b2[0]
            blocks[-1][1] += b2[1]
            blocks[-1][3] = b2[3]
    thresholds = np.array([b[3] for b in blocks], dtype=np.float64)
    values = np.array([b[0] / b[1] for b in blocks], dtype=np.float64)
    return thresholds, values


def apply_pava_isotonic(scores: np.ndarray, thresholds: np.ndarray, values: np.ndarray) -> np.ndarray:
    idx = np.clip(np.searchsorted(thresholds, scores, side="left"), 0, len(values) - 1)
    return values[idx]


def main() -> None:
    CAL_OUT.mkdir(parents=True, exist_ok=True)
    guard = LockedSplitGuard(allow_locked_test=False)

    meta = json.loads((ROOT / "artifacts" / "cache" / "ddxplus_prepared" / "ddxplus_metadata.json").read_text(encoding="utf-8"))
    k = len(meta["diseases"])
    vocab = meta["vocab_tokens"]
    base_evs = meta["base_evidences"]
    base_to_idx = meta["base_evidence_to_idx"]

    tr = build_split_arrays("train_fit", guard, "train", meta=meta)
    ca = build_split_arrays("calibration", guard, "calibrate", meta=meta)
    va = build_split_arrays("validate", guard, "validate", meta=meta)

    X_tr, y_tr = tr["X"], tr["y"]
    n_tr, n_tok = X_tr.shape
    n_base = len(base_evs)

    # 1. Fit priors and Laplace-smoothed likelihoods strictly on train_fit
    alpha = 1.0
    class_counts = np.bincount(y_tr, minlength=k).astype(np.float64)
    prior_probs = (class_counts + alpha) / (n_tr + k * alpha)
    log_prior = np.log(prior_probs)

    p_tok_given_d = np.zeros((n_tok, k), dtype=np.float64)
    for c in range(k):
        mask = (y_tr == c)
        cnt_c = float(np.sum(mask))
        sums = np.asarray(X_tr[mask].sum(axis=0)).ravel().astype(np.float64)
        p_tok_given_d[:, c] = np.clip((sums + alpha) / (cnt_c + 2.0 * alpha), EPS, 1.0 - EPS)

    tok_parent_base = np.array([base_to_idx[t.split("@", 1)[0]] for t in vocab], dtype=np.int32)
    proj = np.zeros((n_tok, n_base), dtype=np.uint8)
    proj[np.arange(n_tok), tok_parent_base] = 1
    X_tr_base = (X_tr @ sparse.csr_matrix(proj)).astype(np.uint8)
    X_tr_base.data[:] = 1

    p_base_given_d = np.zeros((n_base, k), dtype=np.float64)
    for c in range(k):
        mask = (y_tr == c)
        cnt_c = float(np.sum(mask))
        sums = np.asarray(X_tr_base[mask].sum(axis=0)).ravel().astype(np.float64)
        p_base_given_d[:, c] = np.clip((sums + alpha) / (cnt_c + 2.0 * alpha), EPS, 1.0 - EPS)

    p_sex_m_given_d = np.zeros(k, dtype=np.float64)
    n_age_b = len(AGE_EDGES) - 1
    p_age_b_given_d = np.zeros((n_age_b, k), dtype=np.float64)
    tr_age_b = age_to_bucket(tr["age"])
    for c in range(k):
        mask = (y_tr == c)
        cnt_c = float(np.sum(mask))
        p_sex_m_given_d[c] = np.clip((float(np.sum(tr["sex_m"][mask])) + alpha) / (cnt_c + 2.0 * alpha), EPS, 1.0 - EPS)
        b_cnts = np.bincount(tr_age_b[mask], minlength=n_age_b).astype(np.float64)
        p_age_b_given_d[:, c] = np.clip((b_cnts + alpha) / (cnt_c + n_age_b * alpha), EPS, 1.0 - EPS)

    log_p1 = np.log(p_tok_given_d)
    log_p0 = np.log(1.0 - p_tok_given_d)
    base_const_logp0 = np.sum(log_p0, axis=0)
    log_diff = log_p1 - log_p0

    def compute_raw_log_post(split_d: dict[str, Any]) -> np.ndarray:
        lp = (split_d["X"] @ log_diff) + (log_prior + base_const_logp0)[None, :]
        sm = split_d["sex_m"].astype(np.float64)[:, None]
        lp += sm * np.log(p_sex_m_given_d)[None, :] + (1.0 - sm) * np.log(1.0 - p_sex_m_given_d)[None, :]
        ab = age_to_bucket(split_d["age"])
        lp += np.log(p_age_b_given_d[ab, :])
        return lp

    lp_cal = compute_raw_log_post(ca)
    y_cal = ca["y"]
    lp_val = compute_raw_log_post(va)
    y_val = va["y"]

    # 2a. Uncalibrated (T = 1.0)
    def vectorized_softmax(lp_mat: np.ndarray, temp: float = 1.0) -> np.ndarray:
        z = lp_mat / temp
        z -= np.max(z, axis=1, keepdims=True)
        e = np.exp(z)
        return e / np.sum(e, axis=1, keepdims=True)

    p_val_uncal = vectorized_softmax(lp_val, 1.0)

    # 2b. Temperature Scaling (fitted strictly on `calibration`)
    def cal_nll(temp: float) -> float:
        scaled = vectorized_softmax(lp_cal, temp)
        nll, _ = multiclass_brier_nll(scaled, y_cal)
        return nll

    res_t = minimize_scalar(cal_nll, bounds=(0.1, 15.0), method="bounded")
    best_temp = float(res_t.x)
    p_val_temp = vectorized_softmax(lp_val, best_temp)

    # 2c. Vector Scaling (Diagonal Temperature + Bias per class via SciPy L-BFGS-B on calibration)
    lp_cal_c = lp_cal - np.max(lp_cal, axis=1, keepdims=True)
    lp_val_c = lp_val - np.max(lp_val, axis=1, keepdims=True)
    idx_cal = np.arange(len(y_cal))

    def vec_scale_loss_and_grad(params: np.ndarray) -> tuple[float, np.ndarray]:
        w = params[:k]
        b = params[k:]
        logits = lp_cal_c * w[None, :] + b[None, :]
        logits -= np.max(logits, axis=1, keepdims=True)
        ex = np.exp(logits)
        probs = ex / np.sum(ex, axis=1, keepdims=True)
        nll = -float(np.mean(np.log(np.clip(probs[idx_cal, y_cal], 1e-12, 1.0))))
        reg = 1e-4 * float(np.sum((w - 1.0) ** 2) + np.sum(b ** 2))
        diff = probs.copy()
        diff[idx_cal, y_cal] -= 1.0
        diff /= float(len(y_cal))
        gw = np.sum(diff * lp_cal_c, axis=0) + 2e-4 * (w - 1.0)
        gb = np.sum(diff, axis=0) + 2e-4 * b
        return nll + reg, np.concatenate([gw, gb])

    init_params = np.concatenate([np.full(k, 1.0 / best_temp), np.zeros(k)])
    res_vs = minimize(vec_scale_loss_and_grad, init_params, jac=True, method="L-BFGS-B", options={"maxiter": 80})
    w_vs = res_vs.x[:k]
    b_vs = res_vs.x[k:]
    p_val_vs = vectorized_softmax(lp_val_c * w_vs[None, :] + b_vs[None, :], 1.0)

    # 2d. One-vs-Rest Isotonic Regression (PAVA) fitted on calibration
    p_cal_raw = vectorized_softmax(lp_cal, 1.0)
    p_val_iso = np.zeros_like(p_val_uncal)
    for c in range(k):
        th, val = fit_pava_isotonic(p_cal_raw[:, c], (y_cal == c).astype(np.float64))
        p_val_iso[:, c] = apply_pava_isotonic(p_val_uncal[:, c], th, val)
    p_val_iso = np.clip(p_val_iso, 1e-12, 1.0)
    p_val_iso /= np.sum(p_val_iso, axis=1, keepdims=True)

    cal_methods = []
    for cname, pv in [
        ("Uncalibrated_Bayes_T1.0", p_val_uncal),
        (f"Temperature_Scaled_T{best_temp:.3f}", p_val_temp),
        ("Vector_Scaling_PlattDiag", p_val_vs),
        ("Isotonic_PAVA_Normalized", p_val_iso),
    ]:
        nll, brier = multiclass_brier_nll(pv, y_val)
        ece = compute_ece(pv, y_val)
        cal_methods.append(
            {
                "method": cname,
                "validate_top1": round(topk_acc(pv, y_val, 1), 5),
                "validate_top3": round(topk_acc(pv, y_val, 3), 5),
                "validate_nll": round(nll, 5),
                "validate_brier": round(brier, 5),
                "validate_ece_15bins": round(ece, 5),
            }
        )

    cal_report = {
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "calibration_split": f"train_reserved_10pct ({len(y_cal):,} patients)",
        "evaluation_split": f"validate ({len(y_val):,} patients)",
        "fitted_temperature": best_temp,
        "methods": cal_methods,
    }
    (CAL_OUT / "calibration_results.json").write_text(json.dumps(cal_report, indent=2), encoding="utf-8")

    tr_hash = hashlib.sha256(",".join(map(str, tr["patient_ids"][:1000])).encode()).hexdigest()[:16]
    arrays = {
        "prior_probs": prior_probs,
        "log_prior": log_prior,
        "p_tok_given_d": p_tok_given_d,
        "p_base_given_d": p_base_given_d,
        "p_sex_m_given_d": p_sex_m_given_d,
        "p_age_b_given_d": p_age_b_given_d,
        "age_edges": AGE_EDGES,
        "temperature": np.array([best_temp], dtype=np.float64),
    }
    manifest = {
        "model_id": "ddxplus_bayesian_eig",
        "model_version": "3.0.0",
        "algorithm_name": "LogSpaceBernoulliNaiveBayes_TemperatureScaled_EIG",
        "training_dataset_version": "V2_FROZEN_2026_12_24",
        "training_split_hash": f"train_fit_{len(y_tr)}_{tr_hash}",
        "feature_schema_version": f"ddxplus_tokens_{n_tok}_base_{n_base}",
        "preprocessing_version": "1.0.0",
        "calibration_version": f"temperature_scaling_T={best_temp:.4f}",
        "training_configuration": {
            "laplace_alpha": alpha,
            "train_fit_rows": int(n_tr),
            "calibration_rows": int(len(y_cal)),
            "age_edges": AGE_EDGES.tolist(),
        },
        "random_seed": 42,
        "dependency_versions": {
            "numpy": np.__version__,
            "scipy": scipy.__version__,
            "lightgbm": lgb.__version__,
        },
        "evaluation_metrics": {"calibration_comparison_on_validate": cal_methods},
        "applicable_licenses": "CC BY 4.0 (DDXPlus)",
        "known_limitations": (
            "Synthetic Canadian benchmark distribution across 49 pathologies; "
            "conditional independence assumption smoothed via temperature scaling; "
            "benchmark-calibrated probabilities are NOT clinically calibrated real-world priors."
        ),
    }
    save_bayesian_artifact(ART_MODEL, arrays, manifest)
    (ART_MODEL / "ddxplus_metadata.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")

    print("TRAINING + CALIBRATION COMPLETE. Temp =", round(best_temp, 4))
    for m in cal_methods:
        print(" ", m)


if __name__ == "__main__":
    main()
