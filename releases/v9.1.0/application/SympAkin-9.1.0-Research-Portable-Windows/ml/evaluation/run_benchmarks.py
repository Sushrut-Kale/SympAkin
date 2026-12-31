"""Phase 14 Scientific Benchmarking: Adaptive Policies, Robustness, Ablation, and Final Locked Test."""

from __future__ import annotations

import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np

ROOT = Path(r"S:\SympAkin")
BENCH_OUT = ROOT / "benchmarks" / "results"
sys.path.insert(0, str(ROOT))

from backend.app.inference.math_engine import (  # noqa: E402
    EPS,
    apply_temperature_scaling_log_probs,
    binary_evidence_log_likelihood,
    shannon_entropy_bits,
)
from backend.app.questioning.eig_policy import (  # noqa: E402
    evaluate_stopping_criteria,
    filter_eligible_evidences,
    select_next_question_eig,
)
from ml.baselines.evaluate_baselines import (  # noqa: E402
    compute_ece,
    multiclass_brier_nll,
    multiclass_classification_metrics,
    topk_acc,
)
from ml.model_registry.registry import load_verified_bayesian_artifact  # noqa: E402
from ml.preprocessing.ddxplus_builder import build_split_arrays  # noqa: E402
from ml.preprocessing.leakage_prevention import LockedSplitGuard, PatientSimulatorView  # noqa: E402


def compute_mrr(probs: np.ndarray, y_true: np.ndarray) -> float:
    order = np.argsort(-probs, axis=1)
    n = len(y_true)
    rr = np.zeros(n, dtype=np.float64)
    for i in range(n):
        pos = np.where(order[i] == y_true[i])[0][0]
        rr[i] = 1.0 / float(pos + 1)
    return float(np.mean(rr))


def bootstrap_ci_acc(correct: np.ndarray, n_boot: int = 300, seed: int = 42) -> tuple[float, float]:
    rng = np.random.default_rng(seed)
    n = len(correct)
    vals = []
    for _ in range(n_boot):
        idx = rng.integers(0, n, size=n)
        vals.append(float(np.mean(correct[idx])))
    return float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5))


