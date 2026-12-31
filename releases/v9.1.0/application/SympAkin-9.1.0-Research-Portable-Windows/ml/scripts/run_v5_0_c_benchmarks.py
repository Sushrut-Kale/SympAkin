"""Stages 17-24 Runner: Open-Set, Adaptive Questioning, Subgroups, Robustness, Perf, Offline & 26 Demos."""

from __future__ import annotations

import gc
import json
import socket
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import psutil

ROOT = Path("S:/SympAkin")
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ml.preprocessing.ddxplus_builder import build_split_arrays
from ml.preprocessing.leakage_prevention import LockedSplitGuard
from ml.probabilistic_expansion.adaptive_questioning import benchmark_adaptive_questioning_isolated
from ml.probabilistic_expansion.bayesian_model import SparseBernoulliNB
from ml.probabilistic_expansion.categorical_model import MixedParentGatedDDXPlusNB
from ml.probabilistic_expansion.configuration import ensure_v5_0_c_dirs, load_v5_0_c_config, sha256_file, write_clean_json
from ml.probabilistic_expansion.evaluation import evaluate_age_sex_subgroups, run_synthetic_robustness_suite
from ml.probabilistic_expansion.feature_harmonizer import build_cdc_encounter_dataset
from ml.probabilistic_expansion.inference_engine import ProbabilisticResearchEngine
from ml.probabilistic_expansion.missingness_model import filter_and_partition_evidence
from ml.probabilistic_expansion.open_set import evaluate_open_set_abstention


