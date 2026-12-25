"""Stages 1-11 Runner: Discrepancies, Frozen Integrity, Bridges, Patient Audit, Eligibility & Domain Confounding."""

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

from ml.probabilistic_expansion.configuration import ensure_v5_0_c_dirs, load_v5_0_c_config, write_clean_json
from ml.probabilistic_expansion.ddxplus_evidence_bridge import benchmark_ddxplus_bridge, build_ddxplus_evidence_crosswalk
from ml.probabilistic_expansion.discriminative_model import audit_domain_confounding_nhamcs_vs_namcs
from ml.probabilistic_expansion.disease_identity_bridge import reconcile_49_ddxplus_diseases
from ml.probabilistic_expansion.feature_harmonizer import build_cdc_encounter_dataset
from ml.probabilistic_expansion.preflight import (
    audit_hardware_and_environment,
    reconcile_all_12_discrepancies,
    verify_all_frozen_releases,
)
from ml.probabilistic_expansion.source_audit import audit_all_patient_sources, build_prediction_task_registry
from ml.probabilistic_expansion.statistical_eligibility import reassess_statistical_eligibility


def main() -> None:
    cfg = load_v5_0_c_config()
    dirs = ensure_v5_0_c_dirs(cfg)
    art, docs = dirs["artifacts"], dirs["docs"]
    proc = psutil.Process()
    t0 = time.perf_counter()

    frozen = verify_all_frozen_releases(cfg)
    discrepancies = reconcile_all_12_discrepancies(cfg)
    hardware = audit_hardware_and_environment()
    pd.DataFrame(discrepancies).to_csv(docs / "V5_0_B_DISCREPANCY_REGISTER.csv", index=False)

    # 1. DDXPlus Evidence Crosswalk & Benchmark
    cw_res = build_ddxplus_evidence_crosswalk(cfg)
    cw_df = cw_res["crosswalk_df"]
    val_df = cw_res["value_df"]
    cw_df.to_parquet(art / "bridges" / "ddxplus_223_evidence_crosswalk.parquet", index=False)
    val_df.to_parquet(art / "bridges" / "ddxplus_value_token_mappings.parquet", index=False)
    bridge_bench = benchmark_ddxplus_bridge(cw_res, cfg=cfg, n_patients=200)
    write_clean_json(
        docs / "DDXPLUS_EVIDENCE_CROSSWALK_MANIFEST.json",
        {
            "summary": {
                "total_definitions": cw_res["total_definitions"],
                "classification_counts": cw_res["classification_counts"],
                "total_value_tokens": cw_res["total_value_tokens"],
                "data_type_counts": cw_res["data_type_counts"],
                "antecedent_counts": cw_res["antecedent_counts"],
                "parent_child_count": cw_res["parent_child_count"],
                "bridge_benchmark": bridge_bench,
            },
            "rows": cw_df.to_dict("records"),
        },
    )

    # 2. 49-Disease Identity Reconciliation
    dis_rec = reconcile_49_ddxplus_diseases(cfg)
    dis_rec["crosswalk_df"].to_parquet(art / "bridges" / "ddxplus_49_disease_identity_bridge.parquet", index=False)

    # 3. Patient Sources, Case Reconciliation, Compatibility, Tasks, Eligibility
    src_audit = audit_all_patient_sources(cfg)
    pd.DataFrame(src_audit["compatibility_matrix"]).to_csv(docs / "SOURCE_COMPATIBILITY_MATRIX.csv", index=False)
    tasks = build_prediction_task_registry(cfg)
    write_clean_json(docs / "PREDICTION_TASK_REGISTRY.json", tasks)

    elig_res = reassess_statistical_eligibility(cfg)
    elig_res["eligibility_df"].to_csv(docs / "REVISED_STATISTICAL_ELIGIBILITY.csv", index=False)

    # 4. CDC NHAMCS & NAMCS datasets + Split Audits + Domain Confounding Audit
    nh_ds = build_cdc_encounter_dataset("nhamcs", cfg=cfg, min_rfv_train_df=10)
    na_ds = build_cdc_encounter_dataset("namcs", cfg=cfg, min_rfv_train_df=10, shared_rfv_vocab=nh_ds["rfv_vocab"])
    dom_audit = audit_domain_confounding_nhamcs_vs_namcs(nh_ds, na_ds)

    split_manifest = {
        "ddxplus": {"train_fit": 923032, "calibration": 102570, "validate": 132448, "locked_test_untouched": 134529},
        "nhamcs": nh_ds["split_audit"],
        "namcs": na_ds["split_audit"],
        "phenopacket_store": {"positive_only_omims_ge50": elig_res["phenopacket_positive_only_ge50_omims"]},
        "mddial": {"status": "BLOCKED_INSUFFICIENT_TRAIN_CASES_LT_50_AND_UNVERIFIED_LICENSE"},
        "mimic_iv_ed_demo": {"status": "BLOCKED_ONLY_64_UNIQUE_PATIENTS"},
        "unverified_quarantine_excluded": True,
    }
    write_clean_json(docs / "PATIENT_SPLIT_MANIFEST.json", split_manifest)
    write_clean_json(art / "splits" / "PATIENT_SPLIT_MANIFEST.json", split_manifest)

    pipeline_summary = {
        "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "frozen_integrity": frozen,
        "discrepancies": discrepancies,
        "hardware": hardware,
        "ddxplus_bridge_summary": {
            "total_definitions": cw_res["total_definitions"],
            "classification_counts": cw_res["classification_counts"],
            "total_value_tokens": cw_res["total_value_tokens"],
            "data_type_counts": cw_res["data_type_counts"],
            "antecedent_counts": cw_res["antecedent_counts"],
            "parent_child_count": cw_res["parent_child_count"],
        },
        "ddxplus_bridge_benchmark": bridge_bench,
        "disease_identity": {"total_v3_classes": dis_rec["total_v3_classes"], "anomalies": dis_rec["anomalies"], "susceptibility_loci_in_catalog": dis_rec["susceptibility_loci_in_catalog"]},
        "patient_sources": src_audit["source_audit"],
        "compatibility_matrix": src_audit["compatibility_matrix"],
        "reconciled_6_source_raw_sum": src_audit["reconciled_v5_0_a_6_source_raw_sum"],
        "statistical_eligibility": {k: v for k, v in elig_res.items() if k != "eligibility_df"},
        "domain_confounding_nhamcs_vs_namcs": dom_audit,
        "pipeline_duration_s": round(time.perf_counter() - t0, 2),
        "peak_rss_mb": round(proc.memory_info().rss / 1048576.0, 2),
    }
    write_clean_json(art / "manifests" / "v5_0_c_pipeline_summary.json", pipeline_summary)
    print(json.dumps({
        "frozen_preserved": frozen["all_frozen_preserved"],
        "discrepancies": len(discrepancies),
        "bridge_defs": cw_res["total_definitions"],
        "bridge_after_obs_cov": bridge_bench["after_bridge"]["observation_coverage"],
        "reconciled_6_src": src_audit["reconciled_v5_0_a_6_source_raw_sum"],
        "domain_confounding_auroc": dom_audit["validation_domain_prediction_auroc"],
        "peak_rss_mb": pipeline_summary["peak_rss_mb"],
    }, indent=2))


if __name__ == "__main__":
    main()