def simulate_adaptive_strategy(
    strategy: str,
    budget: int,
    split_d: dict[str, Any],
    arrays: dict[str, np.ndarray],
    meta: dict[str, Any],
    sample_indices: np.ndarray,
    use_priors: bool = True,
    use_negatives: bool = True,
    use_demographics: bool = True,
    use_calibration: bool = True,
    noise_flip_rate: float = 0.0,
    unknown_rate: float = 0.0,
    early_stop: bool = False,
    seed: int = 42,
) -> dict[str, Any]:
    """Air-gapped adaptive consultation simulation over PatientSimulatorView -> DisclosedState."""
    rng = np.random.default_rng(seed)
    diseases = meta["diseases"]
    k = len(diseases)
    base_evs = meta["base_evidences"]
    base_to_idx = meta["base_evidence_to_idx"]
    ev_q = meta["evidence_questions"]
    binary_eids = [e for e in base_evs if ev_q[e].get("data_type") == "B"]
    binary_idx_arr = np.array([base_to_idx[e] for e in binary_eids], dtype=np.int32)

    X_sub = split_d["X"][sample_indices].toarray()
    y_sub = split_d["y"][sample_indices]
    ages = split_d["age"][sample_indices]
    sex_ms = split_d["sex_m"][sample_indices]
    init_idxs = split_d["init_ev_idx"][sample_indices]
    pats = split_d["patient_ids"][sample_indices]

    vocab = meta["vocab_tokens"]
    tok_parent = np.array([base_to_idx[t.split("@", 1)[0]] for t in vocab], dtype=np.int32)
    tok_to_idx = meta["token_to_idx"]

    p_base = arrays["p_base_given_d"]  # (n_base, K)
    p_tok = arrays["p_tok_given_d"]
    log_prior = arrays["log_prior"] if use_priors else np.zeros(k, dtype=np.float64)
    p_sex = arrays["p_sex_m_given_d"]
    p_age = arrays["p_age_b_given_d"]
    age_edges = arrays["age_edges"]
    temp = float(arrays["temperature"][0]) if use_calibration else 1.0

    # Static frequency order computed ONLY from p_base * prior (training fit stats, zero validate info!)
    marg_freq = p_base @ arrays["prior_probs"]
    static_order = [base_evs[i] for i in np.argsort(-marg_freq)]

    n = len(sample_indices)
    probs_out = np.empty((n, k), dtype=np.float64)
    q_counts = np.zeros(n, dtype=np.int32)
    abstained_flags = np.zeros(n, dtype=bool)

    for i in range(n):
        # Build ground-truth hidden evidence dict for PatientSimulatorView ONLY
        active_cols = np.where(X_sub[i] > 0)[0]
        hidden_ev = {}
        for ci in active_cols:
            tok = vocab[ci]
            if "@" in tok:
                be, val = tok.split("@", 1)
                hidden_ev[be] = val
            else:
                hidden_ev[tok] = True

        init_eid = base_evs[int(init_idxs[i])] if int(init_idxs[i]) >= 0 else binary_eids[0]
        sim = PatientSimulatorView(
            patient_id=str(pats[i]),
            age=float(ages[i]),
            sex="M" if sex_ms[i] == 1 else "F",
            initial_evidence=init_eid,
            hidden_evidences=hidden_ev,
            hidden_diagnosis=diseases[int(y_sub[i])]["disease_id"],
        )

        # Engine starts STRICTLY from DisclosedState (never calls verify_ground_truth_for_evaluator!)
        state = sim.initial_disclosed_state()
        lp = log_prior.copy()
        if use_demographics:
            lp += np.log(np.clip(p_sex if state.sex == "M" else (1.0 - p_sex), EPS, 1.0 - EPS))
            ab = int(np.searchsorted(age_edges[1:-1], float(state.age or 39.7), side="right"))
            lp += np.log(np.clip(p_age[ab, :], EPS, 1.0 - EPS))

        # Apply initial presenting complaint likelihood
        for eid0, val0 in state.observed_answers.items():
            if isinstance(val0, str) and f"{eid0}@{val0}" in tok_to_idx:
                ti = tok_to_idx[f"{eid0}@{val0}"]
                lp += np.log(np.clip(p_tok[ti, :], EPS, 1.0 - EPS))
            elif eid0 in base_to_idx:
                lp += binary_evidence_log_likelihood(p_base[base_to_idx[eid0], :], "PRESENT")

        probs = apply_temperature_scaling_log_probs(lp, temp)
        asked_n = 0

        for step in range(budget):
            eligible = filter_eligible_evidences(base_evs, ev_q, state.observed_answers, state.age, state.sex)
            if not eligible:
                break

            if strategy == "eig_hybrid":
                qscore = select_next_question_eig(probs, eligible, base_to_idx, p_base, ev_q)
                chosen_eid = qscore.evidence_id if qscore else None
                best_eig = qscore.expected_information_gain if qscore else None
            elif strategy == "static_freq":
                chosen_eid = next((e for e in static_order if e in eligible), None)
                best_eig = 1.0
            elif strategy == "random":
                chosen_eid = str(rng.choice(eligible))
                best_eig = 1.0
            else:
                raise ValueError(f"Unknown strategy {strategy}")

            if chosen_eid is None:
                break

            if early_stop and strategy == "eig_hybrid":
                dec = evaluate_stopping_criteria(probs, asked_n, budget, best_eig)
                if dec.should_stop:
                    abstained_flags[i] = dec.abstain
                    break

            # Query ONLY the single selected question from PatientSimulatorView
            raw_ans = sim.answer_question(chosen_eid, default_binary=False)
            if unknown_rate > 0.0 and rng.random() < unknown_rate:
                pst = "UNKNOWN"
                ans_val = None
            else:
                is_pos = raw_ans is True or isinstance(raw_ans, str)
                if noise_flip_rate > 0.0 and rng.random() < noise_flip_rate:
                    is_pos = not is_pos
                pst = "PRESENT" if is_pos else "ABSENT"
                ans_val = raw_ans if (isinstance(raw_ans, str) and is_pos) else None

            state = state.copy_with_answer(chosen_eid, ans_val if ans_val is not None else is_pos)
            asked_n += 1

            if pst == "ABSENT" and not use_negatives:
                continue
            if pst == "PRESENT" and ans_val is not None and f"{chosen_eid}@{ans_val}" in tok_to_idx:
                ti = tok_to_idx[f"{chosen_eid}@{ans_val}"]
                lp += np.log(np.clip(p_tok[ti, :], EPS, 1.0 - EPS))
            elif chosen_eid in base_to_idx:
                lp += binary_evidence_log_likelihood(p_base[base_to_idx[chosen_eid], :], pst)

            probs = apply_temperature_scaling_log_probs(lp, temp)

        probs_out[i] = probs
        q_counts[i] = asked_n
        if early_stop:
            dec = evaluate_stopping_criteria(probs, asked_n, budget, None)
            abstained_flags[i] = dec.abstain

    preds = np.argmax(probs_out, axis=1)
    acc, bal_acc, _, _, mf1 = multiclass_classification_metrics(y_sub, preds, k)
    nll, brier = multiclass_brier_nll(probs_out, y_sub)
    ece = compute_ece(probs_out, y_sub)
    ci_lo, ci_hi = bootstrap_ci_acc((preds == y_sub).astype(np.float64))

    accepted = ~abstained_flags
    sel_risk = float(np.mean(preds[accepted] != y_sub[accepted])) if np.any(accepted) else 0.0

    return {
        "strategy": strategy,
        "budget": budget,
        "n_patients": int(n),
        "top1_accuracy": round(acc, 5),
        "top1_bootstrap_95ci": [round(ci_lo, 5), round(ci_hi, 5)],
        "top3_accuracy": round(topk_acc(probs_out, y_sub, 3), 5),
        "top5_accuracy": round(topk_acc(probs_out, y_sub, 5), 5),
        "balanced_accuracy": round(bal_acc, 5),
        "macro_f1": round(mf1, 5),
        "mrr": round(compute_mrr(probs_out, y_sub), 5),
        "mean_questions_asked": round(float(np.mean(q_counts)), 2),
        "median_questions_asked": round(float(np.median(q_counts)), 2),
        "abstention_rate": round(float(np.mean(abstained_flags)), 5),
        "selective_risk": round(sel_risk, 5),
        "nll": round(nll, 5),
        "brier_score": round(brier, 5),
        "ece_15bins": round(ece, 5),
    }


