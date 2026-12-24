"""Phase 7 & V4.0-D Optimized Hybrid Knowledge Graph Retrieval (Read-Only DuckDB + Thread-Safe Memory Cache)."""

from __future__ import annotations

import threading
from functools import lru_cache
from pathlib import Path
from typing import Any

import duckdb

from backend.app.core.exceptions import RepositoryUnavailableError

ROOT = Path(r"S:\SympAkin")
DATA_REPO = ROOT / "medical_data_repository"
CORE_DIR = DATA_REPO / "05_integrated" / "research_ready_core"


class KnowledgeGraphRetriever:
    """Thread-safe, parameterized, license-bounded medical KG & association retrieval.

    Optimizes V3.1 cold Parquet scans by materializing non-patient immutable tables
    once into a thread-safe in-memory DuckDB instance (`use_memory_cache=True`),
    never caching patient-specific data across sessions.
    """

    def __init__(
        self,
        allowed_tiers: tuple[str, ...] = ("unrestricted", "research_only"),
        use_memory_cache: bool = True,
    ) -> None:
        self.allowed_tiers = allowed_tiers
        self.use_memory_cache = use_memory_cache
        self._elig_p = (CORE_DIR / "disease_research_eligibility.parquet").as_posix()
        self._rel_p = (CORE_DIR / "disease_symptom_relations.parquet").as_posix()
        self._risk_p = (CORE_DIR / "risk_factors.parquet").as_posix()
        self._triage_p = (CORE_DIR / "triage_evidence.parquet").as_posix()
        self._sym_p = (CORE_DIR / "symptoms.parquet").as_posix()
        self._lock = threading.RLock()
        self._mem_con: duckdb.DuckDBPyConnection | None = None
        self._initialized = False

    def _ensure_memory_db(self) -> duckdb.DuckDBPyConnection:
        with self._lock:
            if self._mem_con is not None and self._initialized:
                return self._mem_con
            con = None
            try:
                con = duckdb.connect(":memory:")
                con.execute(
                    f"""
                    CREATE TABLE elig AS
                    SELECT disease_id, canonical_name, number_of_associated_symptoms,
                           number_of_independent_sources, number_of_conditional_symptom_probabilities,
                           number_of_frequency_bands, licensing_eligibility, research_tier, clinical_evidence_limitations
                    FROM read_parquet('{self._elig_p}');
                    """
                )
                con.execute(
                    f"""
                    CREATE TABLE risks AS
                    SELECT DISTINCT disease_id, risk_factor_name, risk_factor_type, source_dataset_id
                    FROM read_parquet('{self._risk_p}');
                    """
                )
                con.execute(
                    f"""
                    CREATE TABLE triages AS
                    SELECT DISTINCT disease_id, original_triage_label, standardized_triage_label, source_dataset_id
                    FROM read_parquet('{self._triage_p}');
                    """
                )
                con.execute(
                    f"""
                    CREATE TABLE syms AS
                    SELECT DISTINCT symptom_id, lower(canonical_name) AS norm_name
                    FROM read_parquet('{self._sym_p}');
                    """
                )
                con.execute(
                    f"""
                    CREATE TABLE tier_ab_rel AS
                    SELECT r.disease_id, e.canonical_name, e.research_tier, r.symptom_id, r.source_dataset_id
                    FROM read_parquet('{self._rel_p}') r
                    JOIN elig e ON r.disease_id = e.disease_id
                    WHERE e.research_tier IN ('TIER A', 'TIER B')
                      AND r.symptom_presence_status = 'PRESENT';
                    """
                )
                self._mem_con = con
                self._initialized = True
                return self._mem_con
            except (duckdb.Error, OSError) as exc:
                if con is not None:
                    con.close()
                raise RepositoryUnavailableError(f"Knowledge graph Parquet warm-up failed: {type(exc).__name__}") from exc

    def warm_up(self) -> None:
        if self.use_memory_cache:
            self._ensure_memory_db()

    @lru_cache(maxsize=512)
    def get_disease_profile(self, disease_id: str) -> dict[str, Any] | None:
        """Retrieve Tier A/B/C/D eligibility metadata, risk factors, and triage annotations."""
        if not self.use_memory_cache:
            return self._get_disease_profile_uncached(disease_id)
        try:
            mem = self._ensure_memory_db()
            with self._lock:
                cur = mem.cursor()
                row = cur.execute(
                    """
                    SELECT disease_id, canonical_name, number_of_associated_symptoms,
                           number_of_independent_sources, number_of_conditional_symptom_probabilities,
                           number_of_frequency_bands, licensing_eligibility, research_tier, clinical_evidence_limitations
                    FROM elig WHERE disease_id = ? LIMIT 1
                    """,
                    [disease_id],
                ).fetchone()
                if not row or row[6] not in self.allowed_tiers:
                    return None
                risks = cur.execute(
                    "SELECT risk_factor_name, risk_factor_type, source_dataset_id FROM risks WHERE disease_id = ? LIMIT 8",
                    [disease_id],
                ).fetchall()
                triages = cur.execute(
                    "SELECT original_triage_label, standardized_triage_label, source_dataset_id FROM triages WHERE disease_id = ? LIMIT 5",
                    [disease_id],
                ).fetchall()
                cur.close()
            return self._format_profile(row, risks, triages)
        except (duckdb.Error, OSError) as exc:
            raise RepositoryUnavailableError(f"Knowledge graph cached query failed: {type(exc).__name__}") from exc

    def _get_disease_profile_uncached(self, disease_id: str) -> dict[str, Any] | None:
        con = None
        try:
            con = duckdb.connect()
            row = con.execute(
                f"""
                SELECT disease_id, canonical_name, number_of_associated_symptoms,
                       number_of_independent_sources, number_of_conditional_symptom_probabilities,
                       number_of_frequency_bands, licensing_eligibility, research_tier, clinical_evidence_limitations
                FROM read_parquet('{self._elig_p}')
                WHERE disease_id = ? LIMIT 1
                """,
                [disease_id],
            ).fetchone()
            if not row or row[6] not in self.allowed_tiers:
                return None
            risks = con.execute(
                f"SELECT DISTINCT risk_factor_name, risk_factor_type, source_dataset_id FROM read_parquet('{self._risk_p}') WHERE disease_id = ? LIMIT 8",
                [disease_id],
            ).fetchall()
            triages = con.execute(
                f"SELECT DISTINCT original_triage_label, standardized_triage_label, source_dataset_id FROM read_parquet('{self._triage_p}') WHERE disease_id = ? LIMIT 5",
                [disease_id],
            ).fetchall()
            return self._format_profile(row, risks, triages)
        except (duckdb.Error, OSError) as exc:
            raise RepositoryUnavailableError(f"Knowledge graph Parquet query failed: {type(exc).__name__}") from exc
        finally:
            if con is not None:
                con.close()

    @staticmethod
    def _format_profile(row: tuple, risks: list[tuple], triages: list[tuple]) -> dict[str, Any]:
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
            "risk_factors": [{"name": r[0], "type": r[1], "source": r[2]} for r in risks],
            "triage_evidence": [{"original_label": t[0], "standardized_label": t[1], "source": t[2]} for t in triages],
        }

    def retrieve_tier_b_associations(self, symptom_terms: list[str], limit: int = 10) -> list[dict[str, Any]]:
        """Association-only ranking restricted strictly to Tier A/B permitted diseases."""
        cleaned = [t.strip().lower() for t in symptom_terms if t and t.strip()]
        if not cleaned:
            return []

        if self.use_memory_cache:
            try:
                mem = self._ensure_memory_db()
                like_clauses = " OR ".join("s.norm_name LIKE '%' || ? || '%'" for _ in cleaned)
                with self._lock:
                    cur = mem.cursor()
                    rows = cur.execute(
                        f"""
                        WITH matched_syms AS (
                            SELECT DISTINCT symptom_id FROM syms s WHERE {like_clauses} LIMIT 250
                        )
                        SELECT r.disease_id, r.canonical_name, r.research_tier,
                               COUNT(DISTINCT r.symptom_id) AS matched_symptom_count,
                               LIST(DISTINCT r.source_dataset_id)[:5] AS sources
                        FROM tier_ab_rel r
                        JOIN matched_syms ms ON r.symptom_id = ms.symptom_id
                        GROUP BY 1, 2, 3
                        ORDER BY matched_symptom_count DESC, r.disease_id ASC
                        LIMIT ?
                        """,
                        cleaned + [limit],
                    ).fetchall()
                    cur.close()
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
                raise RepositoryUnavailableError(f"Knowledge graph association cache query failed: {type(exc).__name__}") from exc

        con = None
        try:
            con = duckdb.connect()
            like_clauses = " OR ".join("lower(s.canonical_name) LIKE '%' || ? || '%'" for _ in cleaned)
            query = f"""
                WITH matched_syms AS (
                    SELECT DISTINCT symptom_id FROM read_parquet('{self._sym_p}') s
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
