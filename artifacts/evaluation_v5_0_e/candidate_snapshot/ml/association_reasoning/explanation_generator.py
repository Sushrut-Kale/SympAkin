"""Deterministic Source-Grounded Explanations & Provenance Validator (Sections 34 & 35)."""

from __future__ import annotations

from typing import Any

from ml.association_reasoning.candidate_index import CohortBundle
from ml.association_reasoning.coverage_estimator import get_disease_capabilities, inspect_candidate_coverage
from ml.association_reasoning.schemas import AssociationScoreType, CandidateDiseaseResult, ProvenanceTrace


def _format_freq(e: dict[str, Any]) -> str | None:
    if e.get("probability_symptom_given_disease") is not None and e["probability_symptom_given_disease"] == e["probability_symptom_given_disease"]:
        return f"case_series_ratio={round(float(e['probability_symptom_given_disease']), 4)}"
    if e.get("frequency_lower_bound") is not None and e["frequency_lower_bound"] == e["frequency_lower_bound"]:
        lo = round(float(e["frequency_lower_bound"]), 3)
        hi = round(float(e.get("frequency_upper_bound", lo)), 3)
        return f"interval=[{lo},{hi}]"
    if e.get("frequency_category"):
        return f"qualitative={e['frequency_category']}"
    return None


def build_candidate_explanation(
    bundle: CohortBundle,
    disease_id: str,
    score: float,
    pos_score: float,
    coverage_ratio: float,
    freq_support: float,
    neg_penalty: float,
    conflict_penalty: float,
    conflict_warnings: list[str],
    confirmed_present_ids: list[str],
    confirmed_absent_ids: list[str],
) -> CandidateDiseaseResult:
    """Construct a deterministic, fully source-traced candidate result with explicit non-diagnostic limitations."""
    meta = bundle.disease_meta[disease_id]
    cov_info = inspect_candidate_coverage(bundle, disease_id, confirmed_present_ids, confirmed_absent_ids)

    traces: list[ProvenanceTrace] = []
    for e in cov_info["matched_edges"]:
        traces.append(ProvenanceTrace(
            relationship_id=str(e["relationship_id"]),
            source_dataset_id=str(e["source_dataset_id"]),
            source_record_id=str(e.get("source_record_id") or e["relationship_id"]),
            relationship_type=str(e["relationship_type"]),
            evidence_origin=str(e["evidence_origin"]),
            license_profile=str(e["license_profile"]),
            lineage_group=str(e.get("independent_upstream_family") or e.get("lineage_group") or "UNKNOWN"),
            frequency_info=_format_freq(e),
        ))

    lims = [
        "Association score reflects weighted knowledge-graph/literature/interval matching, NOT clinical disease probability.",
        "Not clinically validated; does not replace physician judgment or emergency triage.",
    ]
    if meta.get("eligibility_tier") == "TIER_A2":
        lims.append("Quantitative frequency intervals/estimates only; lacks labeled patient-level training cohort.")
    elif meta.get("eligibility_tier") == "TIER_B":
        lims.append("Qualitative/KG association support only; no calibrated numerical frequencies available.")

    if not cov_info["matched_edges"] and (confirmed_present_ids or confirmed_absent_ids):
        lims.append("Zero direct matched edges found for confirmed inputs.")

    return CandidateDiseaseResult(
        canonical_disease_id=disease_id,
        preferred_name=str(meta["disease_name"]),
        clinical_category=str(meta.get("clinical_category") or "Other / Unclassified"),
        eligibility_tier=str(meta["eligibility_tier"]),
        reasoning_capabilities=get_disease_capabilities(meta),
        score_type=AssociationScoreType.ASSOCIATION_RELEVANCE_SCORE,
        association_score=round(float(score), 6),
        positive_relevance_score=round(float(pos_score), 6),
        evidence_coverage_ratio=round(float(coverage_ratio), 4),
        independent_lineages_supporting=int(cov_info["independent_lineages_supporting"]),
        frequency_support_score=round(float(freq_support), 4),
        negative_exclusion_penalty=round(float(neg_penalty), 6),
        conflict_penalty=round(float(conflict_penalty), 6),
        matched_present_evidence=cov_info["matched_present"],
        unmatched_present_evidence=cov_info["unmatched_present"],
        contradictory_excluded_evidence=cov_info["contradictory_excluded"],
        unknown_relationship_evidence=cov_info["unknown_relationship"],
        conflict_warnings=list(conflict_warnings),
        source_provenance_traces=traces,
        limitations=lims,
    )


def validate_explanation_provenance(result: CandidateDiseaseResult) -> dict[str, Any]:
    """Verify every matched/contradictory observation in an explanation traces cleanly to source provenance."""
    traced_ok = True
    missing_fields = 0
    for tr in result.source_provenance_traces:
        if not (tr.relationship_id and tr.source_dataset_id and tr.relationship_type and tr.evidence_origin and tr.license_profile):
            traced_ok = False
            missing_fields += 1
    expected_trace_floor = len(result.matched_present_evidence) + len(result.contradictory_excluded_evidence)
    if expected_trace_floor > 0 and len(result.source_provenance_traces) == 0:
        traced_ok = False
    return {"valid": traced_ok, "trace_count": len(result.source_provenance_traces), "missing_fields": missing_fields}