def main() -> None:
    BENCH_OUT.mkdir(parents=True, exist_ok=True)
    meta = json.loads((ROOT / "artifacts" / "cache" / "ddxplus_prepared" / "ddxplus_metadata.json").read_text(encoding="utf-8"))
    arrays, manifest = load_verified_bayesian_artifact(
        ROOT / "artifacts" / "models" / "ddxplus_bayesian_eig_v3",
        expected_dataset_version="V2_FROZEN_2026_12_24",
    )

    # 1. Development evaluation on `validate` (test strictly LOCKED!)
    dev_guard = LockedSplitGuard(allow_locked_test=False)
    va = build_split_arrays("validate", dev_guard, "validate", meta=meta)
    rng = np.random.default_rng(42)
    val_idx = np.sort(rng.choice(len(va["y"]), size=1500, replace=False))

    print("=== Phase 14.1: Strategy Comparison across Question Budgets (validate, N=1500) ===")
    budget_curves = []
    for strat in ("random", "static_freq", "eig_hybrid"):
        for b in (1, 3, 5, 10, 15, 20, 30):
            res = simulate_adaptive_strategy(strat, b, va, arrays, meta, val_idx)
            budget_curves.append(res)
            print(f"  {strat:12s} | B={b:2d} | top1={res['top1_accuracy']:.4f} | top3={res['top3_accuracy']:.4f} | mrr={res['mrr']:.4f} | ece={res['ece_15bins']:.4f}")

    # Also evaluate early-stopping adaptive EIG at B=20
    eig_early = simulate_adaptive_strategy("eig_hybrid", 20, va, arrays, meta, val_idx, early_stop=True)
    print("  eig_early_stop(max=20):", eig_early)

    print("=== Phase 14.2: Robustness Evaluation (validate, N=1500, B=15) ===")
    robustness = [
        {"condition": "clean_baseline_B15", **simulate_adaptive_strategy("eig_hybrid", 15, va, arrays, meta, val_idx)},
        {"condition": "noisy_answers_10pct", **simulate_adaptive_strategy("eig_hybrid", 15, va, arrays, meta, val_idx, noise_flip_rate=0.10)},
        {"condition": "noisy_answers_20pct", **simulate_adaptive_strategy("eig_hybrid", 15, va, arrays, meta, val_idx, noise_flip_rate=0.20)},
        {"condition": "unknown_answers_25pct", **simulate_adaptive_strategy("eig_hybrid", 15, va, arrays, meta, val_idx, unknown_rate=0.25)},
        {"condition": "unknown_answers_50pct", **simulate_adaptive_strategy("eig_hybrid", 15, va, arrays, meta, val_idx, unknown_rate=0.50)},
    ]
    # Demographic slices
    for lbl, mask in [
        ("pediatric_age_lt_18", va["age"][val_idx] < 18),
        ("adult_18_64", (va["age"][val_idx] >= 18) & (va["age"][val_idx] < 65)),
        ("elderly_65_plus", va["age"][val_idx] >= 65),
    ]:
        sub_i = val_idx[mask]
        if len(sub_i) >= 30:
            robustness.append({"condition": f"demographic_{lbl}", **simulate_adaptive_strategy("eig_hybrid", 15, va, arrays, meta, sub_i)})

    print("=== Phase 14.3: Ablation Study (validate, N=1500, B=15) ===")
    ablations = [
        {"ablation": "full_system", **simulate_adaptive_strategy("eig_hybrid", 15, va, arrays, meta, val_idx)},
        {"ablation": "no_disease_priors", **simulate_adaptive_strategy("eig_hybrid", 15, va, arrays, meta, val_idx, use_priors=False)},
        {"ablation": "no_negative_evidence", **simulate_adaptive_strategy("eig_hybrid", 15, va, arrays, meta, val_idx, use_negatives=False)},
        {"ablation": "no_demographics", **simulate_adaptive_strategy("eig_hybrid", 15, va, arrays, meta, val_idx, use_demographics=False)},
        {"ablation": "no_calibration_T1", **simulate_adaptive_strategy("eig_hybrid", 15, va, arrays, meta, val_idx, use_calibration=False)},
    ]

    dev_out = {
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "model_version": manifest["model_version"],
        "split": "validate",
        "budget_curves": budget_curves,
        "eig_early_stopping_b20": eig_early,
        "robustness": robustness,
        "ablations": ablations,
    }
    (BENCH_OUT / "phase14_benchmark_results.json").write_text(json.dumps(dev_out, indent=2), encoding="utf-8")

    # 4. FINAL LOCKED TEST EVALUATION (Section 47 - executed ONCE after model & policy freeze!)
    print("=== Phase 14.4: Executing FINAL LOCKED TEST Evaluation (`test`, N=134,529 full-info + N=2000 adaptive) ===")
    locked_guard = LockedSplitGuard(allow_locked_test=True)
    te = build_split_arrays("test", locked_guard, "final_locked_evaluation", meta=meta)

    # Full-info score on all 134,529 locked test records
    log_p1 = np.log(arrays["p_tok_given_d"])
    log_p0 = np.log(1.0 - arrays["p_tok_given_d"])
    log_diff = log_p1 - log_p0
    lp_te = (te["X"] @ log_diff) + (arrays["log_prior"] + np.sum(log_p0, axis=0))[None, :]
    sm_te = te["sex_m"].astype(np.float64)[:, None]
    lp_te += sm_te * np.log(arrays["p_sex_m_given_d"])[None, :] + (1.0 - sm_te) * np.log(1.0 - arrays["p_sex_m_given_d"])[None, :]
    ab_te = np.searchsorted(arrays["age_edges"][1:-1], te["age"], side="right")
    lp_te += np.log(arrays["p_age_b_given_d"][ab_te, :])

    temp = float(arrays["temperature"][0])
    z = lp_te / temp
    z -= np.max(z, axis=1, keepdims=True)
    p_te_full = np.exp(z)
    p_te_full /= np.sum(p_te_full, axis=1, keepdims=True)

    y_te = te["y"]
    preds_te = np.argmax(p_te_full, axis=1)
    k = len(meta["diseases"])
    acc, bal_acc, mp, mr, mf1 = multiclass_classification_metrics(y_te, preds_te, k)
    nll, brier = multiclass_brier_nll(p_te_full, y_te)
    full_test_metrics = {
        "n_patients": int(len(y_te)),
        "top1_accuracy": round(acc, 5),
        "top3_accuracy": round(topk_acc(p_te_full, y_te, 3), 5),
        "top5_accuracy": round(topk_acc(p_te_full, y_te, 5), 5),
        "balanced_accuracy": round(bal_acc, 5),
        "macro_f1": round(mf1, 5),
        "nll": round(nll, 5),
        "brier_score": round(brier, 5),
        "ece_15bins": round(compute_ece(p_te_full, y_te), 5),
    }

    rng_te = np.random.default_rng(2026)
    te_idx = np.sort(rng_te.choice(len(y_te), size=2000, replace=False))
    adaptive_test = [
        simulate_adaptive_strategy("eig_hybrid", b, te, arrays, meta, te_idx, early_stop=(b == 20), seed=2026)
        for b in (5, 10, 15, 20)
    ]

    locked_out = {
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "model_id": manifest["model_id"],
        "model_version": manifest["model_version"],
        "dataset_snapshot_version": manifest["training_dataset_version"],
        "locked_split": "ddxplus_test (134,529 official test patients — evaluated ONCE after freeze)",
        "full_information_metrics": full_test_metrics,
        "adaptive_eig_metrics": adaptive_test,
    }
    (BENCH_OUT / "locked_test_results.json").write_text(json.dumps(locked_out, indent=2), encoding="utf-8")
    print("LOCKED TEST FULL-INFO:", full_test_metrics)
    for row in adaptive_test:
        print("LOCKED TEST ADAPTIVE:", row)


if __name__ == "__main__":
    main()
