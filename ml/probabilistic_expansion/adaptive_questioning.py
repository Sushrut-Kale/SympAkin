"""Stage 18: Hidden-Answer Isolated Experimental Adaptive Questioning & EIG Benchmark (Sections 37, 38)."""

from __future__ import annotations

from typing import Any

import numpy as np
from scipy import sparse

from backend.app.inference.math_engine import shannon_entropy_bits as shannon_entropy
from ml.probabilistic_expansion.bayesian_model import stable_log_posterior
from ml.probabilistic_expansion.categorical_model import MixedParentGatedDDXPlusNB


def select_next_question_mixed_eig(
    model: MixedParentGatedDDXPlusNB,
    posterior: np.ndarray,
    asked_bases: set[str],
    active_bases: set[str],
    absent_bases: set[str],
    strategy: str = "mixed_parent_nb_eig",
    rng: np.random.Generator | None = None,
) -> dict[str, Any] | None:
    """Select next eligible binary/parent-satisfied evidence using strict posterior-marginalized EIG (or baseline)."""
    h_curr = float(shannon_entropy(posterior))
    eligible_idx: list[int] = []
    for bi, eid in enumerate(model.base_evidences):
        if eid in asked_bases:
            continue
        par = model.parent_map.get(eid)
        if par:
            if par in absent_bases or par not in active_bases:
                continue
        eligible_idx.append(bi)

    if not eligible_idx:
        return None

    if strategy == "random":
        pick = int((rng or np.random.default_rng(42)).choice(eligible_idx))
        return {"evidence_id": model.base_evidences[pick], "score": 0.0, "score_type": "RANDOM_BASELINE"}

    if strategy == "static":
        pick = min(eligible_idx)
        return {"evidence_id": model.base_evidences[pick], "score": float(len(model.base_evidences) - pick), "score_type": "STATIC_ORDER"}

    best_bi = eligible_idx[0]
    best_score = -1.0
    for bi in eligible_idx:
        p_s_d = model.p_base[bi]
        p_yes = float(np.clip(np.dot(posterior, p_s_d), 1e-6, 1.0 - 1e-6))
        post_y = posterior * p_s_d
        post_y /= max(1e-12, float(np.sum(post_y)))
        post_n = posterior * (1.0 - p_s_d)
        post_n /= max(1e-12, float(np.sum(post_n)))
        eig = max(0.0, h_curr - (p_yes * float(shannon_entropy(post_y)) + (1.0 - p_yes) * float(shannon_entropy(post_n))))
        if strategy == "coverage_aware":
            # Mildly encourage questions not yet covered across high-mass hypotheses
            score = eig * (1.0 + 0.1 * float(np.sum(posterior > 0.05)))
        else:
            score = eig
        if score > best_score:
            best_score = score
            best_bi = bi

    return {
        "evidence_id": model.base_evidences[best_bi],
        "score": round(float(best_score), 6),
        "score_type": "EXPECTED_INFORMATION_GAIN_BITS_OR_NATS",
    }


