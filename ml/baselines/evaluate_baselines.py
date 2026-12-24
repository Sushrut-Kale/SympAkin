"""Phase 4: Reproducible ML & Adaptive Baselines on Permitted DDXPlus train_fit -> validate (WDAC-clean NumPy/SciPy/LightGBM)."""

from __future__ import annotations

import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import lightgbm as lgb
import numpy as np
import psutil
from scipy import sparse

ROOT = Path(r"S:\SympAkin")
EXP_OUT = ROOT / "experiments" / "baseline_comparison"
sys.path.insert(0, str(ROOT))

from backend.app.inference.math_engine import EPS, normalize_log_posterior  # noqa: E402
from ml.preprocessing.ddxplus_builder import build_split_arrays  # noqa: E402
from ml.preprocessing.leakage_prevention import LockedSplitGuard  # noqa: E402


def compute_ece(probs: np.ndarray, y_true: np.ndarray, n_bins: int = 15) -> float:
    conf = np.max(probs, axis=1)
    preds = np.argmax(probs, axis=1)
    accs = (preds == y_true).astype(np.float64)
    bins = np.linspace(0.0, 1.0, n_bins + 1)
    ece = 0.0
    n = float(len(y_true))
    for i in range(n_bins):
        mask = (conf > bins[i]) & (conf <= bins[i + 1]) if i > 0 else (conf >= bins[i]) & (conf <= bins[i + 1])
        cnt = int(np.sum(mask))
        if cnt > 0:
            ece += (cnt / n) * abs(float(np.mean(accs[mask])) - float(np.mean(conf[mask])))
    return float(ece)


def multiclass_brier_nll(probs: np.ndarray, y_true: np.ndarray) -> tuple[float, float]:
    n, _ = probs.shape
    p_clip = np.clip(probs, 1e-12, 1.0)
    p_clip = p_clip / np.sum(p_clip, axis=1, keepdims=True)
    idx = np.arange(n)
    nll = -float(np.mean(np.log(p_clip[idx, y_true])))
    sq_sum = np.sum(p_clip ** 2, axis=1) - 2.0 * p_clip[idx, y_true] + 1.0
    brier = float(np.mean(sq_sum))
    return nll, brier


def topk_acc(probs: np.ndarray, y_true: np.ndarray, k: int) -> float:
    topk = np.argsort(-probs, axis=1)[:, :k]
    return float(np.mean(np.any(topk == y_true[:, None], axis=1)))


def multiclass_classification_metrics(y_true: np.ndarray, y_pred: np.ndarray, k: int) -> tuple[float, float, float, float, float]:
    acc = float(np.mean(y_true == y_pred))
    cm = np.bincount(y_true * k + y_pred, minlength=k * k).reshape(k, k)
    tp = np.diag(cm).astype(np.float64)
    fp = np.sum(cm, axis=0) - tp
    fn = np.sum(cm, axis=1) - tp
    prec = np.divide(tp, tp + fp, out=np.zeros_like(tp), where=(tp + fp) > 0)
    rec = np.divide(tp, tp + fn, out=np.zeros_like(tp), where=(tp + fn) > 0)
    f1 = np.divide(2 * prec * rec, prec + rec, out=np.zeros_like(tp), where=(prec + rec) > 0)
    return acc, float(np.mean(rec)), float(np.mean(prec)), float(np.mean(rec)), float(np.mean(f1))


