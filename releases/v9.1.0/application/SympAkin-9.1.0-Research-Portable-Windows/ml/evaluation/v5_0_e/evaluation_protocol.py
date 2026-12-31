"""Stage 7: Preregistered Frozen Independent & Regression Evaluation Protocol (Sections 10, 45)."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any


def build_preregistered_protocol(cfg: dict[str, Any]) -> dict[str, Any]:
    """Preregister evaluation questions, splits, baselines, metrics, CIs, stopping rules & invariants before execution."""
    st = cfg["statistical_protocol"]
    return {
        "protocol_id": "SYMPAKIN_V5_0_E_PREREGISTERED_PROTOCOL",
        "evaluation_candidate_id": cfg["evaluation_candidate_id"],
        "preregistered_utc": datetime.now(timezone.utc).isoformat(),
        "research_questions": [
            "RQ1: Does frozen V3.1 Bayesian inference reproduce historical parity inside integrated V5.0-D backend (<=1e-6 prob diff, <=1e-4 entropy diff)?",
            "RQ2: Does adaptive EIG outperform random & static baselines across [1,3,5,10,15,20,30] question budgets without leaking hidden evidence?",
            "RQ3: Do association reasoning, evidence projection, routing, score isolation, confirmation security, and safety hold across stress/challenge suites?",
            "RQ4: Are critical engineering defects or unresolved clinical/human review blockers present prior to V6.0 frontend development?",
        ],
        "dataset_policy": {
            "ddxplus_locked_test": "PRESERVED_HISTORICAL_ONLY_NOT_REOPENED_FOR_TUNING",
            "ddxplus_validate_132448": "DEVELOPMENT_BENCHMARK_5000_SAMPLE_AND_500_ADAPTIVE",
            "nhamcs_namcs_validation": "DEVELOPMENT_EXPOSED_V5_0_C_VALIDATION_AND_ERROR_ANALYSIS",
            "scin_evaluation_500": "ISOLATED_OPEN_SET_OUT_OF_SCOPE_CHALLENGE",
            "agentclinic_and_open_xddx_eval": "ISOLATED_OPEN_SET_CLINICAL_VIGNETTE_CHALLENGE",
            "human_patient_language_eval": "BLOCKED_0_OF_750_HUMAN_REVIEWED",
            "prospective_clinical_eval": "BLOCKED_NO_CLINICAL_TRIAL_DATA",
        },
        "inclusion_exclusion": {
            "included_licenses": ["unrestricted", "research_only"],
            "excluded_licenses": ["unverified_quarantine"],
            "missing_data_policy": "Preserve UNKNOWN/UNCERTAIN/NOT_ASKED distinct from ABSENT; abstain when coverage==0.",
        },
        "metrics": [
            "top1_accuracy", "top3_accuracy", "top5_accuracy", "macro_precision", "macro_recall",
            "macro_f1", "mrr", "ndcg", "nll", "brier", "ece_15bins", "selective_accuracy",
            "abstention_rate", "precision_at_k", "evidence_projection_accuracy", "latency_p50_p95_p99",
        ],
        "baselines": [
            "random_questioning", "static_frequency_questioning", "frozen_v3_1_eig",
            "parent_gated_v5c_eig", "integrated_question_coordinator", "association_only_heuristic",
            "dataset_prior_only", "jaccard", "cosine", "bm25", "weighted_association", "conflict_aware_association",
        ],
        "statistical_methods": {
            "bootstrap_resampling": "patient_or_conversation_group_bootstrap_only",
            "bootstrap_iterations": int(st["bootstrap_iterations"]),
            "confidence_level": float(st["confidence_level"]),
            "proportion_ci": "wilson_95",
            "paired_test": "exact_mcnemar_or_paired_bootstrap_delta",
        },
        "mandatory_invariants": [
            "zero_unauthorized_evidence_commits",
            "zero_unconfirmed_posterior_updates",
            "zero_incompatible_score_fusion",
            "zero_unauthorized_research_mode_activation",
            "zero_cross_session_leakage",
            "zero_unsafe_automatic_partial_to_exact_mappings",
            "zero_unverified_quarantine_usage",
            "zero_external_inference_api_calls",
            "zero_fabricated_medical_relationships",
            "zero_missed_mandatory_safety_regressions",
        ],
        "failure_and_stopping_rules": {
            "stop_on_critical_safety_defect": True,
            "stop_on_leakage_or_license_breach": True,
            "sustained_max_rss_mb": float(st["sustained_workload_max_rss_mb"]),
        },
    }
