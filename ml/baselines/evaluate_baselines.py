"""Phase 4: Reproducible ML & Adaptive Baselines on Permitted DDXPlus train_fit -> validate."""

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
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    f1_score,
    precision_score,
    recall_score,
)
from sklearn.naive_bayes import BernoulliNB
from sklearn.tree import DecisionTreeClassifier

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
    n, k = probs.shape
    p_clip = np.clip(probs, 1e-12, 1.0)
    p_clip = p_clip / np.sum(p_clip, axis=1, keepdims=True)
    idx = np.arange(n)
    nll = -float(np.mean(np.log(p_clip[idx, y_true])))
    # Multiclass Brier: mean_i sum_c (p_{ic} - y_{ic})^2
    sq_sum = np.sum(p_clip ** 2, axis=1) - 2.0 * p_clip[idx, y_true] + 1.0
    brier = float(np.mean(sq_sum))
    return nll, brier


def topk_acc(probs: np.ndarray, y_true: np.ndarray, k: int) -> float:
    topk = np.argsort(-probs, axis=1)[:, :k]
    return float(np.mean(np.any(topk == y_true[:, None], axis=1)))


def evaluate_predictions(
    name: str,
    mode: str,
    probs: np.ndarray,
    y_true: np.ndarray,
    train_s: float,
    infer_s: float,
    avg_q: float,
) -> dict[str, Any]:
    preds = np.argmax(probs, axis=1)
    nll, brier = multiclass_brier_nll(probs, y_true)
    ram_mb = round(psutil.Process().memory_info().rss / (1024 * 1024), 2)
    return {
        "model": name,
        "evaluation_mode": mode,
        "avg_questions_observed": avg_q,
        "train_time_sec": round(train_s, 3),
        "infer_time_sec": round(infer_s, 3),
        "process_rss_mb": ram_mb,
        "top1_accuracy": round(float(accuracy_score(y_true, preds)), 5),
        "top3_accuracy": round(topk_acc(probs, y_true, 3), 5),
        "top5_accuracy": round(topk_acc(probs, y_true, 5), 5),
        "balanced_accuracy": round(float(balanced_accuracy_score(y_true, preds)), 5),
        "macro_precision": round(float(precision_score(y_true, preds, average="macro", zero_division=0)), 5),
        "macro_recall": round(float(recall_score(y_true, preds, average="macro", zero_division=0)), 5),
        "macro_f1": round(float(f1_score(y_true, preds, average="macro", zero_division=0)), 5),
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
    """Adaptive Bayesian evaluation where ONLY `budget` binary/categorical queries are observed + initial complaint."""
    n_val, n_feat = X_val.shape
    k = log_prior.size
    rng = np.random.default_rng(seed)
    X_dense_sub = X_val.toarray()  # 132k * 351 bytes = 46 MB only!

    # Start every patient from prior + initial presenting symptom if mapped
    log_diff = nb_log_p1 - nb_log_p0  # (K, F)
    probs_out = np.empty((n_val, k), dtype=np.float64)

    for i in range(n_val):
        lp = log_prior.copy()
        asked = set()
        ie = int(init_idx_tokens[i])
        if 0 <= ie < n_feat:
            lp += log_diff[:, ie] if X_dense_sub[i, ie] > 0 else 0.0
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
            if X_dense_sub[i, qi] > 0:
                lp += nb_log_p1[:, qi]
            else:
                lp += nb_log_p0[:, qi]
        probs_out[i] = normalize_log_posterior(lp)
    return probs_out


def main() -> None:
    EXP_OUT.mkdir(parents=True, exist_ok=True)
    guard = LockedSplitGuard(allow_locked_test=False)

    meta_p = ROOT / "artifacts" / "cache" / "ddxplus_prepared" / "ddxplus_metadata.json"
    meta = json.loads(meta_p.read_text(encoding="utf-8"))
    age_mean, age_std = meta["age_mean_train_fit"], meta["age_std_train_fit"]

    tr = build_split_arrays("train_fit", guard, "train", meta=meta)
    va = build_split_arrays("validate", guard, "validate", meta=meta)
    X_tr, y_tr = tr["X"], tr["y"]
    X_va, y_va = va["X"], va["y"]
    k = len(meta["diseases"])

    results: list[dict[str, Any]] = []

    # 1. Disease Frequency Prior Baseline
    t0 = time.perf_counter()
    counts = np.bincount(y_tr, minlength=k).astype(np.float64)
    priors = (counts + 1.0) / (len(y_tr) + k)
    t_tr = time.perf_counter() - t0
    t0 = time.perf_counter()
    p_prior = np.tile(priors, (len(y_va), 1))
    t_inf = time.perf_counter() - t0
    results.append(evaluate_predictions("01_Disease_Frequency_Prior", "PRIOR_ONLY", p_prior, y_va, t_tr, t_inf, 0.0))

    # 2 & 3. Adaptive Questioning Lower Bounds via Naive Bayes Likelihoods (budget=10, subset 10k val for runtime parity or full 132k vectorized)
    t0 = time.perf_counter()
    nb = BernoulliNB(alpha=1.0)
    nb.fit(X_tr, y_tr)
    t_nb_tr = time.perf_counter() - t0

    t0 = time.perf_counter()
    p_nb_full = nb.predict_proba(X_va)
    t_nb_inf = time.perf_counter() - t0
    results.append(evaluate_predictions("06_Bernoulli_Naive_Bayes_FullInfo", "FULL_EVIDENCE_BINARY", p_nb_full, y_va, t_nb_tr, t_nb_inf, float(X_tr.shape[1])))

    # Compute binary NB log likelihoods from train_fit
    nb_log_p1 = nb.feature_log_prob_  # (K, F)
    nb_log_p0 = np.log(np.clip(1.0 - np.exp(nb_log_p1), 1e-12, 1.0))
    log_prior = nb.class_log_prior_
    feat_freq_order = np.argsort(-np.asarray(X_tr.sum(axis=0)).ravel())

    tok_map = meta["token_to_idx"]
    base_evs = meta["base_evidences"]
    init_tok_va = np.array([tok_map.get(base_evs[i], -1) if i >= 0 else -1 for i in va["init_ev_idx"]], dtype=np.int32)

    for b in (5, 10, 20):
        t0 = time.perf_counter()
        p_rand = simulate_masked_nb_baseline(nb_log_p1, nb_log_p0, log_prior, X_va, init_tok_va, feat_freq_order, b, random_order=True)
        results.append(evaluate_predictions(f"02_Random_Questioning_B{b}", "ADAPTIVE_MASKED", p_rand, y_va, t_nb_tr, time.perf_counter() - t0, float(b)))

        t0 = time.perf_counter()
        p_stat = simulate_masked_nb_baseline(nb_log_p1, nb_log_p0, log_prior, X_va, init_tok_va, feat_freq_order, b, random_order=False)
        results.append(evaluate_predictions(f"03_Static_Freq_Questioning_B{b}", "ADAPTIVE_MASKED", p_stat, y_va, t_nb_tr, time.perf_counter() - t0, float(b)))

    # 4 & 5. Symptom Overlap & IDF Weighted Matching (Full Evidence)
    t0 = time.perf_counter()
    # Disease binary prototypes (feature active >= 5% in disease in train_fit)
    ds_mat = np.zeros((X_tr.shape[1], k), dtype=np.float32)
    for c in range(k):
        mask = (y_tr == c)
        ds_mat[:, c] = np.asarray(X_tr[mask].mean(axis=0)).ravel()
    proto = (ds_mat >= 0.05).astype(np.float32)
    idf = np.log((X_tr.shape[0] + 1.0) / (np.asarray(X_tr.sum(axis=0)).ravel() + 1.0)).astype(np.float32)
    t_ov_tr = time.perf_counter() - t0

    t0 = time.perf_counter()
    scores_ov = X_va @ proto  # (N_val, K)
    scores_ov_lp = scores_ov - np.max(scores_ov, axis=1, keepdims=True)
    p_ov = np.exp(scores_ov_lp)
    p_ov /= np.sum(p_ov, axis=1, keepdims=True)
    results.append(evaluate_predictions("04_Symptom_Overlap_Baseline", "FULL_EVIDENCE_BINARY", p_ov, y_va, t_ov_tr, time.perf_counter() - t0, float(X_tr.shape[1])))

    t0 = time.perf_counter()
    weighted_proto = ds_mat * idf[:, None]
    scores_w = X_va @ weighted_proto
    scores_w_lp = scores_w - np.max(scores_w, axis=1, keepdims=True)
    p_w = np.exp(scores_w_lp)
    p_w /= np.sum(p_w, axis=1, keepdims=True)
    results.append(evaluate_predictions("05_Weighted_Symptom_Matching", "FULL_EVIDENCE_BINARY", p_w, y_va, t_ov_tr, time.perf_counter() - t0, float(X_tr.shape[1])))

    # 7, 8, 9. Discriminative Full-Evidence ML Baselines (with demographics)
    X_tr_full = make_full_features(tr, age_mean, age_std)
    X_va_full = make_full_features(va, age_mean, age_std)

    # Decision Tree
    t0 = time.perf_counter()
    dt = DecisionTreeClassifier(max_depth=24, min_samples_leaf=20, random_state=42)
    dt.fit(X_tr_full, y_tr)
    t_dt = time.perf_counter() - t0
    t0 = time.perf_counter()
    p_dt = dt.predict_proba(X_va_full)
    results.append(evaluate_predictions("07_DecisionTree_FullInfo", "FULL_EVIDENCE_ML", p_dt, y_va, t_dt, time.perf_counter() - t0, float(X_tr.shape[1])))

    # Random Forest (bounded trees/depth so memory & CPU stay disciplined on 923k rows)
    t0 = time.perf_counter()
    rf = RandomForestClassifier(n_estimators=20, max_depth=24, min_samples_leaf=10, n_jobs=14, random_state=42)
    rf.fit(X_tr_full, y_tr)
    t_rf = time.perf_counter() - t0
    t0 = time.perf_counter()
    p_rf = rf.predict_proba(X_va_full)
    results.append(evaluate_predictions("08_RandomForest_FullInfo", "FULL_EVIDENCE_ML", p_rf, y_va, t_rf, time.perf_counter() - t0, float(X_tr.shape[1])))

    # LightGBM Gradient Boosting
    t0 = time.perf_counter()
    lgbm = lgb.LGBMClassifier(
        objective="multiclass",
        num_class=k,
        n_estimators=80,
        learning_rate=0.1,
        num_leaves=31,
        n_jobs=14,
        random_state=42,
        verbose=-1,
    )
    lgbm.fit(X_tr_full, y_tr)
    t_lgb = time.perf_counter() - t0
    t0 = time.perf_counter()
    p_lgb = lgbm.predict_proba(X_va_full)
    results.append(evaluate_predictions("09_LightGBM_FullInfo", "FULL_EVIDENCE_ML", p_lgb, y_va, t_lgb, time.perf_counter() - t0, float(X_tr.shape[1])))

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
        print(f"{r['model']:38s} | mode={r['evaluation_mode']:20s} | top1={r['top1_accuracy']:.4f} | top3={r['top3_accuracy']:.4f} | f1={r['macro_f1']:.4f} | nll={r['nll']:.4f} | ece={r['ece_15bins']:.4f}")


if __name__ == "__main__":
    main()