def evaluate_predictions(
    name: str,
    mode: str,
    probs: np.ndarray,
    y_true: np.ndarray,
    k: int,
    train_s: float,
    infer_s: float,
    avg_q: float,
) -> dict[str, Any]:
    preds = np.argmax(probs, axis=1)
    acc, bal_acc, mp, mr, mf1 = multiclass_classification_metrics(y_true, preds, k)
    nll, brier = multiclass_brier_nll(probs, y_true)
    ram_mb = round(psutil.Process().memory_info().rss / (1024 * 1024), 2)
    return {
        "model": name,
        "evaluation_mode": mode,
        "avg_questions_observed": avg_q,
        "train_time_sec": round(train_s, 3),
        "infer_time_sec": round(infer_s, 3),
        "process_rss_mb": ram_mb,
        "top1_accuracy": round(acc, 5),
        "top3_accuracy": round(topk_acc(probs, y_true, 3), 5),
        "top5_accuracy": round(topk_acc(probs, y_true, 5), 5),
        "balanced_accuracy": round(bal_acc, 5),
        "macro_precision": round(mp, 5),
        "macro_recall": round(mr, 5),
        "macro_f1": round(mf1, 5),
        "nll": round(nll, 5),
        "brier_score": round(brier, 5),
        "ece_15bins": round(compute_ece(probs, y_true), 5),
    }


def make_full_features(d: dict[str, Any], age_mean: float, age_std: float) -> sparse.csr_matrix:
    age_z = ((d["age"] - age_mean) / max(age_std, 1.0)).reshape(-1, 1)
    sex_col = d["sex_m"].astype(np.float32).reshape(-1, 1)
    demo = sparse.csr_matrix(np.hstack([age_z, sex_col]).astype(np.float32))
    return sparse.hstack([d["X"].astype(np.float32), demo], format="csr")


def simulate_masked_nb_baseline(
    nb_log_p1: np.ndarray,
    nb_log_p0: np.ndarray,
    log_prior: np.ndarray,
    X_val: sparse.csr_matrix,
    init_idx_tokens: np.ndarray,
    order_indices: np.ndarray,
    budget: int,
    seed: int = 42,
    random_order: bool = False,
) -> np.ndarray:
    """Adaptive Bayesian evaluation observing strictly initial complaint + `budget` queried features."""
    n_val, n_feat = X_val.shape
    k = log_prior.size
    rng = np.random.default_rng(seed)
    X_dense = X_val.toarray()  # ~48 MB
    log_diff = nb_log_p1 - nb_log_p0
    probs_out = np.empty((n_val, k), dtype=np.float64)

    for i in range(n_val):
        lp = log_prior.copy()
        asked = set()
        ie = int(init_idx_tokens[i])
        if 0 <= ie < n_feat and X_dense[i, ie] > 0:
            lp += log_diff[:, ie]
            asked.add(ie)

        if random_order:
            q_seq = rng.choice(n_feat, size=min(budget, n_feat), replace=False)
        else:
            q_seq = order_indices[:budget]

        for q in q_seq:
            qi = int(q)
            if qi in asked:
                continue
            asked.add(qi)
            lp += nb_log_p1[:, qi] if X_dense[i, qi] > 0 else nb_log_p0[:, qi]
        probs_out[i] = normalize_log_posterior(lp)
    return probs_out


