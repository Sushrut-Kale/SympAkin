"""Stage 18: Exhaustive V5.0-A Data Quality, Referential Integrity & License Isolation Validator (Section 48)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd

from ml.knowledge_engineering.disease_registry import TARGET_ELIGIBLE_CLASSES
from ml.knowledge_engineering.relationship_normalizer import VALID_RELATIONSHIP_TYPES


def run_v5_0_a_quality_validation(out_dir: Path) -> dict[str, Any]:
    """Verify uniqueness, referential integrity, concept filtering, numerical ranges & zero quarantine leakage."""
    can_dis = pd.read_parquet(out_dir / "canonical_diseases" / "canonical_disease_registry.parquet")
    can_sym = pd.read_parquet(out_dir / "canonical_symptoms" / "canonical_symptom_registry.parquet")
    rel_df = pd.read_parquet(out_dir / "relationships" / "disease_symptom_relationships.parquet")
    quant_df = pd.read_parquet(out_dir / "quantitative_evidence" / "quantitative_medical_evidence.parquet")
    elig_df = pd.read_parquet(out_dir / "eligibility" / "disease_statistical_eligibility.parquet")
    cov_df = pd.read_parquet(out_dir / "eligibility" / "disease_coverage_registry.parquet")
    unres_cov = pd.read_parquet(out_dir / "eligibility" / "unrestricted" / "disease_coverage_registry.parquet")
    unres_rel = pd.read_parquet(out_dir / "relationships" / "unrestricted" / "disease_symptom_relationships.parquet")
    splits_df = pd.read_parquet(out_dir / "splits" / "patient_split_assignments.parquet")

    checks: dict[str, dict[str, Any]] = {}

    # 1. Unique primary IDs
    checks["unique_canonical_disease_ids"] = {"passed": bool(can_dis["canonical_disease_id"].is_unique), "count": len(can_dis)}
    checks["unique_canonical_symptom_ids"] = {"passed": bool(can_sym["canonical_symptom_id"].is_unique), "count": len(can_sym)}

    # 2. Referential integrity across mapped relationship endpoints & cohorts
    valid_dids = set(can_dis["canonical_disease_id"])
    valid_sids = set(can_sym["canonical_symptom_id"])
    mapped_d = set(rel_df["canonical_disease_id"].dropna())
    mapped_s = set(rel_df["canonical_symptom_id"].dropna())
    checks["relationship_disease_ref_integrity"] = {"passed": mapped_d.issubset(valid_dids), "orphan_count": len(mapped_d - valid_dids)}
    checks["relationship_symptom_ref_integrity"] = {"passed": mapped_s.issubset(valid_sids), "orphan_count": len(mapped_s - valid_sids)}

    # 3. Non-disease concepts excluded from patient-level / quantitative / association reasoning targets
    elig_targets = elig_df[elig_df["eligibility_tier"].isin(["TIER_A1", "TIER_A2", "TIER_B"])]
    non_dis_leaks = int((~elig_targets["disease_concept_class"].isin(TARGET_ELIGIBLE_CLASSES)).sum())
    checks["non_disease_targets_excluded"] = {"passed": non_dis_leaks == 0, "leaks": non_dis_leaks}

    # 4. Relationship types strictly from Section 17 ontology
    bad_rtypes = set(rel_df["relationship_type"].unique()) - VALID_RELATIONSHIP_TYPES
    checks["valid_relationship_semantics"] = {"passed": len(bad_rtypes) == 0, "unexpected": sorted(list(bad_rtypes))}

    # 5. Numerical probability & frequency bounds in [0.0, 1.0] where present
    bad_probs = 0
    for col in ("probability_symptom_given_disease", "frequency_lower_bound", "frequency_upper_bound"):
        s = quant_df[col].dropna()
        bad_probs += int(((s < 0.0) | (s > 1.0)).sum())
    checks["valid_probability_and_bound_ranges"] = {"passed": bad_probs == 0, "out_of_range": bad_probs}

    # 6. Zero quarantine or research_only leakage into unrestricted exports
    quar_in_clean = int((rel_df["license_profile"] == "unverified_quarantine").sum()) + int((can_dis["license_profile"] == "unverified_quarantine").sum())
    res_in_unres = int((unres_cov["license_profile"] != "unrestricted").sum()) + int((unres_rel["license_profile"] != "unrestricted").sum())
    checks["quarantine_and_license_isolation"] = {"passed": quar_in_clean == 0 and res_in_unres == 0, "quarantine_leaks": quar_in_clean, "research_leaks_in_unrestricted": res_in_unres}

    # 7. Cohort consistency (Cohort 0 == 49 DDXPlus pathologies & patient split non-empty)
    c0 = pd.read_parquet(out_dir / "cohorts" / "cohort_0_baseline.parquet")
    checks["cohort_0_baseline_49"] = {"passed": len(c0) == 49, "count": len(c0)}
    checks["patient_split_unique_ids"] = {"passed": bool(splits_df["record_id"].is_unique), "count": len(splits_df)}

    all_passed = all(v["passed"] for v in checks.values())
    return {
        "all_quality_checks_passed": all_passed,
        "checks": checks,
    }
