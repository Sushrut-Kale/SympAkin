"""Stage 3: Complete Medical Repository Reconciliation (Section 8)."""

from __future__ import annotations

import json
import pathlib
from typing import Any

import pandas as pd

from ml.knowledge_engineering.config import ROOT, connect_bounded_duckdb


def reconcile_medical_repository(cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    """Reconcile source counts, integrated tiers, core tables, ABSENT/EXCLUDED counts, and V2 vs V5 entities."""
    mdr = ROOT / "medical_data_repository"
    reg = pd.read_csv(mdr / "01_registry" / "master_dataset_registry.csv")
    mentions = pd.read_csv(mdr / "01_registry" / "source_mentions.csv")
    dups = pd.read_csv(mdr / "01_registry" / "duplicate_registry.csv")
    summary_v2 = json.loads((mdr / "11_exports" / "FINAL_REPOSITORY_SUMMARY_V2.json").read_text(encoding="utf-8"))

    con = connect_bounded_duckdb(cfg)
    tier_counts: dict[str, dict[str, int]] = {}
    for tier in ("unrestricted", "research_only", "unverified_quarantine"):
        tdir = mdr / "05_integrated" / tier
        tier_counts[tier] = {}
        for pq_p in sorted(tdir.glob("*.parquet")):
            cnt = int(con.execute(f"SELECT COUNT(*) FROM read_parquet('{pq_p.as_posix()}')").fetchone()[0])
            tier_counts[tier][pq_p.name] = cnt

    core_counts: dict[str, int] = {}
    for pq_p in sorted((mdr / "05_integrated" / "research_ready_core").glob("*.parquet")):
        core_counts[pq_p.name] = int(con.execute(f"SELECT COUNT(*) FROM read_parquet('{pq_p.as_posix()}')").fetchone()[0])

    # Explicit ABSENT patient observations across ALL integrated tiers vs research_ready_core
    absent_by_tier: dict[str, dict[str, int]] = {}
    for tier in ("unrestricted", "research_only", "unverified_quarantine"):
        p = (mdr / "05_integrated" / tier / "patient_evidence.parquet").as_posix()
        rows = con.execute(f"SELECT presence_status, COUNT(*) FROM read_parquet('{p}') GROUP BY 1").fetchall()
        absent_by_tier[tier] = {str(k): int(v) for k, v in rows}

    # Explicit knowledge-base EXCLUDED relations
    kb_excluded_by_tier: dict[str, int] = {}
    for tier in ("unrestricted", "research_only", "unverified_quarantine"):
        p = (mdr / "05_integrated" / tier / "disease_symptom_relations.parquet").as_posix()
        c = con.execute(f"SELECT COUNT(*) FROM read_parquet('{p}') WHERE symptom_presence_status='ABSENT' OR relationship_type LIKE '%EXCLUD%' OR relationship_type LIKE '%ABSENT%'").fetchone()[0]
        kb_excluded_by_tier[tier] = int(c)

    # Distinct raw identifiers & non-deduplicated disease/symptom row counts across core
    unres_rel_sources = con.execute(f"SELECT COUNT(DISTINCT source_dataset_id) FROM read_parquet('{(mdr/'05_integrated/unrestricted/disease_symptom_relations.parquet').as_posix()}')").fetchone()[0]
    res_rel_sources = con.execute(f"SELECT COUNT(DISTINCT source_dataset_id) FROM read_parquet('{(mdr/'05_integrated/research_only/disease_symptom_relations.parquet').as_posix()}')").fetchone()[0]
    quar_rel_sources = con.execute(f"SELECT COUNT(DISTINCT source_dataset_id) FROM read_parquet('{(mdr/'05_integrated/unverified_quarantine/disease_symptom_relations.parquet').as_posix()}')").fetchone()[0]

    # Count distinct datasets actually contributing standardized rows across all integrated parquet/jsonl tables
    contributing_sources: set[str] = set()
    for tier in ("unrestricted", "research_only", "unverified_quarantine"):
        for pq_p in (mdr / "05_integrated" / tier).glob("*.parquet"):
            try:
                src_rows = con.execute(f"SELECT DISTINCT source_dataset_id FROM read_parquet('{pq_p.as_posix()}')").fetchall()
                for (s,) in src_rows:
                    if s:
                        contributing_sources.add(str(s))
            except Exception:
                pass

    # DuckDB view verification
    ddb_con = connect_bounded_duckdb(cfg, db_path=mdr / "11_exports" / "medical_research_kb.duckdb", read_only=True)
    ddb_views = ddb_con.execute("SELECT COUNT(*) FROM information_schema.tables").fetchone()[0]
    ddb_con.close()
    con.close()

    total_absent_all_tiers = sum(d.get("ABSENT", 0) for d in absent_by_tier.values())
    total_absent_unres_res = absent_by_tier["unrestricted"].get("ABSENT", 0) + absent_by_tier["research_only"].get("ABSENT", 0)
    total_kb_excluded = sum(kb_excluded_by_tier.values())

    return {
        "source_mentions_count": int(len(mentions)),
        "canonical_sources_count": int(len(reg)),
        "duplicate_registry_rows": int(len(dups)),
        "download_status_counts": reg["download_status"].value_counts(dropna=False).to_dict(),
        "processing_status_counts": reg["processing_status"].value_counts(dropna=False).to_dict(),
        "downloaded_and_verified_count": int((reg["download_status"] == "DOWNLOADED_AND_VERIFIED").sum()),
        "partially_downloaded_count": int((reg["download_status"] == "PARTIALLY_DOWNLOADED").sum()),
        "integrated_contributing_sources_in_parquet": len(contributing_sources),
        "duckdb_registered_views": int(ddb_views),
        "historical_v2_summary_totals": {
            "total_integrated_records": summary_v2["provenance_coverage"]["total_integrated_records"],
            "research_ready_core_provenance": summary_v2["research_ready_core_counts"]["record_provenance.parquet"],
            "adaptive_patient_facing_questions": summary_v2["adaptive_questioning_bank"]["total_patient_facing_questions"],
            "v2_eligibility_rows": summary_v2["disease_research_eligibility"]["total_diseases_profiled"],
            "v2_eligibility_tiers": summary_v2["disease_research_eligibility"]["by_research_tier"],
        },
        "verified_tier_counts": tier_counts,
        "verified_research_ready_core_counts": core_counts,
        "patient_evidence_presence_by_tier": absent_by_tier,
        "reconciled_absent_total_all_tiers": total_absent_all_tiers,
        "reconciled_absent_unrestricted_plus_research": total_absent_unres_res,
        "reconciled_absent_quarantine_only": absent_by_tier["unverified_quarantine"].get("ABSENT", 0),
        "kb_excluded_by_tier": kb_excluded_by_tier,
        "reconciled_kb_excluded_total": total_kb_excluded,
        "relation_sources_by_tier": {"unrestricted": int(unres_rel_sources), "research_only": int(res_rel_sources), "unverified_quarantine": int(quar_rel_sources)},
    }