def main() -> None:
    EXP_OUT.mkdir(parents=True, exist_ok=True)
    guard = LockedSplitGuard(allow_locked_test=False)
    meta = json.loads((ROOT / "artifacts" / "cache" / "ddxplus_prepared" / "ddxplus_metadata.json").read_text(encoding="utf-8"))
    age_mean, age_std = meta["age_mean_train_fit"], meta["age_std_train_fit"]

    tr = build_split_arrays("train_fit", guard, "train", meta=meta)
    va = build_split_arrays("validate", guard, "validate", meta=meta)
    X_tr, y_tr = tr["X"], tr["y"]
    X_va, y_va = va["X"], va["y"]
    k = len(meta["diseases"])
    n_tr, n_feat = X_tr.shape

    results: list[dict[str, Any]] = []

    # 1. Disease Frequency Prior Baseline
    t0 = time.perf_counter()
    counts = np.bincount(y_tr, minlength=k).astype(np.float64)
    priors = (counts + 1.0) / (n_tr + k)
    t_tr = time.perf_counter() - t0
    t0 = time.perf_counter()
    p_prior = np.tile(priors, (len(y_va), 1))
    t_inf = time.perf_counter() - t0
    results.append(evaluate_predictions("01_Disease_Frequency_Prior", "PRIOR_ONLY", p_prior, y_va, k, t_tr, t_inf, 0.0))

    # 6. Pure-NumPy Sparse Bernoulli Naive Bayes (fit strictly on train_fit)
    t0 = time.perf_counter()
    alpha = 1.0
    log_prior = np.log(priors)
    p1_mat = np.zeros((k, n_feat), dtype=np.float64)
    for c in range(k):
        mask = (y_tr == c)
        cnt_c = float(np.sum(mask))
        sums = np.asarray(X_tr[mask].sum(axis=0)).ravel().astype(np.float64)
        p1_mat[c, :] = np.clip((sums + alpha) / (cnt_c + 2.0 * alpha), EPS, 1.0 - EPS)
    nb_log_p1 = np.log(p1_mat)
    nb_log_p0 = np.log(1.0 - p1_mat)
    base_p0 = np.sum(nb_log_p0, axis=1)  # (K,)
    log_diff_T = (nb_log_p1 - nb_log_p0).T  # (F, K)
    t_nb_tr = time.perf_counter() - t0

    t0 = time.perf_counter()
    lp_nb_full = (X_va @ log_diff_T) + (log_prior + base_p0)[None, :]
    lp_nb_full -= np.max(lp_nb_full, axis=1, keepdims=True)
    p_nb_full = np.exp(lp_nb_full)
    p_nb_full /= np.sum(p_nb_full, axis=1, keepdims=True)
    results.append(evaluate_predictions("06_Bernoulli_Naive_Bayes_FullInfo", "FULL_EVIDENCE_BINARY", p_nb_full, y_va, k, t_nb_tr, time.perf_counter() - t0, float(n_feat)))

    # 2 & 3. Random & Static Questioning Adaptive Baselines
    feat_freq_order = np.argsort(-np.asarray(X_tr.sum(axis=0)).ravel())
    tok_map = meta["token_to_idx"]
    base_evs = meta["base_evidences"]
    init_tok_va = np.array([tok_map.get(base_evs[i], -1) if i >= 0 else -1 for i in va["init_ev_idx"]], dtype=np.int32)

    for b in (5, 10, 20):
        t0 = time.perf_counter()
        p_rand = simulate_masked_nb_baseline(nb_log_p1, nb_log_p0, log_prior, X_va, init_tok_va, feat_freq_order, b, random_order=True)
        results.append(evaluate_predictions(f"02_Random_Questioning_B{b}", "ADAPTIVE_MASKED", p_rand, y_va, k, t_nb_tr, time.perf_counter() - t0, float(b)))

        t0 = time.perf_counter()
        p_stat = simulate_masked_nb_baseline(nb_log_p1, nb_log_p0, log_prior, X_va, init_tok_va, feat_freq_order, b, random_order=False)
        results.append(evaluate_predictions(f"03_Static_Freq_Questioning_B{b}", "ADAPTIVE_MASKED", p_stat, y_va, k, t_nb_tr, time.perf_counter() - t0, float(b)))

    # 4 & 5. Symptom Overlap & Weighted Symptom Matching (Full Evidence)
    t0 = time.perf_counter()
    ds_mat = p1_mat.T.astype(np.float32)  # (F, K)
    proto = (ds_mat >= 0.05).astype(np.float32)
    idf = np.log((n_tr + 1.0) / (np.asarray(X_tr.sum(axis=0)).ravel() + 1.0)).astype(np.float32)
    t_ov_tr = time.perf_counter() - t0

    t0 = time.perf_counter()
    sc_ov = X_va @ proto
    sc_ov -= np.max(sc_ov, axis=1, keepdims=True)
    p_ov = np.exp(sc_ov)
    p_ov /= np.sum(p_ov, axis=1, keepdims=True)
    results.append(evaluate_predictions("04_Symptom_Overlap_Baseline", "FULL_EVIDENCE_BINARY", p_ov, y_va, k, t_ov_tr, time.perf_counter() - t0, float(n_feat)))

    t0 = time.perf_counter()
    w_proto = ds_mat * idf[:, None]
    sc_w = X_va @ w_proto
    sc_w -= np.max(sc_w, axis=1, keepdims=True)
    p_w = np.exp(sc_w)
    p_w /= np.sum(p_w, axis=1, keepdims=True)
    results.append(evaluate_predictions("05_Weighted_Symptom_Matching", "FULL_EVIDENCE_BINARY", p_w, y_va, k, t_ov_tr, time.perf_counter() - t0, float(n_feat)))

    # 7, 8, 9. Tree, Random Forest, and Gradient Boosting Baselines via LightGBM (Full Evidence + Demographics)
    X_tr_full = make_full_features(tr, age_mean, age_std)
    X_va_full = make_full_features(va, age_mean, age_std)

    # 7. Single-Round Decision Tree Ensemble (max_depth=16, 1 round)
    t0 = time.perf_counter()
    dt = lgb.LGBMClassifier(
        objective="multiclass", num_class=k, boosting_type="gbdt",
        n_estimators=1, learning_rate=1.0, max_depth=16, num_leaves=255,
        min_child_samples=30, n_jobs=14, random_state=42, verbose=-1,
    )
    dt.fit(X_tr_full, y_tr)
    t_dt = time.perf_counter() - t0
    t0 = time.perf_counter()
    p_dt = dt.predict_proba(X_va_full)
    results.append(evaluate_predictions("07_DecisionTree_LGBM1_FullInfo", "FULL_EVIDENCE_ML", p_dt, y_va, k, t_dt, time.perf_counter() - t0, float(n_feat)))

    # 8. Random Forest Mode (bagging_freq=1, rf)
    t0 = time.perf_counter()
    rf = lgb.LGBMClassifier(
        objective="multiclass", num_class=k, boosting_type="rf",
        n_estimators=20, bagging_freq=1, bagging_fraction=0.75, colsample_bytree=0.5,
        max_depth=20, num_leaves=127, min_child_samples=20, n_jobs=14, random_state=42, verbose=-1,
    )
    rf.fit(X_tr_full, y_tr)
    t_rf = time.perf_counter() - t0
    t0 = time.perf_counter()
    p_rf = rf.predict_proba(X_va_full)
    results.append(evaluate_predictions("08_RandomForest_LGBM_RF_FullInfo", "FULL_EVIDENCE_ML", p_rf, y_va, k, t_rf, time.perf_counter() - t0, float(n_feat)))

    # 9. Gradient Boosting (GBDT with L2 regularization & bounded depth to prevent multiclass softmax blow-up)
    t0 = time.perf_counter()
    lgbm = lgb.LGBMClassifier(
        objective="multiclass", num_class=k, boosting_type="gbdt",
        n_estimators=40, learning_rate=0.05, max_depth=8, num_leaves=31,
        reg_lambda=1.0, min_child_samples=50,
        n_jobs=14, random_state=42, verbose=-1,
    )
    lgbm.fit(X_tr_full, y_tr)
    t_lgb = time.perf_counter() - t0
    t0 = time.perf_counter()
    p_lgb = lgbm.predict_proba(X_va_full)
    results.append(evaluate_predictions("09_GradientBoosting_LGBM_FullInfo", "FULL_EVIDENCE_ML", p_lgb, y_va, k, t_lgb, time.perf_counter() - t0, float(n_feat)))

    report = {
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "dataset": "ddxplus",
        "train_split": "train_fit",
        "eval_split": "validate (132,448 patients)",
        "test_locked": True,
        "baselines": results,
    }
    (EXP_OUT / "baseline_results.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    for r in results:
        print(f"{r['model']:36s} | {r['evaluation_mode']:20s} | top1={r['top1_accuracy']:.4f} | top3={r['top3_accuracy']:.4f} | f1={r['macro_f1']:.4f} | nll={r['nll']:.4f} | ece={r['ece_15bins']:.4f}")


if __name__ == "__main__":
    main()
