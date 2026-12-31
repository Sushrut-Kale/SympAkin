"""Stage 14: Candidate Disease Expansion Cohorts (Section 31)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq


def build_candidate_cohorts(out_dir: Path, cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    """Construct staged Cohort 0..4 without forcing disease targets beyond authentic evidence."""
    elig_df = pd.read_parquet(out_dir / "eligibility" / "disease_statistical_eligibility.parquet")
    cov_df = pd.read_parquet(out_dir / "eligibility" / "disease_coverage_registry.parquet")
    merged = elig_df.merge(
        cov_df[["canonical_disease_id", "evaluation_readiness", "patient_level_model_eligible", "quantitative_evidence_eligible", "association_reasoning_eligible"]],
        on="canonical_disease_id",
        how="left",
    )

    # Cohort 0: Existing 49 DDXPlus baseline pathologies
    c0 = merged[merged["is_ddxplus_baseline"]].copy()
    c0["cohort_id"] = "COHORT_0_DDXPLUS_BASELINE"
    c0["expected_reasoning_method"] = "BAYESIAN_DDXPLUS_CPT_EIG"

    # Candidate expansion pool: all valid targets outside baseline (or sorted by tier + priority score)
    # Specifically distinguish Tier A1/A2 (probabilistic/quantitative) vs Tier B (association-only)!
    rank_tier = {"TIER_A1": 0, "TIER_A2": 1, "TIER_B": 2, "TIER_C": 3, "TIER_D": 4}
    elig_all = merged[merged["eligibility_tier"].isin(["TIER_A1", "TIER_A2", "TIER_B"])].copy()
    elig_all["_trank"] = elig_all["eligibility_tier"].map(rank_tier)
    # Prefer unrestricted before research_only at equal tier, then highest priority score
    elig_all["_lrank"] = elig_all["license_profile"].map({"unrestricted": 0, "research_only": 1}).fillna(2)
    elig_all = elig_all.sort_values(
        ["_trank", "_lrank", "is_ddxplus_baseline", "research_priority_score_not_prob", "canonical_disease_id"],
        ascending=[True, True, False, False, True],
    )

    # Cohort 1 (~100-200): All TIER_A1 + top TIER_A2 unrestricted multi-source/high-symptom candidates up to 200
    c1_pool = elig_all[elig_all["eligibility_tier"].isin(["TIER_A1", "TIER_A2"])].head(200).copy()
    c1_pool["cohort_id"] = "COHORT_1_QUANT_FIRST_EXPANSION"
    c1_pool["expected_reasoning_method"] = c1_pool["eligibility_tier"].map({
        "TIER_A1": "PATIENT_LEVEL_PROBABILISTIC_OR_HYBRID",
        "TIER_A2": "QUANTITATIVE_FREQUENCY_BOUND_SCORING",
    })

    # Cohort 2 (~500): Top 500 eligible TIER_A1 + TIER_A2
    c2_pool = elig_all[elig_all["eligibility_tier"].isin(["TIER_A1", "TIER_A2"])].head(500).copy()
    c2_pool["cohort_id"] = "COHORT_2_QUANT_500"
    c2_pool["expected_reasoning_method"] = c2_pool["eligibility_tier"].map({
        "TIER_A1": "PATIENT_LEVEL_PROBABILISTIC_OR_HYBRID",
        "TIER_A2": "QUANTITATIVE_FREQUENCY_BOUND_SCORING",
    })

    # Cohort 3 (~1000): Top 1000 eligible TIER_A1 + TIER_A2 (or TIER_B if A1+A2 < 1000)
    c3_pool = elig_all.head(1000).copy()
    c3_pool["cohort_id"] = "COHORT_3_HYBRID_1000"
    c3_pool["expected_reasoning_method"] = c3_pool["eligibility_tier"].map({
        "TIER_A1": "PATIENT_LEVEL_PROBABILISTIC_OR_HYBRID",
        "TIER_A2": "QUANTITATIVE_FREQUENCY_BOUND_SCORING",
        "TIER_B": "ASSOCIATION_KG_RANKING",
    })

    # Cohort 4: All remaining eligible diseases (TIER_A1 + TIER_A2 + TIER_B)
    c4_pool = elig_all.copy()
    c4_pool["cohort_id"] = "COHORT_4_ALL_REASONING_ELIGIBLE"
    c4_pool["expected_reasoning_method"] = c4_pool["eligibility_tier"].map({
        "TIER_A1": "PATIENT_LEVEL_PROBABILISTIC_OR_HYBRID",
        "TIER_A2": "QUANTITATIVE_FREQUENCY_BOUND_SCORING",
        "TIER_B": "ASSOCIATION_KG_RANKING",
    })

    drop_cols = ["_trank", "_lrank"]
    for name, df in (
        ("cohort_0_baseline.parquet", c0),
        ("cohort_1_candidates.parquet", c1_pool.drop(columns=drop_cols)),
        ("cohort_2_candidates.parquet", c2_pool.drop(columns=drop_cols)),
        ("cohort_3_candidates.parquet", c3_pool.drop(columns=drop_cols)),
        ("cohort_4_candidates.parquet", c4_pool.drop(columns=drop_cols)),
    ):
        pq.write_table(pa.Table.from_pandas(df, preserve_index=False), out_dir / "cohorts" / name)

    def _summarize(df: pd.DataFrame) -> dict[str, Any]:
        return {
            "count": len(df),
            "tiers": df["eligibility_tier"].value_counts().to_dict(),
            "licenses": df["license_profile"].value_counts().to_dict(),
            "clinical_categories": int(df["clinical_category"].nunique()),
            "with_patient_cases": int((df["usable_patient_cases"] > 0).sum()),
            "with_quantitative_evidence": int((df["quantitative_relationships"] > 0).sum()),
        }

    return {
        "cohort_0": _summarize(c0),
        "cohort_1": _summarize(c1_pool),
        "cohort_2": _summarize(c2_pool),
        "cohort_3": _summarize(c3_pool),
        "cohort_4": _summarize(c4_pool),
        "recommended_first_expansion_cohort": "COHORT_1_QUANT_FIRST_EXPANSION (for V5.0-B quantitative/association ranking; strictly separate from V3.1 49-pathology patient-level Bayesian CPT model)",
    }