def main() -> None:
    cfg = load_v5_0_c_config()
    dirs = ensure_v5_0_c_dirs(cfg)
    art, docs = dirs["artifacts"], dirs["docs"]
    proc = psutil.Process()
    t0 = time.perf_counter()

    # Block external non-loopback sockets cleanly throughout benchmarks & demos
    orig_conn = socket.socket.connect
    outbound: list[str] = []

    def _guard(self, addr):
        host = addr[0] if isinstance(addr, tuple) and addr else str(addr)
        if host not in ("127.0.0.1", "::1", "localhost"):
            outbound.append(host)
            raise OSError(f"External network blocked: {host}")
        return orig_conn(self, addr)

    socket.socket.connect = _guard
    try:
        # 1. Cold/Warm Latency & Subgroup + Robustness + Adaptive Questioning on DDXPlus validate
        t_cold = time.perf_counter()
        eng_ddx = ProbabilisticResearchEngine("ddxplus_mixed_parent_nb_v5c", cfg=cfg)
        ddx_cold_ms = round((time.perf_counter() - t_cold) * 1000.0, 2)

        t_cold2 = time.perf_counter()
        eng_nh = ProbabilisticResearchEngine("nhamcs_ed_nb_v5c", cfg=cfg)
        nh_cold_ms = round((time.perf_counter() - t_cold2) * 1000.0, 2)
        eng_pp = ProbabilisticResearchEngine("phenopacket_conditional_phenotype_v5c", cfg=cfg)

        guard = LockedSplitGuard(allow_locked_test=False)
        meta = json.loads((ROOT / "artifacts" / "models" / "ddxplus_bayesian_eig_v3" / "ddxplus_metadata.json").read_text(encoding="utf-8"))
        va = build_split_arrays("validate", guard, "validate", meta=meta)
        X_va_s = va["X"][:5000]
        y_va_s = va["y"][:5000]
        a_va_s = va["age"][:5000]
        sm_va_s = va["sex_m"][:5000]

        p_va_s = eng_ddx.model.predict_proba(X_va_s, age=a_va_s, sex_m=sm_va_s, temperature=eng_ddx.temperature)
        sexes_str = np.array(["M" if int(x) > 0 else "F" for x in sm_va_s])
        ddx_subgroups = evaluate_age_sex_subgroups(p_va_s, y_va_s, a_va_s, sexes_str)
        ddx_robust = run_synthetic_robustness_suite(eng_ddx.model, va["X"][:500], va["y"][:500], age_s=va["age"][:500], sex_s=va["sex_m"][:500])

        # Open-set abstention: compare 1,000 in-distribution vs sparse 1-symptom / OOD empty perturbations
        X_ood = va["X"][:500].copy().tolil()
        for r_i in range(X_ood.shape[0]):
            cols = X_ood.rows[r_i]
            if len(cols) > 1:
                for c_j in cols[1:]:
                    X_ood[r_i, c_j] = 0.0
        p_ood_sparse = eng_ddx.model.predict_proba(X_ood.tocsr(), temperature=eng_ddx.temperature)
        open_set_res = evaluate_open_set_abstention(
            p_va_s[:500], y_va_s[:500], p_ood_sparse,
            in_dist_cov=np.asarray(va["X"][:500].sum(axis=1)).ravel(),
            ood_cov=np.ones(500),
            min_cov=2,
        )

        # Adaptive Questioning (hidden-answer isolated simulator on 150 validate cases, budgets [1,3,5,10,15,20])
        aq_bench = benchmark_adaptive_questioning_isolated(
            eng_ddx.model,
            va["X"], va["y"], va["age"], va["sex_m"], va["init_ev_idx"],
            budgets=cfg.get("adaptive_question_budgets", [1, 3, 5, 10, 15, 20]),
            n_cases=150,
        )

        # NHAMCS subgroups & robustness
        nh = build_cdc_encounter_dataset("nhamcs", cfg=cfg, min_rfv_train_df=10)
        nh_va_m = nh["splits"] == "validation"
        p_nh_va = eng_nh.model.predict_proba(nh["X"][nh_va_m], temperature=eng_nh.temperature)
        nh_subgroups = evaluate_age_sex_subgroups(p_nh_va, nh["y"][nh_va_m], nh["ages"][nh_va_m], nh["sexes"][nh_va_m])
        nh_robust = run_synthetic_robustness_suite(eng_nh.model, nh["X"][nh_va_m][:500], nh["y"][nh_va_m][:500])

        # Warm latency distribution on single-patient API
        sample_ev = [
            {"evidence_id": "E_91", "evidence_state": "PRESENT", "confirmation_status": "CONFIRMED", "license_profile": "unrestricted"},
            {"evidence_id": "E_201", "evidence_state": "PRESENT", "confirmation_status": "CONFIRMED", "license_profile": "unrestricted"},
            {"evidence_id": "E_66", "evidence_state": "ABSENT", "confirmation_status": "CONFIRMED", "license_profile": "unrestricted"},
        ]
        lats = [eng_ddx.predict(sample_ev, age=34.0, sex="F").latency_ms for _ in range(50)]
        nh_ev = [{"evidence_id": nh["rfv_vocab"][0], "evidence_state": "PRESENT", "confirmation_status": "CONFIRMED", "license_profile": "unrestricted"}]
        nh_lats = [eng_nh.predict(nh_ev, age=45.0, sex="M").latency_ms for _ in range(50)]

        # Execute ALL 26 Section 54 Research Demonstrations
        demos: list[dict[str, Any]] = []
        def _ev(eid: str, st: str = "PRESENT", **kw) -> dict[str, Any]:
            return {"evidence_id": eid, "evidence_state": st, "confirmation_status": "CONFIRMED", "license_profile": "unrestricted", **kw}

        demos.append({"demo": "01_exact_ddxplus_mapping", "res": eng_ddx.predict([_ev("E_91"), _ev("E_201")]).model_dump()})
        demos.append({"demo": "02_composite_evidence_mapping", "res": eng_ddx.predict([_ev("E_53"), _ev("E_55", value_token="V_101"), _ev("E_54", value_token="V_181")]).model_dump()})
        demos.append({"demo": "03_categorical_value_mapping", "res": eng_ddx.predict([_ev("E_53"), _ev("E_56", value_token="7"), _ev("E_59", value_token="3")]).model_dump()})
        demos.append({"demo": "04_unmapped_evidence_safe", "res": eng_ddx.predict([_ev("UNMAPPED_CUSTOM_99")]).model_dump()})
        cw_df = pd.read_parquet(art / "bridges" / "ddxplus_223_evidence_crosswalk.parquet")
        ambig_rows = cw_df[cw_df["bridge_classification"] == "AMBIGUOUS"][["ddxplus_evidence_id", "original_source_key", "mapping_relationship"]].to_dict("records")
        demos.append({"demo": "05_ambiguous_evidence_documented", "ambiguous": ambig_rows})
        dis_df = pd.read_parquet(art / "bridges" / "ddxplus_49_disease_identity_bridge.parquet")
        demos.append({"demo": "06_sarcoidosis_identity_reconciliation", "rows": dis_df[dis_df["v3_disease_id"] == "MONDO:0008399"].to_dict("records")})
        pp_prof = eng_pp.query_conditional_phenotype("OMIM:612164").model_dump()
        pp_blocked = False
        try:
            eng_pp.predict([_ev("HP:0001263")])
        except ValueError:
            pp_blocked = True
        demos.append({"demo": "07_positive_only_cohort_restriction", "classifier_blocked": pp_blocked, "top_hpo_example": pp_prof["features"][:2]})
        comp = pd.read_csv(docs / "SOURCE_COMPATIBILITY_MATRIX.csv").to_dict("records")
        demos.append({"demo": "08_incompatible_source_rejection", "ddx_vs_nhamcs": [r for r in comp if r["source_a"] == "ddxplus" and r["source_b"] == "nhamcs"][0]})
        demos.append({"demo": "09_eligible_source_specific_nhamcs", "res": eng_nh.predict(nh_ev, age=55.0, sex="F").model_dump()})
        demos.append({"demo": "10_explicit_absent_evidence", "res": eng_ddx.predict([_ev("E_91"), _ev("E_201", "ABSENT"), _ev("E_66", "ABSENT")]).model_dump()})
        r_base = eng_ddx.predict([_ev("E_91"), _ev("E_201")])
        r_unk = eng_ddx.predict([_ev("E_91"), _ev("E_201"), _ev("E_66", "UNKNOWN")])
        demos.append({"demo": "11_unknown_evidence_0_delta", "top1_prob_diff": round(abs(r_base.candidates[0].probability - r_unk.candidates[0].probability), 8)})
        r_unconf = eng_ddx.predict([_ev("E_91", confirmation_status="UNCONFIRMED")])
        demos.append({"demo": "12_unconfirmed_evidence_rejection", "rejected": r_unconf.rejected_unconfirmed_count, "abstained": r_unconf.abstained})
        r_dup = eng_ddx.predict([_ev("E_91"), _ev("E_91"), _ev("E_201")])
        demos.append({"demo": "13_duplicate_evidence_invariance", "delta": round(abs(r_base.candidates[0].probability - r_dup.candidates[0].probability), 8)})
        r_emp = eng_ddx.predict([_ev("E_91")], use_uniform_prior=False)
        r_uni = eng_ddx.predict([_ev("E_91")], use_uniform_prior=True)
        demos.append({"demo": "14_prior_sensitivity", "empirical_top1": r_emp.candidates[0].class_name, "uniform_top1": r_uni.candidates[0].class_name})
        demos.append({"demo": "15_missingness_robustness", "summary": ddx_robust})
        demos.append({"demo": "16_calibrated_inference", "calibrated_p": r_base.candidates[0].probability, "uncalibrated_p": r_base.candidates[0].uncalibrated_probability, "T": eng_ddx.temperature})
        demos.append({"demo": "17_unsupported_disease_scope", "unsupported_resp": eng_ddx.predict([_ev("FAKE_OOD_SYM_1")]).open_set_status})
        demos.append({"demo": "18_open_set_abstention", "empty_abstained": eng_ddx.predict([]).abstained, "single_abstained": eng_ddx.predict([_ev("E_53")]).abstained})
        from ml.probabilistic_expansion.adaptive_questioning import select_next_question_mixed_eig
        from ml.probabilistic_expansion.bayesian_model import stable_log_posterior
        lp_q = eng_ddx.model.predict_log_scores_observed({"E_91": "PRESENT"})
        demos.append({"demo": "19_model_specific_question_selection", "next_q": select_next_question_mixed_eig(eng_ddx.model, stable_log_posterior(lp_q), {"E_91"}, {"E_91"}, set())})
        lic_blocked = False
        try:
            eng_ddx.predict([_ev("E_91", license_profile="research_only")], request_license_profile="unrestricted")
        except PermissionError:
            lic_blocked = True
        demos.append({"demo": "20_license_isolation", "cross_license_blocked": lic_blocked})
        tmp_t = Path(tempfile.mkdtemp(prefix="sympakin_v5c_tamper_"))
        import shutil
        shutil.copy2(art / "models" / "ddxplus_mixed_parent_nb_v5c_weights.npz", tmp_t / "ddxplus_mixed_parent_nb_v5c_weights.npz")
        mp_t = tmp_t / "ddxplus_mixed_parent_nb_v5c_meta.json"
        shutil.copy2(art / "models" / "ddxplus_mixed_parent_nb_v5c_meta.json", mp_t)
        m_obj = json.loads(mp_t.read_text(encoding="utf-8"))
        m_obj["weights_sha256"] = "0" * 64
        mp_t.write_text(json.dumps(m_obj), encoding="utf-8")
        tamper_rejected = False
        try:
            MixedParentGatedDDXPlusNB.load(tmp_t, "ddxplus_mixed_parent_nb_v5c")
        except ValueError:
            tamper_rejected = True
        demos.append({"demo": "21_corrupted_artifact_rejection", "tamper_rejected": tamper_rejected})
        v3_man = json.loads((ROOT / "artifacts" / "models" / "ddxplus_bayesian_eig_v3" / "model_manifest.json").read_text(encoding="utf-8"))
        demos.append({"demo": "22_frozen_v3_1_preservation", "v3_sha_ok": sha256_file(ROOT / "artifacts" / "models" / "ddxplus_bayesian_eig_v3" / v3_man["artifact_file"]) == v3_man["artifact_checksum"]})
        demos.append({"demo": "23_offline_inference", "offline_ok": len(outbound) == 0, "outbound_attempts": len(outbound)})
        demos.append({"demo": "24_model_registry_inspection", "registered_models": len(eng_ddx.registry["models"]), "all_non_activated": not eng_ddx.registry["v5_0_c_models_activated_in_sessions"]})
        demos.append({"demo": "25_future_integration_contract", "schema_name": "ProbabilisticInferenceResponse", "safety_notice": r_base.safety_notice})
        demos.append({"demo": "26_clinical_vs_synthetic_subgroups", "ddx_subgroups": ddx_subgroups, "nhamcs_subgroups": nh_subgroups})

        write_clean_json(art / "demonstrations" / "executed_26_demonstrations.json", demos)
    finally:
        socket.socket.connect = orig_conn

    del va, X_va_s, p_va_s, nh
    gc.collect()

    model_sizes_kb = {
        fp.name: round(fp.stat().st_size / 1024.0, 2)
        for fp in sorted((art / "models").glob("*"))
        if fp.is_file()
    }
    bench_summary = {
        "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "open_set_evaluation": open_set_res,
        "adaptive_questioning_isolated": aq_bench,
        "subgroups": {"ddxplus_validate": ddx_subgroups, "nhamcs_validate": nh_subgroups},
        "robustness": {"ddxplus_validate": ddx_robust, "nhamcs_validate": nh_robust},
        "performance": {
            "ddx_cold_load_ms": ddx_cold_ms,
            "nhamcs_cold_load_ms": nh_cold_ms,
            "ddx_warm_p50_ms": round(float(np.percentile(lats, 50)), 2),
            "ddx_warm_p95_ms": round(float(np.percentile(lats, 95)), 2),
            "ddx_warm_p99_ms": round(float(np.percentile(lats, 99)), 2),
            "nhamcs_warm_p50_ms": round(float(np.percentile(nh_lats, 50)), 2),
            "nhamcs_warm_p95_ms": round(float(np.percentile(nh_lats, 95)), 2),
            "model_sizes_kb": model_sizes_kb,
            "peak_rss_mb": round(proc.memory_info().rss / 1048576.0, 2),
        },
        "offline_verification": {"offline_ok": len(outbound) == 0, "outbound_attempts": len(outbound), "external_api_calls": 0},
        "demonstrations_count": len(demos),
        "benchmark_duration_s": round(time.perf_counter() - t0, 2),
    }
    write_clean_json(art / "benchmarks" / "v5_0_c_benchmark_summary.json", bench_summary)
    print(json.dumps({
        "open_set_combined_ood_detect": open_set_res["combined"]["ood_abstention_detection_rate"],
        "aq_q5_mixed_top1": aq_bench["mixed_parent_nb_eig"]["q_5"]["top1"],
        "aq_q5_v3_top1": aq_bench["frozen_v3_1_eig"]["q_5"]["top1"],
        "ddx_warm_p50_ms": bench_summary["performance"]["ddx_warm_p50_ms"],
        "demos": len(demos),
        "offline_ok": len(outbound) == 0,
        "peak_rss_mb": bench_summary["performance"]["peak_rss_mb"],
    }, indent=2))


if __name__ == "__main__":
    main()
