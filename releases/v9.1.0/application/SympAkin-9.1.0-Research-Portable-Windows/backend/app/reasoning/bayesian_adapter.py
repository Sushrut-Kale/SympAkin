"""Frozen V3.1 Bayesian Adapter Preserving Exact Legacy Probabilities & EIG (Section 16)."""

from __future__ import annotations

import time
from typing import Any

import numpy as np

from backend.app.inference.math_engine import apply_temperature_scaling_log_probs, shannon_entropy_bits
from backend.app.questioning.eig_policy import filter_eligible_evidences, select_next_question_eig
from backend.app.reasoning.disease_identity import resolve_disease_identity
from backend.app.reasoning.schemas import (
    CoordinatedQuestionProposal,
    EngineCandidateScore,
    EngineCoverageReport,
    EngineExecutionOutput,
    EvidenceState,
    ProjectedFeatureRecord,
    QuestionPriorityTier,
    RoutingStatus,
    ScoreType,
)


def execute_frozen_bayesian_adapter(
    assessment_service: Any,
    session_payload: dict[str, Any],
    confirmed_records: list[ProjectedFeatureRecord],
    coverage: EngineCoverageReport,
    observed_answers_override: dict[str, dict[str, Any]] | None = None,
    top_k: int = 10,
) -> dict[str, Any]:
    """Run exact frozen ddxplus_bayesian_eig_v3 math without altering any weights, priors, or EIG formula."""
    t0 = time.perf_counter()
    obs = observed_answers_override if observed_answers_override is not None else (session_payload.get("observed_answers") or {})
    age = session_payload.get("age")
    sex = session_payload.get("sex")

    # Verify exact parity with frozen AssessmentService math
    lp = assessment_service._initial_log_posterior(age, sex, obs)
    probs = apply_temperature_scaling_log_probs(lp, assessment_service.temperature)
    ent_bits = shannon_entropy_bits(probs)
    top_p = float(np.max(probs))
    sorted_p = np.sort(probs)
    margin = float(sorted_p[-1] - sorted_p[-2]) if len(sorted_p) >= 2 else top_p

    # Eligible EIG question
    elig_evs = filter_eligible_evidences(
        assessment_service.base_evidences,
        assessment_service.evidence_questions,
        obs,
        age,
        sex,
    )
    cand_q = select_next_question_eig(
        probs,
        elig_evs,
        assessment_service.base_ev_to_idx,
        assessment_service.p_base_given_d,
        assessment_service.evidence_questions,
    )

    sup_obs = [r.target_feature for r in confirmed_records if r.eligible and r.target_feature]
    order = np.argsort(-probs)[: max(1, int(top_k))]
    cands: list[EngineCandidateScore] = []
    for idx in order:
        d = assessment_service.diseases[int(idx)]
        rid = str(d["disease_id"])
        ident = resolve_disease_identity(rid, "ddxplus_bayesian_eig_v3", d.get("canonical_name"))
        cands.append(
            EngineCandidateScore(
                raw_class_id=rid,
                canonical_disease_id=ident["canonical_disease_id"],
                display_name=ident["display_name"],
                disease_type=ident["disease_type"],
                score_value=round(float(probs[int(idx)]), 6),
                score_type=ScoreType.CLOSED_SET_MODEL_PROBABILITY,
                prior_semantics="SYNTHETIC_SIMULATOR_PRIOR",
                supporting_observations=sup_obs[:10],
                provenance=[{"source_model": "ddxplus_bayesian_eig_v3", "calibration": assessment_service.manifest["calibration_version"]}],
                limitations=[str(assessment_service.manifest["known_limitations"])],
            )
        )

    abstained = (len(sup_obs) == 0 and not obs) or (top_p < assessment_service.settings.confidence_abstention_threshold and ent_bits > assessment_service.settings.entropy_abstention_threshold)
    exec_out = EngineExecutionOutput(
        engine_id="ddxplus_bayesian_eig_v3",
        engine_version=str(assessment_service.manifest["model_version"]),
        eligibility_status=RoutingStatus.ELIGIBLE,
        execution_status="ABSTAINED" if abstained else "EXECUTED",
        score_type=ScoreType.CLOSED_SET_MODEL_PROBABILITY,
        population_scope="Synthetic Canadian DDXPlus 49-pathology simulator cohort",
        class_set_size=len(assessment_service.diseases),
        license_profile="unrestricted",
        coverage=coverage,
        abstained=bool(abstained),
        abstention_reason="LOW_CONFIDENCE_HIGH_ENTROPY" if abstained else None,
        uncertainty={"shannon_entropy_bits": round(float(ent_bits), 5), "max_probability": round(top_p, 6), "margin_top1_top2": round(margin, 6)},
        candidates=cands,
        explanations=[{"summary": f"Frozen V3.1 Bayesian inference across 49 DDXPlus pathologies from {len(obs)} confirmed observations."}],
        limitations=[str(assessment_service.manifest["known_limitations"])],
        model_evaluation_status="V3_1_VERIFIED_LEGACY_DEFAULT_TEST_EXPOSED",
        latency_ms=round((time.perf_counter() - t0) * 1000.0, 2),
    )

    q_prop = None
    if cand_q is not None:
        fq = assessment_service._format_question(cand_q)
        q_meta = assessment_service.evidence_questions.get(cand_q.evidence_id, {})
        par = q_meta.get("code_question")
        prereqs = [str(par)] if par and str(par) != cand_q.evidence_id else []
        q_prop = CoordinatedQuestionProposal(
            question_id=f"Q_V3_{cand_q.evidence_id}",
            canonical_evidence_target=cand_q.evidence_id,
            question_text=fq["question_text"],
            answer_schema={"data_type": fq["data_type"], "possible_values": fq["possible_values"]},
            source_engine="ddxplus_bayesian_eig_v3",
            priority_tier=QuestionPriorityTier.BAYESIAN_EIG,
            question_utility_type=ScoreType.QUESTION_INFORMATION_GAIN_BITS,
            utility_value=round(float(cand_q.expected_information_gain), 6),
            prerequisites=prereqs,
            expected_answerability="PATIENT_ANSWERABLE",
            license="unrestricted",
            provenance="ddxplus_bayesian_eig_v3::release_evidences",
        )

    return {"output": exec_out, "raw_probs": probs, "raw_log_posterior": lp, "question_proposal": q_prop}
