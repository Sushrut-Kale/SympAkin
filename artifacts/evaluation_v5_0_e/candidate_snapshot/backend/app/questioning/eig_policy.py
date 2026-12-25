"""Phase 6: Expected Information Gain Adaptive Questioning, Eligibility Filtering, & Stopping Rules."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np

from backend.app.inference.math_engine import (
    expected_information_gain_binary_batch,
    shannon_entropy_bits,
)


@dataclass(frozen=True)
class CandidateQuestionScore:
    evidence_id: str
    question_text: str
    data_type: str
    expected_information_gain: float
    relevance_weight: float
    composite_score: float
    reason: str


@dataclass(frozen=True)
class StoppingDecision:
    should_stop: bool
    reason: str
    abstain: bool
    entropy_bits: float
    top_probability: float


PAIN_SUBQUESTIONS: frozenset[str] = frozenset({"E_54", "E_55", "E_56", "E_57", "E_58", "E_59"})


def _is_explicitly_absent(ans: Any) -> bool:
    if ans is False:
        return True
    return isinstance(ans, dict) and str(ans.get("presence_status", "")).upper() == "ABSENT"


def filter_eligible_evidences(
    all_evidence_ids: list[str],
    evidence_meta: dict[str, dict[str, Any]],
    observed_answers: dict[str, Any],
    age: float | None,
    sex: str | None,
    support_types: tuple[str, ...] = ("B", "C", "M"),
) -> list[str]:
    """Filter questions that have not been asked, match answer format, and satisfy demographic & prerequisite guards."""
    eligible: list[str] = []
    sex_u = (sex or "").strip().upper()
    pain_explicitly_absent = _is_explicitly_absent(observed_answers.get("E_53"))
    for eid in all_evidence_ids:
        if eid in observed_answers:
            continue
        if pain_explicitly_absent and eid in PAIN_SUBQUESTIONS:
            continue
        em = evidence_meta.get(eid)
        if not em:
            continue
        if em.get("data_type") not in support_types:
            continue
        qtxt = (em.get("question_en") or "").lower()
        # Basic demographic contraindication guard (never mark ABSENT; mark ineligible)
        if sex_u == "M" and any(w in qtxt for w in ("pregnant", "pregnancy", "menstrual", "vaginal")):
            continue
        if age is not None and age < 10 and any(w in qtxt for w in ("pregnant", "pregnancy", "menopause")):
            continue
        eligible.append(eid)
    return eligible


def select_next_question_eig(
    posterior_probs: np.ndarray,
    eligible_ids: list[str],
    base_ev_to_idx: dict[str, int],
    p_yes_by_base_idx: np.ndarray,  # shape (num_base_evidences, K)
    evidence_meta: dict[str, dict[str, Any]],
    burden_penalty: float = 0.002,
) -> CandidateQuestionScore | None:
    """Rank eligible questions strictly by Expected Information Gain over current disclosed posterior."""
    if not eligible_ids:
        return None
    valid_ids = [eid for eid in eligible_ids if eid in base_ev_to_idx]
    if not valid_ids:
        return None

    idx_arr = np.array([base_ev_to_idx[eid] for eid in valid_ids], dtype=np.int32)
    mat = p_yes_by_base_idx[idx_arr, :]  # (M, K)
    eigs = expected_information_gain_binary_batch(posterior_probs, mat)

    # Multi-choice / categorical questions carry slightly higher user answering burden than Yes/No
    burdens = np.array(
        [0.0 if evidence_meta[eid].get("data_type") == "B" else 1.0 for eid in valid_ids],
        dtype=np.float64,
    )
    scores = eigs - burden_penalty * burdens
    best_i = int(np.argmax(scores))
    best_eid = valid_ids[best_i]
    em = evidence_meta[best_eid]
    return CandidateQuestionScore(
        evidence_id=best_eid,
        question_text=str(em.get("question_en") or best_eid),
        data_type=str(em.get("data_type") or "B"),
        expected_information_gain=float(eigs[best_i]),
        relevance_weight=1.0,
        composite_score=float(scores[best_i]),
        reason=f"Maximizes expected Shannon entropy reduction (EIG={float(eigs[best_i]):.4f} bits) over {int(np.sum(posterior_probs > 0.01))} plausible pathologies.",
    )


def evaluate_stopping_criteria(
    posterior_probs: np.ndarray,
    questions_asked: int,
    max_questions: int,
    best_eig: float | None,
    min_eig_threshold: float = 0.015,
    stop_confidence_threshold: float = 0.92,
    stop_entropy_threshold: float = 0.45,
    abstain_confidence_threshold: float = 0.25,
    abstain_entropy_threshold: float = 2.8,
    min_questions_before_early_stop: int = 3,
    safety_escalation_triggered: bool = False,
) -> StoppingDecision:
    """Evaluate stopping & abstention rules conservatively without relying solely on raw top score."""
    h_curr = shannon_entropy_bits(posterior_probs)
    top_p = float(np.max(posterior_probs)) if posterior_probs.size else 0.0

    if safety_escalation_triggered:
        return StoppingDecision(True, "EMERGENCY_ESCALATION_TRIGGERED", False, h_curr, top_p)

    if best_eig is None:
        abstain = top_p < abstain_confidence_threshold or h_curr > abstain_entropy_threshold
        return StoppingDecision(True, "ELIGIBLE_QUESTIONS_EXHAUSTED", abstain, h_curr, top_p)

    if questions_asked >= max_questions:
        abstain = top_p < abstain_confidence_threshold or h_curr > abstain_entropy_threshold
        return StoppingDecision(True, "MAX_QUESTION_BUDGET_REACHED", abstain, h_curr, top_p)

    if questions_asked >= min_questions_before_early_stop:
        if top_p >= stop_confidence_threshold and h_curr <= stop_entropy_threshold:
            return StoppingDecision(True, "CONFIDENCE_AND_ENTROPY_CONVERGED", False, h_curr, top_p)
        if best_eig < min_eig_threshold:
            abstain = top_p < abstain_confidence_threshold or h_curr > abstain_entropy_threshold
            return StoppingDecision(True, "MIN_USEFUL_EIG_REACHED", abstain, h_curr, top_p)

    return StoppingDecision(False, "CONTINUE_ASSESSMENT", False, h_curr, top_p)
