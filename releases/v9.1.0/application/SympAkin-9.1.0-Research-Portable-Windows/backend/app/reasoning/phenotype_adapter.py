"""Phenopacket Positive-Only Conditional Phenotype Adapter (Section 20)."""

from __future__ import annotations

import time
from typing import Any

from backend.app.reasoning.artifact_loader import BoundedRuntimeArtifactManager
from backend.app.reasoning.disease_identity import resolve_disease_identity
from backend.app.reasoning.schemas import (
    CanonicalEvidenceObservation,
    EngineCandidateScore,
    EngineCoverageReport,
    EngineExecutionOutput,
    EvidenceState,
    ProjectedFeatureRecord,
    RoutingStatus,
    ScoreType,
)


def execute_phenotype_adapter(
    loader: BoundedRuntimeArtifactManager,
    confirmed_obs: list[CanonicalEvidenceObservation],
    proj_records: list[ProjectedFeatureRecord],
    coverage: EngineCoverageReport,
    top_k: int = 10,
) -> dict[str, Any]:
    """Match confirmed HPO features against positive-only OMIM conditional frequencies P(HP | OMIM, observed)."""
    t0 = time.perf_counter()
    eng = loader.get_probabilistic_engine("phenopacket_conditional_phenotype_v5c")
    profiles: dict[str, dict[str, Any]] = eng.phenotype_data.get("profiles", {})
    obs_by_id = {obs.observation_id: obs for obs in confirmed_obs}

    pres_hps: set[str] = set()
    abs_hps: set[str] = set()
    for r in proj_records:
        if r.eligible and r.target_feature:
            obs = obs_by_id.get(r.observation_id)
            if obs and obs.evidence_state == EvidenceState.PRESENT:
                pres_hps.add(r.target_feature)
            elif obs and obs.evidence_state == EvidenceState.ABSENT:
                abs_hps.add(r.target_feature)

    if not pres_hps and not abs_hps:
        return {
            "output": EngineExecutionOutput(
                engine_id="phenopacket_conditional_phenotype_v5c",
                engine_version="5.0.0-c",
                eligibility_status=RoutingStatus.INELIGIBLE_FEATURES,
                execution_status="SKIPPED",
                score_type=ScoreType.CONDITIONAL_PHENOTYPE_FREQUENCY,
                population_scope="Published Mendelian rare genetic case reports (40 OMIMs >=50 cases)",
                class_set_size=len(profiles),
                license_profile="unrestricted",
                coverage=coverage,
                abstained=True,
                abstention_reason="NO_PROJECTED_HPO_TERMS",
                limitations=["Positive-only case series: CANNOT compute P(disease | symptoms)."],
                model_evaluation_status="CONDITIONAL_FEATURE_ESTIMATION_ONLY",
                latency_ms=round((time.perf_counter() - t0) * 1000.0, 2),
            ),
            "question_proposal": None,
        }

    scored_rows = []
    for omim_id, prof in profiles.items():
        feat_map = {str(f["hpo_id"]): f for f in prof.get("features", [])}
        matched = [h for h in sorted(pres_hps) if h in feat_map]
        contradicted = [h for h in sorted(abs_hps) if h in feat_map and float(feat_map[h]["cond_prob_present_given_observed"]) >= 0.85]
        missing = [h for h in sorted(pres_hps) if h not in feat_map]
        if not matched:
            continue
        mean_cond = sum(float(feat_map[h]["cond_prob_present_given_observed"]) for h in matched) / max(1, len(pres_hps))
        ident = resolve_disease_identity(omim_id, "phenopacket_conditional_phenotype_v5c")
        scored_rows.append((mean_cond, len(matched), omim_id, ident, prof, matched, contradicted, missing, feat_map))

    scored_rows.sort(key=lambda x: (-x[1], -x[0], x[2]))
    cands: list[EngineCandidateScore] = []
    for mean_cond, _, omim_id, ident, prof, matched, contradicted, missing, feat_map in scored_rows[: max(1, int(top_k))]:
        prov = [
            {
                "hpo_id": h,
                "hpo_name": feat_map[h]["hpo_name"],
                "n_present": feat_map[h]["n_present"],
                "n_observed_denominator": feat_map[h]["n_observed_denominator"],
                "cond_prob_present_given_observed": feat_map[h]["cond_prob_present_given_observed"],
                "wilson_ci95": feat_map[h]["wilson_ci95"],
            }
            for h in matched
        ]
        cands.append(
            EngineCandidateScore(
                raw_class_id=omim_id,
                canonical_disease_id=ident["canonical_disease_id"],
                display_name=ident["display_name"],
                disease_type=ident["disease_type"],
                score_value=round(float(mean_cond), 4),
                score_type=ScoreType.CONDITIONAL_PHENOTYPE_FREQUENCY,
                prior_semantics="CASE_SERIES_ASCERTAINMENT_NOT_PRIOR",
                supporting_observations=matched,
                contradicting_observations=contradicted,
                missing_information=missing,
                provenance=prov,
                limitations=[
                    "Conditional phenotype frequency P(HP | OMIM, observed) from positive-only published case series; NOT disease probability P(d | x).",
                    "Unmentioned HPO terms in case reports are NOT treated as explicit absences.",
                ],
            )
        )

    abstained = len(cands) == 0
    return {
        "output": EngineExecutionOutput(
            engine_id="phenopacket_conditional_phenotype_v5c",
            engine_version="5.0.0-c",
            eligibility_status=RoutingStatus.ELIGIBLE,
            execution_status="ABSTAINED" if abstained else "EXECUTED",
            score_type=ScoreType.CONDITIONAL_PHENOTYPE_FREQUENCY,
            population_scope="Published Mendelian rare genetic case reports (40 OMIMs >=50 cases)",
            class_set_size=len(profiles),
            license_profile="unrestricted",
            coverage=coverage,
            abstained=abstained,
            abstention_reason="NO_MATCHING_OMIM_PHENOTYPE_PROFILES" if abstained else None,
            candidates=cands,
            explanations=[{"summary": f"Matched {len(cands)} positive-only OMIM phenotype profiles using strictly observed denominators + Wilson CIs."}],
            limitations=["Positive-only case series without general controls; never ranked or normalized as disease posterior probabilities."],
            model_evaluation_status="CONDITIONAL_FEATURE_ESTIMATION_ONLY",
            latency_ms=round((time.perf_counter() - t0) * 1000.0, 2),
        ),
        "question_proposal": None,
    }
