"""Phase 7 & V4.0-D Optimized Hybrid Knowledge Graph Retrieval (Read-Only DuckDB + Lock-Free Cache)."""

from __future__ import annotations

import threading
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path
from typing import Any

import duckdb

from backend.app.core.exceptions import RepositoryUnavailableError

import os as _os_root
ROOT = Path(_os_root.environ.get("SYMPAKIN_ROOT", Path(__file__).resolve().parents[3])).resolve()
DATA_REPO = ROOT / "medical_data_repository"
CORE_DIR = DATA_REPO / "05_integrated" / "research_ready_core"


class KnowledgeGraphRetriever:
    """Thread-safe, parameterized, license-bounded medical KG & association retrieval.

    Optimizes V3.1 cold Parquet scans by materializing non-patient immutable Parquet
    tables once via DuckDB into read-only in-memory Python indexes (`use_memory_cache=True`),
    achieving sub-millisecond concurrent reads without caching any patient session data.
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
        self._initialized = False
        self._elig_map: dict[str, tuple[Any, ...]] = {}
        self._risk_map: dict[str, list[tuple[Any, ...]]] = defaultdict(list)
        self._triage_map: dict[str, list[tuple[Any, ...]]] = defaultdict(list)
        self._syms_list: list[tuple[str, str]] = []
        self._tier_ab_by_sym: dict[str, list[tuple[str, str, str, str]]] = defaultdict(list)

    def _ensure_memory_db(self) -> None:
        if self._initialized:
            return
        with self._lock:
            if self._initialized:
                return
            con = None
            try:
                con = duckdb.connect(":memory:")
                for row in con.execute(
                    f"""
                    SELECT disease_id, canonical_name, number_of_associated_symptoms,
                           number_of_independent_sources, number_of_conditional_symptom_probabilities,
                           number_of_frequency_bands, licensing_eligibility, research_tier, clinical_evidence_limitations
                    FROM read_parquet('{self._elig_p}')
                    """
                ).fetchall():
                    self._elig_map[str(row[0])] = row

                for row in con.execute(
                    f"SELECT DISTINCT disease_id, risk_factor_name, risk_factor_type, source_dataset_id FROM read_parquet('{self._risk_p}')"
                ).fetchall():
                    did = str(row[0])
                    if len(self._risk_map[did]) < 8:
                        self._risk_map[did].append((row[1], row[2], row[3]))

                for row in con.execute(
                    f"SELECT DISTINCT disease_id, original_triage_label, standardized_triage_label, source_dataset_id FROM read_parquet('{self._triage_p}')"
                ).fetchall():
                    did = str(row[0])
                    if len(self._triage_map[did]) < 5:
                        self._triage_map[did].append((row[1], row[2], row[3]))

                self._syms_list = [
                    (str(r[0]), str(r[1]))
                    for r in con.execute(
                        f"SELECT DISTINCT symptom_id, lower(canonical_name) FROM read_parquet('{self._sym_p}') WHERE canonical_name IS NOT NULL"
                    ).fetchall()
                ]

                for did, cname, rtier, sid, src in con.execute(
                    f"""
                    SELECT r.disease_id, e.canonical_name, e.research_tier, r.symptom_id, r.source_dataset_id
                    FROM read_parquet('{self._rel_p}') r
                    JOIN read_parquet('{self._elig_p}') e ON r.disease_id = e.disease_id
                    WHERE e.research_tier IN ('TIER A', 'TIER B')
                      AND r.symptom_presence_status = 'PRESENT'
                    """
                ).fetchall():
                    self._tier_ab_by_sym[str(sid)].append((str(did), str(cname), str(rtier), str(src)))

                self._initialized = True
            except (duckdb.Error, OSError) as exc:
                raise RepositoryUnavailableError(f"Knowledge graph Parquet warm-up failed: {type(exc).__name__}") from exc
            finally:
                if con is not None:
                    con.close()

    def warm_up(self) -> None:
        if self.use_memory_cache:
            self._ensure_memory_db()

    @lru_cache(maxsize=512)
    def get_disease_profile(self, disease_id: str) -> dict[str, Any] | None:
        """Retrieve Tier A/B/C/D eligibility metadata, risk factors, and triage annotations."""
        if not self.use_memory_cache:
            return self._get_disease_profile_uncached(disease_id)
        self._ensure_memory_db()
        row = self._elig_map.get(disease_id)
        if not row or row[6] not in self.allowed_tiers:
            return None
        return self._format_profile(row, self._risk_map.get(disease_id, []), self._triage_map.get(disease_id, []))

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
        """Association-only lock-free lookup restricted strictly to Tier A/B permitted diseases."""
        cleaned = [t.strip().lower() for t in symptom_terms if t and t.strip()]
        if not cleaned:
            return []

        if self.use_memory_cache:
            self._ensure_memory_db()
            matched_syms: set[str] = set()
            for sid, sname in self._syms_list:
                if any(term in sname for term in cleaned):
                    matched_syms.add(sid)
                    if len(matched_syms) >= 250:
                        break
            if not matched_syms:
                return []

            dis_syms: dict[tuple[str, str, str], set[str]] = defaultdict(set)
            dis_srcs: dict[tuple[str, str, str], list[str]] = defaultdict(list)
            for sid in matched_syms:
                for did, cname, rtier, src in self._tier_ab_by_sym.get(sid, []):
                    key = (did, cname, rtier)
                    dis_syms[key].add(sid)
                    if src not in dis_srcs[key] and len(dis_srcs[key]) < 5:
                        dis_srcs[key].append(src)

            ranked = sorted(
                dis_syms.items(),
                key=lambda kv: (-len(kv[1]), kv[0][0]),
            )[:limit]
            return [
                {
                    "disease_id": k[0],
                    "canonical_name": k[1],
                    "research_tier": k[2],
                    "matched_symptom_count": len(sids),
                    "score_type": "ASSOCIATION_OVERLAP_COUNT_NOT_PROBABILITY",
                    "sources": dis_srcs[k],
                }
                for k, sids in ranked
            ]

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
