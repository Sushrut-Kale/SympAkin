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
import sklearn
from scipy.optimize import minimize_scalar
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression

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

    # Expanded token P(tok=1 | D): shape (n_tok, K)
    p_tok_given_d = np.zeros((n_tok, k), dtype=np.float64)
    for c in range(k):
        mask = (y_tr == c)
        cnt_c = float(np.sum(mask))
        sums = np.asarray(X_tr[mask].sum(axis=0)).ravel().astype(np.float64)
        p_tok_given_d[:, c] = np.clip((sums + alpha) / (cnt_c + 2.0 * alpha), EPS, 1.0 - EPS)

    # Base evidence presence P(eid_active | D): shape (n_base, K)
    # Map any token "E_55@V_62" or "E_91" back to its parent base evidence index
    tok_parent_base = np.array([base_to_idx[t.split("@", 1)[0]] for t in vocab], dtype=np.int32)
    # Project X_tr -> X_base (patient x base_evidence binary indicator) cleanly via sparse aggregation matrix
    proj = np.zeros((n_tok, n_base), dtype=np.uint8)
    proj[np.arange(n_tok), tok_parent_base] = 1
    from scipy import sparse
    X_tr_base = (X_tr @ sparse.csr_matrix(proj)).astype(np.uint8)
    X_tr_base.data[:] = 1

    p_base_given_d = np.zeros((n_base, k), dtype=np.float64)
    for c in range(k):
        mask = (y_tr == c)
        cnt_c = float(np.sum(mask))
        sums = np.asarray(X_tr_base[mask].sum(axis=0)).ravel().astype(np.float64)
        p_base_given_d[:, c] = np.clip((sums + alpha) / (cnt_c + 2.0 * alpha), EPS, 1.0 - EPS)

    # Demographic likelihoods: P(sex_m=1 | D) and P(age_bucket | D)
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

    # Helper to compute full-feature uncalibrated log-posteriors (for fair calibration comparison on calibration/validate)
    log_p1 = np.log(p_tok_given_d)          # (n_tok, K)
    log_p0 = np.log(1.0 - p_tok_given_d)    # (n_tok, K)
    base_const_logp0 = np.sum(log_p0, axis=0)  # (K,)
    log_diff = log_p1 - log_p0              # (n_tok, K)

    def compute_raw_log_post(split_d: dict[str, Any]) -> np.ndarray:
        # Log-posterior = log_prior + base_const_logp0 + X @ log_diff + demographics
        lp = (split_d["X"] @ log_diff) + (log_prior + base_const_logp0)[None, :]
        # Sex term
        sm = split_d["sex_m"].astype(np.float64)[:, None]
        lp += sm * np.log(p_sex_m_given_d)[None, :] + (1.0 - sm) * np.log(1.0 - p_sex_m_given_d)[None, :]
        # Age bucket term
        ab = age_to_bucket(split_d["age"])
        lp += np.log(p_age_b_given_d[ab, :])
        return lp

    lp_cal = compute_raw_log_post(ca)
    y_cal = ca["y"]
    lp_val = compute_raw_log_post(va)
    y_val = va["y"]

    # 2. Fit Calibration Models strictly on reserved `calibration` partition
    # 2a. Uncalibrated (T = 1.0)
    p_val_uncal = np.array([normalize_log_posterior(r) for r in lp_val])

    # 2b. Temperature Scaling (minimizing NLL on calibration split)
    def cal_nll(temp: float) -> float:
        scaled = np.array([apply_temperature_scaling_log_probs(r, temp) for r in lp_cal])
        nll, _ = multiclass_brier_nll(scaled, y_cal)
        return nll

    res_t = minimize_scalar(cal_nll, bounds=(0.1, 15.0), method="bounded")
    best_temp = float(res_t.x)
    p_val_temp = np.array([apply_temperature_scaling_log_probs(r, best_temp) for r in lp_val])

    # 2c. Platt-style Multiclass Logistic Recalibration on top log-posteriors (fitted on calibration)
    lp_cal_centered = lp_cal - np.max(lp_cal, axis=1, keepdims=True)
    lp_val_centered = lp_val - np.max(lp_val, axis=1, keepdims=True)
    platt = LogisticRegression(C=1.0, max_iter=200)
    platt.fit(lp_cal_centered, y_cal)
    p_val_platt = platt.predict_proba(lp_val_centered)

    # 2d. One-vs-Rest Isotonic Calibration (normalized) fitted on calibration
    p_cal_raw = np.array([normalize_log_posterior(r) for r in lp_cal])
    p_val_iso = np.zeros_like(p_val_uncal)
    for c in range(k):
        iso = IsotonicRegression(out_of_bounds="clip")
        iso.fit(p_cal_raw[:, c], (y_cal == c).astype(np.float64))
        p_val_iso[:, c] = iso.predict(p_val_uncal[:, c])
    p_val_iso = np.clip(p_val_iso, 1e-12, 1.0)
    p_val_iso /= np.sum(p_val_iso, axis=1, keepdims=True)

    cal_methods = []
    for cname, pv in [
        ("Uncalibrated_Bayes_T1.0", p_val_uncal),
        (f"Temperature_Scaled_T{best_temp:.3f}", p_val_temp),
        ("Platt_Multinomial_Recalibration", p_val_platt),
        ("Isotonic_OvR_Normalized", p_val_iso),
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

    # Save verified checksummed artifact into ml/model_registry target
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
            "scikit_learn": sklearn.__version__,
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
    # Copy metadata right alongside model artifact for zero-dependency backend serving
    (ART_MODEL / "ddxplus_metadata.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")

    print("TRAINING + CALIBRATION COMPLETE. Temp =", round(best_temp, 4))
    for m in cal_methods:
        print(" ", m)


if __name__ == "__main__":
    main()
