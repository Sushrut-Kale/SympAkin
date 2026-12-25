"""Stage 1-6 Runner: Verify V5.0-A, Reconcile Discrepancies, Audit NLP Compatibility & Build All 10 Cohort Bundles."""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path
from typing import Any

import pandas as pd
import psutil

ROOT = Path("S:/SympAkin")
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ml.association_reasoning.configuration import ensure_v5_0_b_dirs, load_v5_0_b_config
from ml.association_reasoning.knowledge_loader import (
    load_v5_0_a_core_tables,
    reconcile_v5_0_a_discrepancies,
    verify_v5_0_a_snapshot,
)
from ml.association_reasoning.sparse_index import build_cohort_index_bundle
from nlp.integration.evidence_mapper import CANONICAL_TO_DDXPLUS, SURFACE_TO_DDXPLUS


def audit_nlp_expanded_compatibility(tables: dict[str, pd.DataFrame]) -> dict[str, Any]:
    """Audit Section 39 V4.1 conversational evidence discrepancies vs V5.0-A/B canonical symptom schema."""
    sym_df = tables["symptoms"]
    name_to_csid = {str(n).strip().lower(): str(c) for c, n in zip(sym_df["canonical_symptom_id"], sym_df["preferred_name"])}
    hpo_to_csid: dict[str, str] = {}
    ddx_to_csid: dict[str, str] = {}
    for r in sym_df.to_dict("records"):
        if r.get("hpo_ids"):
            for h in str(r["hpo_ids"]).split("|"):
                hpo_to_csid[h] = str(r["canonical_symptom_id"])
        if r.get("ddxplus_evidence_ids"):
            for e in str(r["ddxplus_evidence_ids"]).split("|"):
                ddx_to_csid[e] = str(r["canonical_symptom_id"])

    compat_rows: list[dict[str, Any]] = []
    for surf, (eid, val) in sorted(SURFACE_TO_DDXPLUS.items()):
        compat_rows.append({
            "surface_or_phrase": surf,
            "ddxplus_evidence_id": eid,
            "ddxplus_value_code": val,
            "v5_canonical_symptom_id": name_to_csid.get(surf) or ddx_to_csid.get(eid),
            "mapping_status": "ALIGNED" if (name_to_csid.get(surf) or ddx_to_csid.get(eid)) else "V5_NEEDS_LINK_IN_V5_0_D",
        })

    # Specific Section 39 known discrepancies
    known_gaps = [
        {"issue": "nausea and vomiting compound span", "v4_1_behavior": "Extracted as 1 unsupported phrase instead of splitting to E_148/HP:0002018 + HP:0002013", "v5_0_b_recommendation": "Decompose compound coordinate symptom phrases cautiously only when explicitly linked cleanly; preserve nausea vs vomiting distinction in V5 canonical registry."},
        {"issue": "sore throat multi-ontology ambiguity", "v4_1_behavior": "Matches HP:0033050 / SYMP:0000505 / C0031350 -> clarification before E_181 commit", "v5_0_b_recommendation": "Link verified HP:0033050/SYMP:0000505 equivalence cleanly for V5.0-D after ambiguity review."},
        {"issue": "runny nose ambiguity", "v4_1_behavior": "Triggers multi-candidate clarification before E_173 commit", "v5_0_b_recommendation": "Bind HP:0031417 -> E_173 cleanly while preserving GERD symptom wording exclusions."},
        {"issue": "abdominal pain assertion disagreement", "v4_1_behavior": "Assertion transformer predicted ABSENT after comma negation clause -> safe clarification", "v5_0_b_recommendation": "Retain confirmation-first disagreement clarification; clause-scoped context remains safety gate."},
    ]
    return {
        "surface_ddxplus_entries_checked": len(compat_rows),
        "aligned_to_v5_canonical": sum(1 for r in compat_rows if r["mapping_status"] == "ALIGNED"),
        "canonical_to_ddxplus_hpo_mapped": sum(1 for k in CANONICAL_TO_DDXPLUS if k in hpo_to_csid),
        "known_v4_1_discrepancy_recommendations": known_gaps,
        "sample_compatibility_matrix": compat_rows[:20],
    }


def main() -> None:
    cfg = load_v5_0_b_config()
    dirs = ensure_v5_0_b_dirs(cfg)
    art, docs = dirs["artifacts"], dirs["docs"]
    proc = psutil.Process()
    t0 = time.perf_counter()

    frozen_check = verify_v5_0_a_snapshot()
    discrepancies = reconcile_v5_0_a_discrepancies()
    pd.DataFrame(discrepancies).to_csv(docs / "V5_0_A_DISCREPANCY_REGISTER.csv", index=False)

    tables = load_v5_0_a_core_tables()
    nlp_compat = audit_nlp_expanded_compatibility(tables)

    bundle_manifests: dict[str, dict[str, Any]] = {}
    for prof in cfg["license_profiles"]:
        for coh_num in cfg["cohorts"]:
            bm = build_cohort_index_bundle(coh_num, prof, tables, art / "indexes", cfg=cfg)
            bundle_manifests[bm["bundle_id"]] = bm
            print(f"Built {bm['bundle_id']}: diseases={bm['indexed_disease_count']} syms={bm['indexed_symptom_count']} edges={bm['dedup_edges_count']} ({bm['build_seconds']}s)", flush=True)

    # Footprint of indexes directory
    idx_bytes = sum(fp.stat().st_size for fp in (art / "indexes").rglob("*") if fp.is_file())
    build_summary = {
        "frozen_verification": frozen_check,
        "discrepancies": discrepancies,
        "nlp_compatibility": nlp_compat,
        "bundle_manifests": bundle_manifests,
        "total_index_footprint_bytes": idx_bytes,
        "total_index_footprint_mb": round(idx_bytes / (1024 * 1024), 2),
        "build_total_seconds": round(time.perf_counter() - t0, 2),
        "peak_rss_mb": round(proc.memory_info().rss / 1048576.0, 2),
    }
    (art / "manifests" / "index_build_summary.json").write_text(json.dumps(build_summary, indent=2), encoding="utf-8")
    print(json.dumps({
        "frozen_all_ok": frozen_check["all_frozen_ok"],
        "total_bundles": len(bundle_manifests),
        "total_index_footprint_mb": build_summary["total_index_footprint_mb"],
        "peak_rss_mb": build_summary["peak_rss_mb"],
    }, indent=2))


if __name__ == "__main__":
    main()
