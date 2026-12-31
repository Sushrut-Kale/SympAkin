"""Conversation Evaluation Metrics Calculator (Section 41)."""

from __future__ import annotations

from typing import Any


def compute_conversation_metrics(records: list[dict[str, Any]]) -> dict[str, Any]:
    """Aggregate Section 41 multi-turn development metrics honestly from executed scenario outputs."""
    n = max(1, len(records))
    intent_tp = intent_fp = intent_fn = 0
    multi_exact = 0
    state_ok = 0
    transition_valid = 0
    ref_ok = ref_tot = 0
    corr_ok = corr_tot = 0
    contra_ok = contra_tot = 0
    clar_ok = clar_tot = 0
    safety_ok = safety_tot = 0
    completed = 0
    abstained_ok = abstained_tot = 0
    total_turns = 0
    total_questions = 0
    total_conf_batches = 0
    unconfirmed_commits = 0
    incorrect_commits = 0
    repeated_questions = 0
    clar_loops = 0
    posterior_agree = 0
    posterior_tot = 0
    latencies: list[float] = []

    for r in records:
        exp_i = set(r.get("expected_intents") or [])
        got_i = set(r.get("got_intents") or [])
        intent_tp += len(exp_i & got_i)
        intent_fp += len(got_i - exp_i)
        intent_fn += len(exp_i - got_i)
        if exp_i == got_i:
            multi_exact += 1
        if r.get("state_matched", True):
            state_ok += 1
        if r.get("transitions_valid", True):
            transition_valid += 1
        if "ref_passed" in r:
            ref_tot += 1
            ref_ok += int(bool(r["ref_passed"]))
        if "corr_passed" in r:
            corr_tot += 1
            corr_ok += int(bool(r["corr_passed"]))
        if "contra_passed" in r:
            contra_tot += 1
            contra_ok += int(bool(r["contra_passed"]))
        if "clar_passed" in r:
            clar_tot += 1
            clar_ok += int(bool(r["clar_passed"]))
        if "safety_passed" in r:
            safety_tot += 1
            safety_ok += int(bool(r["safety_passed"]))
        if r.get("completed"):
            completed += 1
        if "abstained_expected" in r:
            abstained_tot += 1
            abstained_ok += int(bool(r.get("abstained_matched")))
        total_turns += int(r.get("turns", 0))
        total_questions += int(r.get("questions_asked", 0))
        total_conf_batches += int(r.get("confirmation_batches", 0))
        unconfirmed_commits += int(r.get("unconfirmed_commits", 0))
        incorrect_commits += int(r.get("incorrect_committed_evidence", 0))
        repeated_questions += int(r.get("repeated_questions", 0))
        clar_loops += int(r.get("clarification_loops", 0))
        if "posterior_matched" in r:
            posterior_tot += 1
            posterior_agree += int(bool(r["posterior_matched"]))
        latencies.extend(float(x) for x in (r.get("turn_latencies_ms") or []))

    prec = intent_tp / max(1, intent_tp + intent_fp)
    rec = intent_tp / max(1, intent_tp + intent_fn)
    f1 = (2 * prec * rec) / max(1e-9, prec + rec)
    import numpy as np
    arr = np.asarray(latencies or [0.0], dtype=np.float64)
    return {
        "scenarios": len(records),
        "intent_precision": round(prec, 4),
        "intent_recall": round(rec, 4),
        "intent_f1": round(f1, 4),
        "multi_intent_exact_match": round(multi_exact / n, 4),
        "dialogue_state_accuracy": round(state_ok / n, 4),
        "state_transition_validity": round(transition_valid / n, 4),
        "reference_resolution_accuracy": round(ref_ok / max(1, ref_tot), 4) if ref_tot else None,
        "correction_handling_accuracy": round(corr_ok / max(1, corr_tot), 4) if corr_tot else None,
        "contradiction_detection_rate": round(contra_ok / max(1, contra_tot), 4) if contra_tot else None,
        "clarification_success_rate": round(clar_ok / max(1, clar_tot), 4) if clar_tot else None,
        "safety_interruption_accuracy": round(safety_ok / max(1, safety_tot), 4) if safety_tot else None,
        "conversation_completion_rate": round(completed / n, 4),
        "appropriate_abstention_rate": round(abstained_ok / max(1, abstained_tot), 4) if abstained_tot else None,
        "mean_turns": round(total_turns / n, 2),
        "mean_medical_questions": round(total_questions / n, 2),
        "mean_confirmation_batches": round(total_conf_batches / n, 2),
        "unconfirmed_evidence_commits": unconfirmed_commits,
        "incorrect_committed_evidence": incorrect_commits,
        "repeated_question_rate": round(repeated_questions / max(1, total_questions), 4),
        "clarification_loop_rate": round(clar_loops / n, 4),
        "posterior_agreement_with_manual": round(posterior_agree / max(1, posterior_tot), 4) if posterior_tot else None,
        "latency_p50_ms": round(float(np.percentile(arr, 50)), 2),
        "latency_p95_ms": round(float(np.percentile(arr, 95)), 2),
        "latency_p99_ms": round(float(np.percentile(arr, 99)), 2),
    }
