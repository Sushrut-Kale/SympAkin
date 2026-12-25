"""Phase 8 Explainability: Computes exact log-odds evidence contributions for candidate differentials."""

from __future__ import annotations

from typing import Any

import numpy as np

from backend.app.inference.math_engine import (
    EPS,
    binary_evidence_log_likelihood,
    shannon_entropy_bits,
)


def build_assessment_explanation(
    posterior_probs: np.ndarray,
    diseases: list[dict[str, Any]],
    observed_answers: dict[str, dict[str, Any]],
    base_ev_to_idx: dict[str, int],
    p_base_given_d: np.ndarray,
    prior_probs: np.ndarray,
    evidence_meta: dict[str, dict[str, Any]],
    question_history: list[dict[str, Any]],
    stopping_reason: str | None,
    safety_result: dict[str, Any],
    top_n: int = 5,
    source_dataset_license: str = "CC BY 4.0 (DDXPlus)",
) -> dict[str, Any]:
    """Produce structured explanation strictly reflecting actual engine log-likelihood deltas."""
    ranked_idx = np.argsort(-posterior_probs)[:top_n]
    top_idx = int(ranked_idx[0])
    entropy_bits = shannon_entropy_bits(posterior_probs)

    supporting_evidence: list[dict[str, Any]] = []
    contradictory_evidence: list[dict[str, Any]] = []
    unknown_evidence: list[dict[str, Any]] = []

    for eid, ans_obj in observed_answers.items():
        pst = str(ans_obj.get("presence_status", "UNKNOWN")).upper()
        qtxt = str((evidence_meta.get(eid) or {}).get("question_en") or eid)
        if pst in ("UNKNOWN", "UNCERTAIN", "NOT_ASKED", "NOT_APPLICABLE"):
            unknown_evidence.append(
                {
                    "evidence_id": eid,
                    "question": qtxt,
                    "presence_status": pst,
                    "log_lr_delta": 0.0,
                }
            )
            continue

        b_idx = base_ev_to_idx.get(eid)
        if b_idx is None:
            continue

        ll_vec = binary_evidence_log_likelihood(p_base_given_d[b_idx, :], pst)
        # Log-likelihood ratio of top candidate vs prior-weighted alternative mean likelihood
        ll_top = float(ll_vec[top_idx])
        alt_mask = np.ones_like(prior_probs, dtype=bool)
        alt_mask[top_idx] = False
        alt_w = prior_probs[alt_mask] / np.sum(prior_probs[alt_mask])
        ll_alt = float(np.sum(alt_w * ll_vec[alt_mask]))
        llr = ll_top - ll_alt

        item = {
            "evidence_id": eid,
            "question": qtxt,
            "presence_status": pst,
            "value": ans_obj.get("value"),
            "top_disease_log_lr_vs_rest": round(llr, 4),
        }
        if llr >= 0.0:
            supporting_evidence.append(item)
        else:
            contradictory_evidence.append(item)

    supporting_evidence.sort(key=lambda x: -x["top_disease_log_lr_vs_rest"])
    contradictory_evidence.sort(key=lambda x: x["top_disease_log_lr_vs_rest"])

    candidates = []
    for rank, idx in enumerate(ranked_idx, start=1):
        d = diseases[int(idx)]
        candidates.append(
            {
                "rank": rank,
                "disease_id": d["disease_id"],
                "canonical_name": d["canonical_name"],
                "calibrated_benchmark_score": round(float(posterior_probs[int(idx)]), 6),
                "score_semantics": "CALIBRATED_BENCHMARK_POSTERIOR_NOT_CLINICAL_PROBABILITY",
            }
        )

    return {
        "top_candidates": candidates,
        "supporting_evidence": supporting_evidence,
        "contradictory_evidence": contradictory_evidence,
        "unknown_or_uncertain_evidence": unknown_evidence,
        "question_selection_trace": question_history,
        "uncertainty": {
            "shannon_entropy_bits": round(entropy_bits, 4),
            "top_score": round(float(posterior_probs[top_idx]), 6),
        },
        "stopping_or_abstention_reason": stopping_reason or "IN_PROGRESS",
        "safety_screen": safety_result,
        "source_references": [source_dataset_license],
        "model_limitations": [
            "Research decision-support prototype only; not clinically validated.",
            "DDXPlus probabilities reflect Canadian synthetic pathology simulator priors and conditional-independence Bayesian updates with temperature scaling.",
            "Absent/Unknown observations strictly distinguish explicit denials from unasked/unknown answers.",
        ],
    }
