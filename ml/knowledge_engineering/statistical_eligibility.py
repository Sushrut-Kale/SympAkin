"""Stages 11 & 32: Statistical Disease Eligibility, Evidence Quality Framework & Coverage Registry (Sections 24-26, 32-33)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq


def compute_eligibility_and_coverage(
    out_dir: Path,
    cfg: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Compute disease-level eligibility tiers (A1/A2/B/C/D), sensitivity thresholds, and open-set metadata."""
    can_dis = pd.read_parquet(out_dir / "canonical_diseases" / "canonical_disease_registry.parquet")
    rel_df = pd.read_parquet(
        out_dir / "relationships" / "disease_symptom_relationships.parquet",
        columns=["canonical_disease_id", "canonical_symptom_id", "evidence_polarity", "source_dataset_id", "lineage_group", "license_profile", "estimate_type"],
    )
    quant_df = pd.read_parquet(
        out_dir / "quantitative_evidence" / "quantitative_medical_evidence.parquet",
        columns=["canonical_disease_id", "canonical_symptom_id", "qualified_estimate_category", "source_dataset_id"],
    )
    pat_df = pd.read_parquet(out_dir / "patient_cases" / "disease_patient_case_summary.parquet")

    # Pre-aggregate relationship stats per canonical_disease_id
    rel_valid = rel_df[rel_df["canonical_disease_id"].notna()].copy()
    rel_agg = rel_valid.groupby("canonical_disease_id").agg(
        total_relations=("canonical_symptom_id", "count"),
        unique_symptoms=("canonical_symptom_id", "nunique"),
        source_count=("source_dataset_id", "nunique"),
        independent_lineage_count=("lineage_group", "nunique"),
        kb_excluded_count=("evidence_polarity", lambda s: int((s == "ABSENT").sum())),
    ).to_dict("index")

    # Quantitative counts per disease
    quant_agg = quant_df[quant_df["canonical_disease_id"].notna()].groupby("canonical_disease_id").agg(
        quantitative_relations=("canonical_symptom_id", "count"),
        exact_ratio_count=("qualified_estimate_category", lambda s: int((s == "EMPIRICAL_CASE_SERIES_RATIO").sum())),
    ).to_dict("index")

    # Patient stats per disease
    pat_agg = pat_df.set_index("canonical_disease_id").to_dict("index") if len(pat_df) else {}

    # Check question mappings if already created, else initialize 0 (updated once question_mapper finishes)
    q_cov_map: dict[str, int] = {}
    q_map_path = out_dir / "question_mappings" / "question_evidence_mappings.parquet"
    if q_map_path.exists():
        qm = pd.read_parquet(q_map_path, columns=["canonical_disease_id"])
        q_cov_map = qm["canonical_disease_id"].value_counts().to_dict()

    thresholds = list((cfg or {}).get("sensitivity_case_thresholds", [50, 100, 250, 500, 1000]))
    sens_counts = {str(th): 0 for th in thresholds}

    elig_rows: list[dict[str, Any]] = []
    cov_rows: list[dict[str, Any]] = []

    for rec in can_dis.to_dict("records"):
        cdid = rec["canonical_disease_id"]
        is_target = bool(rec["is_valid_disease_target"])
        is_ddx = bool(rec["is_ddxplus_baseline"])
        rstats = rel_agg.get(cdid, {})
        qstats = quant_agg.get(cdid, {})
        pstats = pat_agg.get(cdid, {})

        u_cases = int(pstats.get("usable_cases_with_evidence", 0))
        u_pats = int(pstats.get("unique_patients_with_evidence", 0))
        syn_cases = int(pstats.get("synthetic_cases", 0))
        real_cases = int(pstats.get("real_clinical_cases", 0))
        cur_cases = int(pstats.get("curated_report_cases", 0))
        neg_obs = int(pstats.get("explicit_negative_obs", 0))
        demo_cases = int(pstats.get("demographic_cases", 0))

        u_syms = int(rstats.get("unique_symptoms", 0))
        tot_rels = int(rstats.get("total_relations", 0))
        src_cnt = int(rstats.get("source_count", rec["source_count"]))
        lin_cnt = int(rstats.get("independent_lineage_count", 1))
        kb_excl = int(rstats.get("kb_excluded_count", 0))
        q_rels = int(qstats.get("quantitative_relations", 0))

        if is_target:
            for th in thresholds:
                if u_cases >= th:
                    sens_counts[str(th)] += 1

        # Explicit Revised Tier Assignment (Section 25)
        excl_reasons: list[str] = []
        if not is_target:
            excl_reasons.append(f"NON_DISEASE_CONCEPT_CLASS:{rec['disease_concept_class']}")
        if u_cases < 100:
            excl_reasons.append("INSUFFICIENT_PATIENT_CASES_LT_100" if u_cases > 0 else "NO_LABELED_PATIENT_CASES")
        if u_syms < 3 and q_rels < 3:
            excl_reasons.append("LT_3_SYMPTOM_OR_QUANT_RELATIONS")

        if is_target and u_cases >= 100 and u_pats >= 50 and (u_syms >= 3 or is_ddx):
            tier = "TIER_A1"
            eval_ready = "DDXPLUS_TEST_EXPOSED_HOLD_FRESH_SPLIT" if is_ddx else "HOLDOUT_SPLIT_FEASIBLE"
        elif is_target and q_rels >= 3:
            tier = "TIER_A2"
            eval_ready = "QUANTITATIVE_CONSISTENCY_OR_VIGNETTE_ONLY"
        elif is_target and u_syms >= 3:
            tier = "TIER_B"
            eval_ready = "ASSOCIATION_RETRIEVAL_EVAL_ONLY"
        elif u_syms >= 1 or rec["mapping_status"] == "VERIFIED_ONTOLOGY_ANCHOR" or not is_target:
            tier = "TIER_C"
            eval_ready = "TERMINOLOGY_KG_CONTEXT_ONLY"
        else:
            tier = "TIER_D"
            eval_ready = "NO_EVALUATION_AVAILABLE"

        # Transparent Composite Prioritization Score (documented weights — NEVER a clinical probability!)
        # 0.35*patient_support + 0.30*quant_support + 0.20*symptom_breadth + 0.15*independent_corroboration
        p_comp = min(1.0, u_cases / 1000.0)
        q_comp = min(1.0, q_rels / 15.0)
        s_comp = min(1.0, u_syms / 15.0)
        i_comp = min(1.0, lin_cnt / 3.0)
        qual_score = round(0.35 * p_comp + 0.30 * q_comp + 0.20 * s_comp + 0.15 * i_comp, 4)

        elig_rows.append({
            "canonical_disease_id": cdid,
            "preferred_name": rec["preferred_name"],
            "clinical_category": rec["clinical_category"],
            "disease_concept_class": rec["disease_concept_class"],
            "is_valid_disease_target": is_target,
            "is_ddxplus_baseline": is_ddx,
            "usable_patient_cases": u_cases,
            "unique_patients": u_pats,
            "synthetic_cases": syn_cases,
            "real_clinical_cases": real_cases,
            "curated_cases": cur_cases,
            "explicit_negative_observations": neg_obs,
            "demographic_cases": demo_cases,
            "unique_symptoms": u_syms,
            "total_relationships": tot_rels,
            "quantitative_relationships": q_rels,
            "kb_excluded_relationships": kb_excl,
            "source_count": src_cnt,
            "independent_lineage_count": lin_cnt,
            "research_priority_score_not_prob": qual_score,
            "license_profile": rec["license_profile"],
            "eligibility_tier": tier,
            "clinical_validation_status": "RESEARCH_PROTOTYPE_UNVALIDATED",
            "exclusion_reasons": "|".join(excl_reasons) if excl_reasons else "ELIGIBLE",
        })

        cov_rows.append({
            "canonical_disease_id": cdid,
            "disease_name": rec["preferred_name"],
            "clinical_category": rec["clinical_category"],
            "existing_ddxplus_support": is_ddx,
            "patient_level_model_eligible": tier == "TIER_A1",
            "quantitative_evidence_eligible": tier in ("TIER_A1", "TIER_A2"),
            "association_reasoning_eligible": tier in ("TIER_A1", "TIER_A2", "TIER_B"),
            "knowledge_graph_eligible": tier in ("TIER_A1", "TIER_A2", "TIER_B", "TIER_C"),
            "available_patient_case_count": u_cases,
            "explicit_negative_evidence_count": neg_obs + kb_excl,
            "unique_symptom_count": u_syms,
            "quantitative_relationship_count": q_rels,
            "source_count": src_cnt,
            "independent_source_lineage_count": lin_cnt,
            "question_coverage": int(q_cov_map.get(cdid, 0)),
            "license_profile": rec["license_profile"],
            "evaluation_readiness": eval_ready,
            "clinical_validation_status": "UNVALIDATED_RESEARCH_ONLY",
            "eligibility_tier": tier,
            "exclusion_reasons": "|".join(excl_reasons) if excl_reasons else "NONE",
        })

    elig_df = pd.DataFrame(elig_rows)
    cov_df = pd.DataFrame(cov_rows)
    pq.write_table(pa.Table.from_pandas(elig_df, preserve_index=False), out_dir / "eligibility" / "disease_statistical_eligibility.parquet")
    pq.write_table(pa.Table.from_pandas(cov_df, preserve_index=False), out_dir / "eligibility" / "disease_coverage_registry.parquet")

    # Separate unrestricted export
    (out_dir / "eligibility" / "unrestricted").mkdir(parents=True, exist_ok=True)
    pq.write_table(pa.Table.from_pandas(cov_df[cov_df["license_profile"] == "unrestricted"], preserve_index=False), out_dir / "eligibility" / "unrestricted" / "disease_coverage_registry.parquet")

    # Open-set outside-49 count
    outside_49_assoc = int(((cov_df["association_reasoning_eligible"]) & (~cov_df["existing_ddxplus_support"])).sum())
    cat_by_tier = elig_df[elig_df["is_valid_disease_target"]].groupby(["clinical_category", "eligibility_tier"]).size().unstack(fill_value=0).to_dict("index")

    return {
        "total_canonical_diseases_profiled": len(elig_df),
        "tier_counts": elig_df["eligibility_tier"].value_counts().to_dict(),
        "tier_counts_unrestricted": elig_df[elig_df["license_profile"] == "unrestricted"]["eligibility_tier"].value_counts().to_dict(),
        "tier_counts_research_only": elig_df[elig_df["license_profile"] == "research_only"]["eligibility_tier"].value_counts().to_dict(),
        "case_threshold_sensitivity": sens_counts,
        "patient_level_eligible_a1": int((elig_df["eligibility_tier"] == "TIER_A1").sum()),
        "quantitative_only_eligible_a2": int((elig_df["eligibility_tier"] == "TIER_A2").sum()),
        "association_only_eligible_b": int((elig_df["eligibility_tier"] == "TIER_B").sum()),
        "kg_only_c": int((elig_df["eligibility_tier"] == "TIER_C").sum()),
        "insufficient_d": int((elig_df["eligibility_tier"] == "TIER_D").sum()),
        "open_set_outside_49_association_diseases": outside_49_assoc,
        "clinical_category_by_tier": cat_by_tier,
    }
