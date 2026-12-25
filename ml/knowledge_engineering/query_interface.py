"""Stage 20: Local Read-Only Research Knowledge Base Query Interface (Section 50)."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

from ml.knowledge_engineering.config import connect_bounded_duckdb, load_v5_0_a_config


class ResearchKBQueryEngine:
    """Read-only SQL/Parquet query engine over V5.0-A reasoning exports. Never mutates patient sessions or diagnoses."""

    def __init__(self, output_dir: Path | None = None, license_profile: str = "research_only") -> None:
        cfg = load_v5_0_a_config()
        self.out_dir = output_dir or Path(cfg["output_dir"])
        self.license_profile = license_profile
        self.lic_filter = "license_profile = 'unrestricted'" if license_profile == "unrestricted" else "license_profile IN ('unrestricted', 'research_only')"
        self.kg_db = self.out_dir / "graph_exports" / "medical_reasoning_kg_v5_0_a.duckdb"
        self.cfg = cfg

    def _con(self):
        if self.kg_db.exists():
            return connect_bounded_duckdb(self.cfg, db_path=self.kg_db, read_only=True)
        return connect_bounded_duckdb(self.cfg)

    def _p(self, rel: str) -> str:
        return (self.out_dir / rel).as_posix()

    def eligible_diseases_by_category(self, category: str, limit: int = 50) -> list[dict[str, Any]]:
        con = self._con()
        try:
            q = f"""
                SELECT canonical_disease_id, disease_name, eligibility_tier, available_patient_case_count,
                       unique_symptom_count, quantitative_relationship_count, license_profile
                FROM read_parquet('{self._p("eligibility/disease_coverage_registry.parquet")}')
                WHERE {self.lic_filter}
                  AND LOWER(clinical_category) LIKE LOWER(?)
                  AND eligibility_tier IN ('TIER_A1', 'TIER_A2', 'TIER_B')
                ORDER BY available_patient_case_count DESC, quantitative_relationship_count DESC
                LIMIT ?
            """
            df = con.execute(q, [f"%{category}%", limit]).fetch_df()
            return df.to_dict("records")
        finally:
            con.close()

    def evidence_for_disease(self, disease_id: str) -> dict[str, Any]:
        con = self._con()
        try:
            cov = con.execute(
                f"SELECT * FROM read_parquet('{self._p('eligibility/disease_coverage_registry.parquet')}') WHERE canonical_disease_id = ? AND {self.lic_filter}",
                [disease_id],
            ).fetch_df().to_dict("records")
            rels = con.execute(
                f"""
                SELECT r.relationship_id, r.canonical_symptom_id, s.preferred_name AS symptom_name,
                       r.relationship_type, r.evidence_polarity, r.quantitative_estimate,
                       r.frequency_category, r.source_dataset_id, r.evidence_origin, r.license_profile
                FROM read_parquet('{self._p('relationships/disease_symptom_relationships.parquet')}') r
                LEFT JOIN read_parquet('{self._p('canonical_symptoms/canonical_symptom_registry.parquet')}') s
                  ON r.canonical_symptom_id = s.canonical_symptom_id
                WHERE r.canonical_disease_id = ? AND r.{self.lic_filter}
                ORDER BY r.quantitative_estimate DESC NULLS LAST LIMIT 100
                """,
                [disease_id],
            ).fetch_df().to_dict("records")
            return {"coverage": cov[0] if cov else None, "relationships": rels}
        finally:
            con.close()

    def quantitative_availability(self, limit: int = 50) -> list[dict[str, Any]]:
        con = self._con()
        try:
            df = con.execute(f"""
                SELECT qualified_estimate_category, source_dataset_id, license_profile, COUNT(*) AS relation_count
                FROM read_parquet('{self._p("quantitative_evidence/quantitative_medical_evidence.parquet")}')
                WHERE {self.lic_filter}
                GROUP BY 1, 2, 3 ORDER BY 4 DESC LIMIT ?
            """, [limit]).fetch_df()
            return df.to_dict("records")
        finally:
            con.close()

    def patient_case_counts(self, limit: int = 50) -> list[dict[str, Any]]:
        con = self._con()
        try:
            df = con.execute(f"""
                SELECT canonical_disease_id, disease_name, eligibility_tier, available_patient_case_count,
                       explicit_negative_evidence_count, license_profile
                FROM read_parquet('{self._p("eligibility/disease_coverage_registry.parquet")}')
                WHERE {self.lic_filter} AND available_patient_case_count > 0
                ORDER BY available_patient_case_count DESC LIMIT ?
            """, [limit]).fetch_df()
            return df.to_dict("records")
        finally:
            con.close()

    def unsupported_diseases(self, limit: int = 50) -> list[dict[str, Any]]:
        con = self._con()
        try:
            df = con.execute(f"""
                SELECT canonical_disease_id, disease_name, eligibility_tier, exclusion_reasons, license_profile
                FROM read_parquet('{self._p("eligibility/disease_coverage_registry.parquet")}')
                WHERE {self.lic_filter} AND NOT existing_ddxplus_support
                ORDER BY unique_symptom_count DESC LIMIT ?
            """, [limit]).fetch_df()
            return df.to_dict("records")
        finally:
            con.close()

    def cohort_membership(self, cohort_number: int = 1, limit: int = 50) -> list[dict[str, Any]]:
        files = {
            0: "cohorts/cohort_0_baseline.parquet",
            1: "cohorts/cohort_1_candidates.parquet",
            2: "cohorts/cohort_2_candidates.parquet",
            3: "cohorts/cohort_3_candidates.parquet",
            4: "cohorts/cohort_4_candidates.parquet",
        }
        rel = files.get(cohort_number, "cohorts/cohort_1_candidates.parquet")
        con = self._con()
        try:
            df = con.execute(f"""
                SELECT canonical_disease_id, preferred_name, clinical_category, eligibility_tier,
                       usable_patient_cases, quantitative_relationships, expected_reasoning_method, license_profile
                FROM read_parquet('{self._p(rel)}')
                WHERE {self.lic_filter} LIMIT ?
            """, [limit]).fetch_df()
            return df.to_dict("records")
        finally:
            con.close()

    def question_coverage_summary(self) -> list[dict[str, Any]]:
        con = self._con()
        try:
            df = con.execute(f"""
                SELECT answerability_class, source_dataset, license_profile, COUNT(*) AS question_count
                FROM read_parquet('{self._p("question_mappings/expanded_question_registry.parquet")}')
                WHERE {self.lic_filter}
                GROUP BY 1, 2, 3 ORDER BY 4 DESC
            """).fetch_df()
            return df.to_dict("records")
        finally:
            con.close()

    def source_restrictions(self) -> list[dict[str, Any]]:
        import pandas as pd
        p = Path(self.cfg["docs_dir"]) / "SOURCE_REASONING_REGISTRY.csv"
        if not p.exists():
            return []
        df = pd.read_csv(p, usecols=["dataset_id", "license", "license_profile", "reasoning_suitability", "download_status"])
        return df.to_dict("records")


if __name__ == "__main__":
    eng = ResearchKBQueryEngine()
    print(json.dumps({"cohort_0_count": len(eng.cohort_membership(0, limit=100)), "quant": eng.quantitative_availability(10)}, indent=2))
