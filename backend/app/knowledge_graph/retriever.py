"""Phase 7: Hybrid Candidate Retrieval & Knowledge Graph Context (Read-Only DuckDB over Parquet)."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

import duckdb

from backend.app.core.exceptions import RepositoryUnavailableError

ROOT = Path(r"S:\SympAkin")
DATA_REPO = ROOT / "medical_data_repository"
CORE_DIR = DATA_REPO / "05_integrated" / "research_ready_core"


class KnowledgeGraphRetriever:
    """Lazy, parameterized, license-bounded medical KG & association retrieval."""

    def __init__(self, allowed_tiers: tuple[str, ...] = ("unrestricted", "research_only")) -> None:
        self.allowed_tiers = allowed_tiers
        self._elig_p = (CORE_DIR / "disease_research_eligibility.parquet").as_posix()
        self._rel_p = (CORE_DIR / "disease_symptom_relations.parquet").as_posix()
        self._risk_p = (CORE_DIR / "risk_factors.parquet").as_posix()
        self._triage_p = (CORE_DIR / "triage_evidence.parquet").as_posix()

    @lru_cache(maxsize=256)
    def get_disease_profile(self, disease_id: str) -> dict[str, Any] | None:
        """Retrieve Tier A/B/C/D eligibility metadata, risk factors, and triage annotations via read-only DuckDB."""
        con = None
        try:
            con = duckdb.connect()
            row = con.execute(
                f"""
                SELECT disease_id, canonical_name, number_of_associated_symptoms,
                       number_of_independent_sources, number_of_conditional_symptom_probabilities,
                       number_of_frequency_bands, licensing_eligibility, research_tier, clinical_evidence_limitations
                FROM read_parquet('{self._elig_p}')
                WHERE disease_id = ?
                LIMIT 1
                """,
                [disease_id],
            ).fetchone()
            if not row:
                return None
            if row[6] not in self.allowed_tiers:
                return None

            risks = con.execute(
                f"""
                SELECT DISTINCT risk_factor_name, risk_factor_type, source_dataset_id
                FROM read_parquet('{self._risk_p}')
                WHERE disease_id = ?
                LIMIT 8
                """,
                [disease_id],
            ).fetchall()

            triages = con.execute(
                f"""
                SELECT DISTINCT original_triage_label, standardized_triage_label, source_dataset_id
                FROM read_parquet('{self._triage_p}')
                WHERE disease_id = ?
                LIMIT 5
                """,
                [disease_id],
            ).fetchall()

            return {
                "disease_id": str(row[0]),
                "canonical_name": str(row[1]),
                "associated_symptoms": int(row[2]),
                "independent_sources": int(row[3]),
                "conditional_probabilities": int(row[4]),
                "frequency_bands": int(row[5]),
                "licensing_eligibility": str(row[6]),
                "research_tier": str(row[7]),
                "limitations": str(row[8]),
                "risk_factors": [
                    {"name": r[0], "type": r[1], "source": r[2]} for r in risks
                ],
                "triage_evidence": [
                    {"original_label": t[0], "standardized_label": t[1], "source": t[2]} for t in triages
                ],
            }
        except (duckdb.Error, OSError) as exc:
            raise RepositoryUnavailableError(f"Knowledge graph Parquet query failed: {type(exc).__name__}") from exc
        finally:
            if con is not None:
                con.close()

    def retrieve_tier_b_associations(self, symptom_terms: list[str], limit: int = 10) -> list[dict[str, Any]]:
        """Association-only BM25/overlap style ranking restricted strictly to Tier A/B permitted diseases.

        Explicitly returns association match counts (NEVER disguised as calibrated clinical probabilities).
        """
        cleaned = [t.strip().lower() for t in symptom_terms if t and t.strip()]
        if not cleaned:
            return []

        con = None
        try:
            con = duckdb.connect()
            sym_path = (CORE_DIR / "symptoms.parquet").as_posix()
            # Parameterized OR match for candidate symptoms -> aggregate across Tier A/B diseases
            like_clauses = " OR ".join("lower(s.canonical_name) LIKE '%' || ? || '%'" for _ in cleaned)
            query = f"""
                WITH matched_syms AS (
                    SELECT DISTINCT symptom_id FROM read_parquet('{sym_path}') s
                    WHERE {like_clauses}
                    LIMIT 250
                )
                SELECT e.disease_id, e.canonical_name, e.research_tier,
                       COUNT(DISTINCT r.symptom_id) AS matched_symptom_count,
                       LIST(DISTINCT r.source_dataset_id)[:5] AS sources
                FROM read_parquet('{self._rel_p}') r
                JOIN matched_syms ms ON r.symptom_id = ms.symptom_id
                JOIN read_parquet('{self._elig_p}') e ON r.disease_id = e.disease_id
                WHERE e.research_tier IN ('TIER A', 'TIER B')
                  AND r.symptom_presence_status = 'PRESENT'
                GROUP BY 1, 2, 3
                ORDER BY matched_symptom_count DESC, e.disease_id ASC
                LIMIT ?
            """
            rows = con.execute(query, cleaned + [limit]).fetchall()
            return [
                {
                    "disease_id": str(r[0]),
                    "canonical_name": str(r[1]),
                    "research_tier": str(r[2]),
                    "matched_symptom_count": int(r[3]),
                    "score_type": "ASSOCIATION_OVERLAP_COUNT_NOT_PROBABILITY",
                    "sources": [str(s) for s in (r[4] or [])],
                }
                for r in rows
            ]
        except (duckdb.Error, OSError) as exc:
            raise RepositoryUnavailableError(f"Knowledge graph association query failed: {type(exc).__name__}") from exc
        finally:
            if con is not None:
                con.close()