def benchmark_adaptive_questioning_isolated(
    model: MixedParentGatedDDXPlusNB,
    X_val: sparse.csr_matrix,
    y_val: np.ndarray,
    age_val: np.ndarray,
    sex_m_val: np.ndarray,
    init_ev_val: np.ndarray,
    budgets: list[int] = (1, 3, 5, 10, 15, 20),
    n_cases: int = 200,
    v3_model_dir: str = "S:/SympAkin/artifacts/models/ddxplus_bayesian_eig_v3",
) -> dict[str, Any]:
    """Simulate sequential questioning on DDXPlus validate cases with strict hidden-evidence isolation."""
    import json
    from pathlib import Path

    # Map sparse validation rows back to base evidence presence sets (strictly hidden from engine until asked!)
    n_tok = len(model.vocab_tokens)
    tok_parent = np.array([model.base_to_idx[t.split("@", 1)[0]] for t in model.vocab_tokens], dtype=np.int32)
    proj = np.zeros((n_tok, len(model.base_evidences)), dtype=np.uint8)
    proj[np.arange(n_tok), tok_parent] = 1
    X_base_sub = ((X_val[:n_cases] @ sparse.csr_matrix(proj)) > 0).toarray()

    # Load frozen V3.1 model weights ONLY in read-only memory for reference EIG trajectory comparison!
    v3_p = Path(v3_model_dir)
    with np.load(v3_p / "model_weights.npz", allow_pickle=False) as d3:
        v3_log_prior = d3["log_prior"]
        v3_p_base = d3["p_base_given_d"]
        v3_T = float(d3["temperature"][0])

    rng = np.random.default_rng(42)
    strategies = ("random", "static", "frozen_v3_1_eig", "mixed_parent_nb_eig", "coverage_aware")
    results: dict[str, Any] = {}
    max_b = max(budgets)

    for strat in strategies:
        per_budget_hits1 = {b: [] for b in budgets}
        per_budget_hits3 = {b: [] for b in budgets}
        per_budget_ent = {b: [] for b in budgets}
        for i in range(min(n_cases, X_val.shape[0])):
            y_true = int(y_val[i])
            hidden_present = {model.base_evidences[bi] for bi in np.where(X_base_sub[i])[0]}
            init_bi = int(init_ev_val[i]) if int(init_ev_val[i]) >= 0 else 0
            init_eid = model.base_evidences[init_bi]
            obs: dict[str, str] = {init_eid: "PRESENT" if init_eid in hidden_present else "ABSENT"}
            asked = {init_eid}
            active = {init_eid} if obs[init_eid] == "PRESENT" else set()
            absent = {init_eid} if obs[init_eid] == "ABSENT" else set()

            if strat == "frozen_v3_1_eig":
                lp = v3_log_prior.copy()
                p_mat = v3_p_base
                bi0 = init_bi
                lp += np.log(np.clip(p_mat[bi0] if obs[init_eid] == "PRESENT" else 1.0 - p_mat[bi0], 1e-9, 1.0))

            for step in range(1, max_b + 1):
                if strat == "frozen_v3_1_eig":
                    post = stable_log_posterior(lp, temperature=v3_T)
                    hc = float(shannon_entropy(post))
                    best_bi, best_g = None, -1.0
                    for bi, eid in enumerate(model.base_evidences):
                        if eid in asked:
                            continue
                        py = float(np.clip(np.dot(post, p_mat[bi]), 1e-6, 1.0 - 1e-6))
                        p1 = post * p_mat[bi]
                        p1 /= max(1e-12, float(np.sum(p1)))
                        p0 = post * (1.0 - p_mat[bi])
                        p0 /= max(1e-12, float(np.sum(p0)))
                        g = hc - (py * float(shannon_entropy(p1)) + (1.0 - py) * float(shannon_entropy(p0)))
                        if g > best_g:
                            best_g, best_bi = g, bi
                    if best_bi is not None:
                        eid_q = model.base_evidences[best_bi]
                        asked.add(eid_q)
                        ans = "PRESENT" if eid_q in hidden_present else "ABSENT"
                        lp += np.log(np.clip(p_mat[best_bi] if ans == "PRESENT" else 1.0 - p_mat[best_bi], 1e-9, 1.0))
                    post = stable_log_posterior(lp, temperature=v3_T)
                else:
                    lp_curr = model.predict_log_scores_observed(obs, age=float(age_val[i]), sex_m=int(sex_m_val[i]))
                    post_curr = stable_log_posterior(lp_curr)
                    nxt = select_next_question_mixed_eig(model, post_curr, asked, active, absent, strategy=strat, rng=rng)
                    if nxt:
                        eid_q = nxt["evidence_id"]
                        asked.add(eid_q)
                        ans = "PRESENT" if eid_q in hidden_present else "ABSENT"
                        obs[eid_q] = ans
                        (active if ans == "PRESENT" else absent).add(eid_q)
                    post = stable_log_posterior(model.predict_log_scores_observed(obs, age=float(age_val[i]), sex_m=int(sex_m_val[i])))

                if step in budgets:
                    top3 = np.argsort(-post)[:3]
                    per_budget_hits1[step].append(1 if int(top3[0]) == y_true else 0)
                    per_budget_hits3[step].append(1 if y_true in top3 else 0)
                    per_budget_ent[step].append(float(shannon_entropy(post)))

        results[strat] = {
            f"q_{b}": {
                "top1": round(float(np.mean(per_budget_hits1[b])), 4),
                "top3": round(float(np.mean(per_budget_hits3[b])), 4),
                "mean_entropy": round(float(np.mean(per_budget_ent[b])), 4),
            }
            for b in budgets
        }
    return results
