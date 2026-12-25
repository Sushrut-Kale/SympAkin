"""Master Runner for SYMPAKIN V5.0-A Medical Knowledge Engineering, Canonicalization & Qualification."""

from __future__ import annotations

import json
import socket
import sys
import time
import tracemalloc
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import psutil

ROOT = Path("S:/SympAkin")
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ml.knowledge_engineering.config import ensure_v5_0_a_dirs, load_v5_0_a_config, sha256_file
from ml.knowledge_engineering.disease_cohort_builder import build_candidate_cohorts
from ml.knowledge_engineering.disease_registry import build_canonical_disease_registry
from ml.knowledge_engineering.evidence_qualifier import qualify_quantitative_evidence_and_priors
from ml.knowledge_engineering.graph_exporter import export_knowledge_graph
from ml.knowledge_engineering.patient_harmonizer import qualify_patient_datasets
from ml.knowledge_engineering.preflight_and_frozen import run_v41_evidence_parity_audit, verify_all_frozen_artifacts
from ml.knowledge_engineering.quality_validator import run_v5_0_a_quality_validation
from ml.knowledge_engineering.query_interface import ResearchKBQueryEngine
from ml.knowledge_engineering.question_mapper import build_question_mappings
from ml.knowledge_engineering.relationship_normalizer import normalize_relationships
from ml.knowledge_engineering.repository_reconciliation import reconcile_medical_repository
from ml.knowledge_engineering.source_audit import run_source_reasoning_audit
from ml.knowledge_engineering.split_guard import build_splits_and_audit_leakage
from ml.knowledge_engineering.symptom_registry import build_canonical_symptom_registry
from ml.knowledge_engineering.ontology_crosswalk import build_ontology_crosswalks
from nlp.worker.worker_client import LocalNLPWorkerClient


def main() -> None:
    cfg = load_v5_0_a_config()
    dirs = ensure_v5_0_a_dirs(cfg)
    out_dir = dirs["output"]
    art_dir = dirs["artifacts"]
    doc_dir = dirs["docs"]

    proc = psutil.Process()
    peak_rss_mb = proc.memory_info().rss / 1048576.0
    timings: dict[str, float] = {}

    def _track(name: str, fn, *args, **kwargs):
        nonlocal peak_rss_mb
        t0 = time.perf_counter()
        res = fn(*args, **kwargs)
        timings[name] = round(time.perf_counter() - t0, 3)
        rss = proc.memory_info().rss / 1048576.0
        if rss > peak_rss_mb:
            peak_rss_mb = rss
        return res

    t_all = time.perf_counter()

    # Stage 1: Preflight V4.1 Parity Audit (spawn worker cleanly, then shut down before SQL stages)
    worker = LocalNLPWorkerClient(license_profile="research_only", auto_spawn=True)
    try:
        worker.health()
        parity_res = _track("stage01_v41_parity", run_v41_evidence_parity_audit, worker)
    finally:
        worker.shutdown()

    # Run remaining Stages 2..20 strictly under offline non-loopback socket block!
    orig_conn = socket.socket.connect
    outbound_attempts: list[Any] = []

    def _offline_guard(self, addr):
        host = str(addr[0]) if isinstance(addr, tuple) and addr else str(addr)
        if host not in ("127.0.0.1", "::1", "localhost"):
            outbound_attempts.append(addr)
            raise RuntimeError(f"OUTBOUND_BLOCKED:{addr}")
        return orig_conn(self, addr)

    socket.socket.connect = _offline_guard
    try:
        frozen_res = _track("stage02_frozen_artifacts", verify_all_frozen_artifacts)
        recon_res = _track("stage03_repository_reconciliation", reconcile_medical_repository, cfg)
        audit_res = _track(
            "stage04_source_audit",
            run_source_reasoning_audit,
            doc_dir / "SOURCE_REASONING_REGISTRY.csv",
            out_dir / "registries" / "source_lineage_registry.parquet",
            out_dir / "registries" / "patient_case_source_registry.parquet",
            cfg,
        )
        dis_res = _track("stage05_canonical_diseases", build_canonical_disease_registry, out_dir, cfg)
        sym_res = _track("stage06_canonical_symptoms", build_canonical_symptom_registry, out_dir, cfg)
        cw_res = _track("stage07_ontology_crosswalks", build_ontology_crosswalks, out_dir, cfg)
        rel_res = _track("stage08_relationship_normalization", normalize_relationships, out_dir, cfg)
        quant_res = _track("stage09_quantitative_qualification", qualify_quantitative_evidence_and_priors, out_dir, cfg)
        pat_res = _track("stage10_patient_qualification", qualify_patient_datasets, out_dir, cfg)

        from ml.knowledge_engineering.statistical_eligibility import compute_eligibility_and_coverage
        elig_res = _track("stage11_statistical_eligibility", compute_eligibility_and_coverage, out_dir, cfg)
        cohort_res = _track("stage14_candidate_cohorts", build_candidate_cohorts, out_dir, cfg)
        q_res = _track("stage15_question_mappings", build_question_mappings, out_dir, cfg)
        kg_res = _track("stage16_knowledge_graph_export", export_knowledge_graph, out_dir, cfg)
        split_res = _track("stage17_splits_and_leakage", build_splits_and_audit_leakage, out_dir, cfg)
        qual_val = _track("stage18_quality_validation", run_v5_0_a_quality_validation, out_dir)

        # Stage 20: Benchmark local ResearchKBQueryEngine latencies offline
        t_q = time.perf_counter()
        q_eng = ResearchKBQueryEngine(output_dir=out_dir, license_profile="research_only")
        q_lat_ms: dict[str, float] = {}
        for qname, call in (
            ("eligible_respiratory", lambda: q_eng.eligible_diseases_by_category("Respiratory", limit=25)),
            ("quantitative_availability", lambda: q_eng.quantitative_availability(25)),
            ("patient_cases_top25", lambda: q_eng.patient_case_counts(25)),
            ("cohort_0", lambda: q_eng.cohort_membership(0, 50)),
            ("cohort_1", lambda: q_eng.cohort_membership(1, 50)),
            ("question_coverage", lambda: q_eng.question_coverage_summary()),
        ):
            ts = time.perf_counter()
            _ = call()
            q_lat_ms[qname] = round((time.perf_counter() - ts) * 1000.0, 2)
        timings["stage20_query_bench"] = round(time.perf_counter() - t_q, 3)
    finally:
        socket.socket.connect = orig_conn

    total_duration_s = round(time.perf_counter() - t_all, 2)

    # Compute export checksums and total footprint of 12_reasoning_v5_0_a/
    export_checksums: dict[str, dict[str, Any]] = {}
    total_bytes = 0
    for fp in sorted(out_dir.rglob("*")):
        if fp.is_file() and fp.suffix in (".parquet", ".duckdb", ".csv"):
            sz = fp.stat().st_size
            total_bytes += sz
            rel = fp.relative_to(ROOT).as_posix()
            export_checksums[rel] = {"size_bytes": sz, "sha256": sha256_file(fp)}

    # Write versioned Dataset Manifest & Split Manifest
    dataset_manifest = {
        "snapshot_id": cfg["snapshot_id"],
        "version": cfg["version"],
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "total_exported_files": len(export_checksums),
        "total_footprint_bytes": total_bytes,
        "total_footprint_mb": round(total_bytes / (1024 * 1024), 2),
        "files": export_checksums,
    }
    split_manifest = {
        "manifest_version": "5.0.0-a",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "split_strategy": "OFFICIAL_PRESERVED_PLUS_GROUPED_PATIENT_70_10_10_10",
        "ddxplus_test_exposed_preserved": True,
        "human_eval_blocker": split_res["human_eval_eval_blocker_preserved"] if "human_eval_eval_blocker_preserved" in split_res else split_res["human_review_eval_blocker_preserved"],
        "source_splits": split_res["source_split_summary"],
        "leakage_findings": split_res["leakage_findings"],
    }

    for target_dir in (out_dir / "manifests", doc_dir, art_dir):
        (target_dir / "REASONING_DATASET_MANIFEST.json").write_text(json.dumps(dataset_manifest, indent=2), encoding="utf-8")
        (target_dir / "REASONING_SPLIT_MANIFEST.json").write_text(json.dumps(split_manifest, indent=2), encoding="utf-8")

    summary = {
        "snapshot_id": cfg["snapshot_id"],
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "parity": parity_res,
        "frozen_artifacts": frozen_res,
        "reconciliation": recon_res,
        "source_audit": audit_res,
        "diseases": dis_res,
        "symptoms": sym_res,
        "crosswalks": cw_res,
        "relationships": rel_res,
        "quantitative": quant_res,
        "patient_datasets": pat_res,
        "eligibility": elig_res,
        "cohorts": cohort_res,
        "questions": q_res,
        "knowledge_graph": kg_res,
        "splits_and_leakage": split_res,
        "quality_validation": qual_val,
        "performance": {
            "total_duration_s": total_duration_s,
            "stage_durations_s": timings,
            "peak_rss_mb": round(peak_rss_mb, 2),
            "export_footprint_mb": round(total_bytes / (1024 * 1024), 2),
            "query_latencies_ms": q_lat_ms,
        },
        "offline_verification": {
            "offline_ok": len(outbound_attempts) == 0,
            "outbound_attempts": len(outbound_attempts),
            "external_api_calls": 0,
        },
    }
    (art_dir / "v5_0_a_pipeline_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps({
        "status": "PIPELINE_COMPLETE",
        "total_duration_s": total_duration_s,
        "peak_rss_mb": round(peak_rss_mb, 2),
        "export_footprint_mb": round(total_bytes / (1024 * 1024), 2),
        "quality_passed": qual_val["all_quality_checks_passed"],
        "tier_counts": elig_res["tier_counts"],
        "cohort_sizes": {k: v["count"] for k, v in cohort_res.items() if isinstance(v, dict)},
        "offline_ok": len(outbound_attempts) == 0,
    }, indent=2))


if __name__ == "__main__":
    main()
