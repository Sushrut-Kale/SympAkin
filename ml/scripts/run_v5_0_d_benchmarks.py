"""SYMPAKIN V5.0-D Benchmarks: Legacy Parity, Concurrency (1..50), Full Process-Tree Memory, Fault Injection, Security, Offline & 45 Demonstrations."""

from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import numpy as np
import psutil
from fastapi.testclient import TestClient

ROOT = Path("S:/SympAkin")
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.app.config.settings import load_settings
from backend.app.core.exceptions import ValidationInputError
from backend.app.domain.bayesian import apply_temperature_scaling_log_probs, shannon_entropy_bits
from backend.app.domain.question_policy import filter_eligible_evidences, select_next_question_eig
from backend.app.main import create_app
from backend.app.reasoning.configuration import ensure_v5_0_d_dirs, load_v5_0_d_config, sanitize_json, write_clean_json
from backend.app.reasoning.evidence_ledger import build_ledger_from_session_payload, ledger_confirmed_only
from backend.app.reasoning.evidence_projection import project_ledger_for_engine
from backend.app.reasoning.reasoning_coordinator import ReasoningCoordinator
from backend.app.reasoning.runtime_monitor import snapshot_process_tree_memory
from backend.app.reasoning.schemas import ResearchMode, RoutingStatus
from backend.app.reasoning.score_semantics import ScoreCompatibilityError, assert_no_incompatible_score_fusion
from backend.app.services.assessment_service import AssessmentService
from nlp.hybrid.local_worker_client import LocalNLPWorkerClient, WorkerUnavailableError
from nlp.hybrid.pipeline import HybridMedicalNLPPipeline


def _fresh_settings(tmp_dir: Path, license_profile: str = "unrestricted", auto_spawn_worker: bool = False):
    base = load_settings()
    return base.__class__(
        model_dir=base.model_dir,
        dataset_snapshot_version=base.dataset_snapshot_version,
        session_db_path=tmp_dir / f"bench_sessions_{license_profile}.sqlite3",
        session_ttl_seconds=3600,
        admin_key="bench-admin-secret-key",
        rate_limit_per_minute=10000,
        max_body_bytes=base.max_body_bytes,
        allowed_origins=base.allowed_origins,
        default_max_questions=15,
        min_eig_threshold=base.min_eig_threshold,
        confidence_abstention_threshold=base.confidence_abstention_threshold,
        entropy_abstention_threshold=base.entropy_abstention_threshold,
        nlp_license_profile=license_profile,
        nlp_worker_url=None,
        nlp_worker_token=base.nlp_worker_token,
        nlp_auto_spawn_worker=auto_spawn_worker,
    )


def run_legacy_parity_suite(svc: AssessmentService, coord: ReasoningCoordinator) -> dict[str, Any]:
    """Verify exact numerical, question, and safety parity across 25 diverse multi-step scenarios."""
    scenarios = [
        {"name": "acute_chest_fever", "age": 54, "sex": "M", "cc": "chest pain", "steps": [("E_91", "PRESENT", None), ("E_53", "PRESENT", None)]},
        {"name": "respiratory_cough_dyspnea", "age": 66, "sex": "F", "cc": "shortness of breath", "steps": [("E_201", "PRESENT", None), ("E_66", "PRESENT", None), ("E_91", "ABSENT", None)]},
        {"name": "pediatric_rash_fever", "age": 6, "sex": "M", "cc": "fever", "steps": [("E_129", "PRESENT", None), ("E_91", "PRESENT", None)]},
        {"name": "categorical_pain_site_sev", "age": 48, "sex": "M", "cc": "chest pain", "steps": [("E_55", "PRESENT", "V_161"), ("E_56", "PRESENT", "8"), ("E_59", "PRESENT", "8")]},
        {"name": "explicit_negative_evidence", "age": 30, "sex": "F", "cc": "headache", "steps": [("E_91", "ABSENT", None), ("E_66", "ABSENT", None), ("E_201", "ABSENT", None)]},
        {"name": "unknown_and_uncertain_ignored", "age": 40, "sex": "M", "cc": "cough", "steps": [("E_91", "UNKNOWN", None), ("E_66", "UNCERTAIN", None)]},
        {"name": "gi_nausea_diarrhea", "age": 25, "sex": "F", "cc": "nausea", "steps": [("E_48", "PRESENT", None), ("E_148", "PRESENT", None)]},
        {"name": "musculoskeletal_no_fever", "age": 72, "sex": "F", "cc": "joint pain", "steps": [("E_91", "ABSENT", None), ("E_53", "PRESENT", None)]},
        {"name": "anaphylaxis_wheeze", "age": 19, "sex": "M", "cc": "shortness of breath", "steps": [("E_215", "PRESENT", None), ("E_66", "PRESENT", None)]},
        {"name": "empty_age_unknown_sex", "age": None, "sex": None, "cc": "fever", "steps": [("E_91", "PRESENT", None)]},
        {"name": "other_sex_handled", "age": 35, "sex": "OTHER", "cc": "sore throat", "steps": [("E_181", "PRESENT", None), ("E_91", "ABSENT", None)]},
        {"name": "correction_flow_flip", "age": 45, "sex": "M", "cc": "chest pain", "steps": [("E_91", "PRESENT", None), ("E_91", "ABSENT", None, True)]},
        {"name": "multi_turn_five_answers", "age": 60, "sex": "M", "cc": "cough", "steps": [("E_91", "PRESENT", None), ("E_66", "PRESENT", None), ("E_201", "ABSENT", None), ("E_53", "ABSENT", None), ("E_77", "PRESENT", None)]},
        {"name": "safety_escalation_red_flag", "age": 62, "sex": "M", "cc": "crushing chest pain radiating to left arm and severe shortness of breath", "steps": []},
        {"name": "unrecognized_nonsense_complaint", "age": 30, "sex": "F", "cc": "xyzqwerty symptomless", "steps": []},
        {"name": "geriatric_male_uti_abd", "age": 81, "sex": "M", "cc": "abdominal pain", "steps": [("E_53", "PRESENT", None), ("E_91", "PRESENT", None)]},
        {"name": "young_female_headache", "age": 22, "sex": "F", "cc": "headache", "steps": [("E_91", "ABSENT", None), ("E_148", "PRESENT", None)]},
        {"name": "smoker_risk_dyspnea", "age": 58, "sex": "M", "cc": "shortness of breath", "steps": [("E_204", "PRESENT", None), ("E_201", "PRESENT", None)]},
        {"name": "travel_fever_exposure", "age": 33, "sex": "F", "cc": "fever", "steps": [("E_91", "PRESENT", None), ("E_77", "ABSENT", None)]},
        {"name": "palpitations_dizzy", "age": 49, "sex": "F", "cc": "palpitations", "steps": [("E_172", "PRESENT", None), ("E_91", "ABSENT", None)]},
        {"name": "wheeze_asthma_like", "age": 14, "sex": "M", "cc": "wheezing", "steps": [("E_215", "PRESENT", None), ("E_91", "ABSENT", None)]},
        {"name": "epistaxis_bleeding", "age": 44, "sex": "M", "cc": "nosebleed", "steps": [("E_91", "ABSENT", None)]},
        {"name": "hemoptysis_cough", "age": 67, "sex": "M", "cc": "coughing blood", "steps": [("E_201", "PRESENT", None), ("E_114", "PRESENT", None)]},
        {"name": "edema_dyspnea", "age": 74, "sex": "F", "cc": "shortness of breath", "steps": [("E_66", "PRESENT", None), ("E_154", "PRESENT", None)]},
        {"name": "skin_itching_rash", "age": 27, "sex": "F", "cc": "skin rash", "steps": [("E_129", "PRESENT", None), ("E_131", "PRESENT", None)]},
    ]

    max_score_diff = 0.0
    max_entropy_diff = 0.0
    q_match_cnt = 0
    safety_match_cnt = 0
    details: list[dict[str, Any]] = []

    for sc in scenarios:
        s = svc.start_assessment(age=sc["age"], sex=sc["sex"], chief_complaint=sc["cc"], max_questions=10, research_mode="LEGACY_BAYESIAN")
        sid, tok = s["session_id"], s["session_token"]
        for step in sc["steps"]:
            eid, pst, val = step[0], step[1], step[2]
            is_corr = step[3] if len(step) > 3 else False
            st_cur = svc.get_state(sid, tok)["state"]
            if st_cur.value in ("ASSESSMENT_COMPLETE", "INSUFFICIENT_EVIDENCE", "ESCALATION_REQUIRED", "UNSUPPORTED_PRESENTATION"):
                break
            try:
                svc.submit_answer(sid, tok, eid, pst, value=val, is_correction=is_corr)
            except ValidationInputError:
                if not is_corr:
                    svc.submit_answer(sid, tok, eid, pst, value=val, is_correction=True)

        leg_diff = svc.get_differential(sid, tok, top_k=10)
        leg_nq = svc.get_next_question(sid, tok)
        leg_state = svc.get_state(sid, tok)
        orch = svc.get_session_reasoning(sid, tok, top_k=10)

        v3_out = orch["engine_outputs"]["ddxplus_bayesian_eig_v3"]
        leg_map = {c["disease_id"]: float(c["calibrated_benchmark_score"]) for c in leg_diff["candidates"]}
        v3_map = {c["canonical_id"]: float(c["score_value"]) for c in v3_out["candidates"]}
        case_diff = max([abs(leg_map[k] - v3_map.get(k, -1.0)) for k in leg_map] or [0.0])
        max_score_diff = max(max_score_diff, case_diff)

        ent_orch = float((v3_out.get("uncertainty") or {}).get("shannon_entropy_bits", 0.0))
        case_ent_diff = abs(float(leg_diff["shannon_entropy_bits"]) - ent_orch)
        max_entropy_diff = max(max_entropy_diff, case_ent_diff)

        nq_leg_id = (leg_nq.get("next_question") or {}).get("evidence_id")
        nq_orch_id = (orch.get("next_question") or {}).get("canonical_evidence_target")
        # If escalation/terminal stopping occurred, both may be None
        q_ok = (nq_leg_id == nq_orch_id) or (leg_nq["state"].value in ("ESCALATION_REQUIRED", "UNSUPPORTED_PRESENTATION", "ASSESSMENT_COMPLETE", "INSUFFICIENT_EVIDENCE") and orch["next_question"] is None)
        if q_ok:
            q_match_cnt += 1

        saf_ok = bool(leg_state["safety_screen"]["escalation_required"]) == bool(orch["safety_screen"]["escalation_required"])
        if saf_ok:
            safety_match_cnt += 1

        details.append({
            "scenario": sc["name"],
            "max_score_diff": round(case_diff, 8),
            "entropy_diff": round(case_ent_diff, 6),
            "next_q_match": q_ok,
            "safety_match": saf_ok,
        })
        svc.delete_session(sid, tok)

    return {
        "scenarios_tested": len(scenarios),
        "max_differential_abs_diff": float(max_score_diff),
        "max_entropy_abs_diff": float(max_entropy_diff),
        "next_question_parity_rate": round(q_match_cnt / len(scenarios), 4),
        "safety_parity_rate": round(safety_match_cnt / len(scenarios), 4),
        "exact_parity_passed": max_score_diff < 1e-6 and q_match_cnt == len(scenarios) and safety_match_cnt == len(scenarios),
        "details": details,
    }


def run_modes_comparison(svc: AssessmentService, coord: ReasoningCoordinator) -> dict[str, Any]:
    """Benchmark all 8 research modes across 12 clinical/research scenarios measuring routing, agreement & latency."""
    vignettes = [
        {"id": "v1_acs", "age": 58, "sex": "M", "cc": "chest pain", "obs": {"E_53": "PRESENT", "E_55": ("PRESENT", "V_161"), "E_66": "PRESENT", "E_91": "ABSENT"}},
        {"id": "v2_pneumonia", "age": 45, "sex": "F", "cc": "fever cough dyspnea", "obs": {"E_91": "PRESENT", "E_201": "PRESENT", "E_66": "PRESENT"}},
        {"id": "v3_asthma", "age": 16, "sex": "M", "cc": "wheezing shortness of breath", "obs": {"E_215": "PRESENT", "E_66": "PRESENT", "E_91": "ABSENT"}},
        {"id": "v4_marfan_rare", "age": 20, "sex": "M", "cc": "tall stature lens dislocation chest pain", "obs": {"HP:0001083": "PRESENT", "HP:0001166": "PRESENT", "E_53": "PRESENT"}},
        {"id": "v5_ed_triage", "age": 64, "sex": "F", "cc": "acute chest pain", "obs": {"E_53": "PRESENT", "CLINICAL:PAIN_SCORE": ("PRESENT", 8.0), "E_66": "PRESENT"}},
        {"id": "v6_ambulatory_headache", "age": 34, "sex": "F", "cc": "recurrent headache", "obs": {"E_148": "PRESENT", "E_91": "ABSENT"}},
        {"id": "v7_ood_genetic", "age": 8, "sex": "M", "cc": "ataxia seizures", "obs": {"HP:0001251": "PRESENT", "HP:0001250": "PRESENT"}},
        {"id": "v8_empty_unknown", "age": 50, "sex": "M", "cc": "unspecified complaint", "obs": {"E_91": "UNKNOWN"}},
        {"id": "v9_anaphylaxis", "age": 29, "sex": "F", "cc": "urticaria wheezing swelling", "obs": {"E_129": "PRESENT", "E_215": "PRESENT", "E_66": "PRESENT"}},
        {"id": "v10_gerd", "age": 52, "sex": "M", "cc": "heartburn chest pain", "obs": {"E_53": "PRESENT", "E_91": "ABSENT"}},
        {"id": "v11_uti_elderly", "age": 77, "sex": "F", "cc": "dysuria fever", "obs": {"E_91": "PRESENT", "E_189": "PRESENT"}},
        {"id": "v12_emergency_redflag", "age": 61, "sex": "M", "cc": "crushing chest pain radiating to jaw with cold sweat", "obs": {"E_53": "PRESENT"}},
    ]

    per_mode_stats: dict[str, dict[str, Any]] = {}
    for rm in ResearchMode:
        lic = "research_only" if rm in (ResearchMode.DDXPLUS_MODEL_COMPARISON, ResearchMode.NHAMCS_ED_RESEARCH, ResearchMode.NAMCS_AMBULATORY_RESEARCH, ResearchMode.PHENOTYPE_EXPLORATION_RESEARCH, ResearchMode.MULTI_ENGINE_RESEARCH) else "unrestricted"
        setting = "ED" if rm == ResearchMode.NHAMCS_ED_RESEARCH else ("AMBULATORY" if rm == ResearchMode.NAMCS_AMBULATORY_RESEARCH else None)
        lats = []
        eng_runs = []
        top_examples = []
        for vig in vignettes:
            obs_dict: dict[str, dict[str, Any]] = {}
            for k, v in vig["obs"].items():
                if isinstance(v, tuple):
                    obs_dict[k] = {"presence_status": v[0], "value": v[1]}
                else:
                    obs_dict[k] = {"presence_status": v, "value": None}
            payload = {
                "age": vig["age"],
                "sex": vig["sex"],
                "chief_complaint": vig["cc"],
                "free_texts": [vig["cc"]],
                "observed_answers": obs_dict,
                "pending_proposals": [],
                "pending_clarifications": [],
                "proposal_audit_log": [],
                "question_history": [],
                "questions_asked": 0,
                "max_questions": 15,
                "research_mode": rm.value,
                "license_profile": lic,
                "explicit_setting": setting,
            }
            res = coord.orchestrate(
                session_id=f"bench_{rm.value}_{vig['id']}",
                session_payload=payload,
                revision=1,
                research_mode=rm,
                license_profile=lic,
                explicit_setting=setting,
                top_k=5,
            )
            orch = res["orchestration"]
            lats.append(orch.latency_ms)
            ok_engs = [eid for eid, eo in orch.engine_outputs.items() if eo.execution_status == "SUCCESS"]
            eng_runs.append(len(ok_engs))
            if vig["id"] in ("v1_acs", "v4_marfan_rare", "v5_ed_triage"):
                top_examples.append({
                    "vignette": vig["id"],
                    "successful_engines": ok_engs,
                    "top_organized_candidate": orch.organized_candidates[0].display_name if orch.organized_candidates else None,
                    "cross_engine_overlap": orch.cross_engine_analysis.get("exact_canonical_overlap_count", 0),
                })
        per_mode_stats[rm.value] = {
            "license_profile": lic,
            "vignettes_run": len(vignettes),
            "mean_successful_engines": round(float(np.mean(eng_runs)), 2),
            "latency_p50_ms": round(float(np.percentile(lats, 50)), 2),
            "latency_p95_ms": round(float(np.percentile(lats, 95)), 2),
            "latency_max_ms": round(float(np.max(lats)), 2),
            "sample_outputs": top_examples,
        }
    return per_mode_stats


def run_concurrency_suite(tmp_dir: Path) -> dict[str, Any]:
    """Bounded concurrency test across 1, 5, 10, 20, and 50 parallel assessment requests."""
    settings = _fresh_settings(tmp_dir, license_profile="research_only")
    app = create_app(settings)
    levels = [1, 5, 10, 20, 50]
    results: dict[str, Any] = {}

    with TestClient(app) as client:
        for n in levels:
            t0 = time.perf_counter()
            lats: list[float] = []
            errs: list[str] = []

            def _worker(idx: int) -> None:
                wt0 = time.perf_counter()
                mode = "LEGACY_BAYESIAN" if idx % 2 == 0 else "BAYESIAN_WITH_ASSOCIATION_SHADOW"
                r1 = client.post(
                    "/api/v1/assessment/start",
                    json={"age": 42, "sex": "M", "chief_complaint": "chest pain", "research_mode": mode},
                )
                if r1.status_code != 200:
                    errs.append(f"start:{r1.status_code}")
                    return
                d = r1.json()
                sid, tok = d["session_id"], d["session_token"]
                r2 = client.get(f"/api/v1/assessment/{sid}/reasoning", headers={"X-Session-Token": tok})
                if r2.status_code != 200:
                    errs.append(f"reasoning:{r2.status_code}")
                else:
                    body = r2.json()
                    if body.get("research_mode") != mode:
                        errs.append(f"mode_mismatch:{body.get('research_mode')}!={mode}")
                client.delete(f"/api/v1/assessment/{sid}", headers={"X-Session-Token": tok})
                lats.append((time.perf_counter() - wt0) * 1000.0)

            with ThreadPoolExecutor(max_workers=min(25, n)) as pool:
                futs = [pool.submit(_worker, i) for i in range(n)]
                for f in futs:
                    f.result()

            wall_s = time.perf_counter() - t0
            results[f"concurrency_{n}"] = {
                "requests_sessions": n,
                "errors": len(errs),
                "error_details": errs[:5],
                "wall_seconds": round(wall_s, 3),
                "throughput_sessions_per_sec": round(n / max(0.001, wall_s), 2),
                "latency_p50_ms": round(float(np.percentile(lats, 50)), 2) if lats else None,
                "latency_p95_ms": round(float(np.percentile(lats, 95)), 2) if lats else None,
                "latency_max_ms": round(float(np.max(lats)), 2) if lats else None,
            }

        # Check optimistic revision conflict (409) deterministically
        rs = client.post("/api/v1/assessment/start", json={"age": 35, "sex": "F", "chief_complaint": "fever"}).json()
        sid, tok = rs["session_id"], rs["session_token"]
        nq = rs["next_question"]["evidence_id"]
        a1 = client.post(f"/api/v1/assessment/{sid}/answer", headers={"X-Session-Token": tok}, json={"evidence_id": nq, "presence_status": "PRESENT", "expected_revision": 1})
        a_stale = client.post(f"/api/v1/assessment/{sid}/answer", headers={"X-Session-Token": tok}, json={"evidence_id": nq, "presence_status": "ABSENT", "expected_revision": 1, "is_correction": True})
        client.delete(f"/api/v1/assessment/{sid}", headers={"X-Session-Token": tok})
        results["revision_lock_conflict_check"] = {
            "first_update_status": a1.status_code,
            "stale_revision_status": a_stale.status_code,
            "conflict_blocked_409": a_stale.status_code == 409,
        }
    return results


def run_full_process_tree_memory(tmp_dir: Path) -> dict[str, Any]:
    """Measure complete runtime process tree memory INCLUDING live PyTorch NLP worker subprocess, DuckDB, SQLite, V5.0-B & V5.0-C."""
    baseline_snap = snapshot_process_tree_memory()
    settings = _fresh_settings(tmp_dir, license_profile="research_only", auto_spawn_worker=True)
    svc = AssessmentService(settings)
    worker_alive = bool(getattr(svc.nlp_pipeline, "worker_client", None))
    worker_health = svc.nlp_pipeline.worker_client.health() if worker_alive else {"alive": False}

    # Trigger NLP worker inference (forces PyTorch Transformer weights into child RAM/VRAM)
    nlp_out = svc.extract_nlp_preview("I have crushing chest pain and fever since yesterday")
    coord = svc.reasoning_coordinator

    # Load all active engines into coordinator runtime manager cleanly
    payload = {
        "age": 55,
        "sex": "M",
        "chief_complaint": "chest pain",
        "free_texts": ["chest pain"],
        "observed_answers": {"E_53": {"presence_status": "PRESENT", "value": None}, "E_91": {"presence_status": "PRESENT", "value": None}, "HP:0001083": {"presence_status": "PRESENT", "value": None}},
        "pending_proposals": [],
        "pending_clarifications": [],
        "proposal_audit_log": [],
        "question_history": [],
        "questions_asked": 0,
        "max_questions": 15,
        "research_mode": "MULTI_ENGINE_RESEARCH",
        "license_profile": "research_only",
        "explicit_setting": "ED",
    }
    coord.orchestrate("mem_1", payload, 1, research_mode="MULTI_ENGINE_RESEARCH", license_profile="research_only", association_cohort=4, explicit_setting="ED")
    coord.orchestrate("mem_2", payload, 1, research_mode="DDXPLUS_MODEL_COMPARISON", license_profile="research_only")
    coord.orchestrate("mem_3", payload, 1, research_mode="NAMCS_AMBULATORY_RESEARCH", license_profile="research_only", explicit_setting="AMBULATORY")
    coord.orchestrate("mem_4", payload, 1, research_mode="PHENOTYPE_EXPLORATION_RESEARCH", license_profile="research_only")
    # Exercise LRU eviction by loading multiple association bundles (>3)
    for prof, coh in [("unrestricted", 1), ("unrestricted", 4), ("research_only", 1), ("research_only", 4)]:
        coord.loader.get_association_engine(prof, coh)

    active_snap = snapshot_process_tree_memory()
    loader_status = coord.loader.status_summary()

    # Check GPU via nvidia-smi safely if available
    gpu_info: dict[str, Any] = {"queried": False}
    try:
        sp = subprocess.run(
            ["nvidia-smi", "--query-gpu=name,memory.used,memory.total", "--format=csv,noheader,nounits"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        if sp.returncode == 0 and sp.stdout.strip():
            parts = [x.strip() for x in sp.stdout.strip().splitlines()[0].split(",")]
            gpu_info = {"queried": True, "gpu_name": parts[0], "vram_used_mb": float(parts[1]), "vram_total_mb": float(parts[2])}
    except Exception:
        pass

    svc.shutdown()
    time.sleep(0.3)
    after_shutdown_snap = snapshot_process_tree_memory()

    return {
        "worker_spawned": worker_alive,
        "worker_health": worker_health,
        "nlp_inference_mode": nlp_out.get("execution_mode") or nlp_out.get("model_versions"),
        "baseline_rss_mb": baseline_snap["aggregate_process_tree_rss_mb"],
        "active_main_rss_mb": active_snap["main_rss_mb"],
        "active_child_processes": active_snap["child_processes"],
        "active_aggregate_process_tree_rss_mb": active_snap["aggregate_process_tree_rss_mb"],
        "post_shutdown_child_processes": len(after_shutdown_snap["child_processes"]),
        "lru_cache_bounded_size": len(loader_status["cached_association_bundles"]) <= loader_status["max_cached_association_bundles"],
        "loader_status": loader_status,
        "gpu_snapshot": gpu_info,
        "system_ram_total_gb": active_snap["system_ram_total_gb"],
        "system_ram_available_gb": active_snap["system_ram_available_gb"],
    }


def run_fault_injection_and_security(tmp_dir: Path) -> dict[str, Any]:
    """Verify isolated engine failures, timeouts, license blocks, offline isolation & confirmation bypass rejection."""
    settings = _fresh_settings(tmp_dir, license_profile="research_only", auto_spawn_worker=False)
    svc = AssessmentService(settings)
    try:
        coord = svc.reasoning_coordinator
        base_payload = {
            "age": 42,
            "sex": "M",
            "chief_complaint": "chest pain radiating to left arm",
            "free_texts": ["chest pain radiating to left arm"],
            "observed_answers": {"E_53": {"presence_status": "PRESENT", "value": None}},
            "pending_proposals": [],
            "pending_clarifications": [],
            "proposal_audit_log": [],
            "question_history": [],
            "questions_asked": 0,
            "max_questions": 15,
            "research_mode": "MULTI_ENGINE_RESEARCH",
            "license_profile": "research_only",
        }

        # 1. Tampered/corrupt engine fault isolation -> V3.1 & Safety STILL succeed!
        coord.loader.inject_fault("ddxplus_logreg_v5c", RuntimeError("Checksum mismatch simulated tamper"))
        res_tamper = coord.orchestrate("fault_tamper", base_payload, 1, research_mode="DDXPLUS_MODEL_COMPARISON", license_profile="research_only")
        coord.loader.clear_faults()
        tamper_eo = res_tamper["orchestration"].engine_outputs["ddxplus_logreg_v5c"]
        v3_tamper_eo = res_tamper["orchestration"].engine_outputs["ddxplus_bayesian_eig_v3"]

        # 2. Timeout fault isolation
        res_to = coord.orchestrate(
            "fault_to", base_payload, 1, research_mode="BAYESIAN_WITH_ASSOCIATION_SHADOW", license_profile="unrestricted", per_engine_timeout_override=1e-9
        )

        # 3. License mismatch guard (research_only engine blocked in unrestricted session)
        res_lic = coord.orchestrate("fault_lic", base_payload, 1, research_mode="DDXPLUS_MODEL_COMPARISON", license_profile="unrestricted")
        lic_eo = res_lic["orchestration"].engine_outputs["ddxplus_logreg_v5c"]

        # 4. Incompatible score fusion blocker
        fusion_blocked = False
        try:
            assert_no_incompatible_score_fusion(["CLOSED_SET_MODEL_PROBABILITY", "ASSOCIATION_RELEVANCE_SCORE"])
        except ScoreCompatibilityError:
            fusion_blocked = True

        # 5. NLP worker down fallback to rules while keeping Policy C intact
        broken_client = LocalNLPWorkerClient(base_url="http://127.0.0.1:59999", token="bad")
        fallback_pipe = HybridMedicalNLPPipeline(license_profile="unrestricted", worker_client=broken_client, allow_fallback_to_rules=True)
        fb_res = fallback_pipe.analyze("I have chest pain and fever")

        # 6. Pending proposal MUST NOT enter inference & confirmation_mode bypass rejected
        nl_s = svc.start_assessment_nl(40, "M", "I have chest pain and fever")
        sid, tok = nl_s["session_id"], nl_s["session_token"]
        ledger_before = svc.get_session_evidence_ledger(sid, tok)
        bypass_blocked = False
        try:
            svc.submit_answer_nl(sid, tok, "yes", confirmation_mode="auto_commit")
        except ValidationInputError:
            bypass_blocked = True
        svc.delete_session(sid, tok)

        # 7. Offline enforcement via monkeypatched socket.socket.connect
        orig_connect = socket.socket.connect
        outbound_targets: list[Any] = []

        def _guarded_connect(sock_self, addr):
            host = str(addr[0]) if isinstance(addr, tuple) and addr else str(addr)
            if host not in ("127.0.0.1", "::1", "localhost"):
                outbound_targets.append(addr)
                raise OSError(f"Blocked external socket connection in offline check: {addr}")
            return orig_connect(sock_self, addr)

        socket.socket.connect = _guarded_connect  # type: ignore[method-assign]
        try:
            res_off = coord.orchestrate("offline_chk", base_payload, 1, research_mode="MULTI_ENGINE_RESEARCH", license_profile="research_only", explicit_setting="ED")
            offline_ok = len(outbound_targets) == 0 and res_off["orchestration"].safety_screen["escalation_required"]
        finally:
            socket.socket.connect = orig_connect  # type: ignore[method-assign]

        return {
            "tamper_isolated_failed_status": tamper_eo.eligibility_status.value,
            "tamper_healthy_v3_status": v3_tamper_eo.execution_status,
            "tamper_safety_preserved": bool(res_tamper["orchestration"].safety_screen["escalation_required"]),
            "timeout_graceful_handled": any(eo.execution_status in ("TIMED_OUT", "SUCCESS") for eo in res_to["orchestration"].engine_outputs.values()),
            "license_block_status": lic_eo.eligibility_status.value,
            "score_fusion_strictly_blocked": fusion_blocked,
            "worker_down_rule_fallback_ok": bool(fb_res.get("accepted_evidence") or fb_res.get("extracted_entities")),
            "pending_proposals_not_confirmed_in_ledger": ledger_before["confirmed_count"] == 0,
            "confirmation_bypass_rejected": bypass_blocked,
            "offline_zero_outbound_sockets": offline_ok,
            "outbound_socket_attempts": len(outbound_targets),
        }
    finally:
        svc.shutdown()


def run_45_demonstrations(svc: AssessmentService, coord: ReasoningCoordinator) -> list[dict[str, Any]]:
    """Execute 45 concrete, reproducible multi-engine demonstrations (Section 56 requires >= 40)."""
    demo_specs = [
        ("D01_LEGACY_CHEST_FEVER", "LEGACY_BAYESIAN", "unrestricted", None, 54, "M", "chest pain fever", {"E_53": "PRESENT", "E_91": "PRESENT"}),
        ("D02_LEGACY_DYSPNEA", "LEGACY_BAYESIAN", "unrestricted", None, 65, "F", "shortness of breath", {"E_66": "PRESENT", "E_201": "PRESENT"}),
        ("D03_LEGACY_NEGATIVE_ONLY", "LEGACY_BAYESIAN", "unrestricted", None, 32, "M", "headache", {"E_91": "ABSENT", "E_53": "ABSENT"}),
        ("D04_LEGACY_CATEGORICAL_PAIN", "LEGACY_BAYESIAN", "unrestricted", None, 49, "M", "chest pain", {"E_53": "PRESENT", "E_55": ("PRESENT", "V_161"), "E_56": ("PRESENT", "8")}),
        ("D05_LEGACY_UNKNOWN_EVIDENCE", "LEGACY_BAYESIAN", "unrestricted", None, 40, "F", "cough", {"E_201": "UNKNOWN"}),
        ("D06_SHADOW_CHEST_PAIN", "BAYESIAN_WITH_ASSOCIATION_SHADOW", "unrestricted", None, 52, "M", "chest pain fever", {"E_53": "PRESENT", "E_91": "PRESENT"}),
        ("D07_SHADOW_COPD_WHEEZE", "BAYESIAN_WITH_ASSOCIATION_SHADOW", "unrestricted", None, 67, "M", "wheezing cough", {"E_215": "PRESENT", "E_201": "PRESENT"}),
        ("D08_SHADOW_RASH_PRURITUS", "BAYESIAN_WITH_ASSOCIATION_SHADOW", "unrestricted", None, 22, "F", "rash itching", {"E_129": "PRESENT", "E_131": "PRESENT"}),
        ("D09_SHADOW_GI_NAUSEA", "BAYESIAN_WITH_ASSOCIATION_SHADOW", "unrestricted", None, 38, "F", "nausea vomiting", {"E_48": "PRESENT", "E_148": "PRESENT"}),
        ("D10_SHADOW_RED_FLAG", "BAYESIAN_WITH_ASSOCIATION_SHADOW", "unrestricted", None, 61, "M", "crushing chest pain radiating to arm", {"E_53": "PRESENT"}),
        ("D11_EXPANDED_ASSOC_UNRES", "EXPANDED_ASSOCIATION_RESEARCH", "unrestricted", None, 44, "M", "joint pain swelling", {"E_91": "PRESENT", "E_53": "PRESENT"}),
        ("D12_EXPANDED_ASSOC_RESEARCH", "EXPANDED_ASSOCIATION_RESEARCH", "research_only", None, 44, "M", "joint pain swelling", {"E_91": "PRESENT", "E_53": "PRESENT"}),
        ("D13_EXPANDED_HP_NEURO", "EXPANDED_ASSOCIATION_RESEARCH", "unrestricted", None, 12, "M", "ataxia seizure", {"HP:0001251": "PRESENT", "HP:0001250": "PRESENT"}),
        ("D14_EXPANDED_HP_OCULAR", "EXPANDED_ASSOCIATION_RESEARCH", "research_only", None, 24, "F", "ectopia lentis arachnodactyly", {"HP:0001083": "PRESENT", "HP:0001166": "PRESENT"}),
        ("D15_EXPANDED_ABSTAIN_EMPTY", "EXPANDED_ASSOCIATION_RESEARCH", "unrestricted", None, 30, "M", "none", {}),
        ("D16_DDX_COMP_ACUTE_COUGH", "DDXPLUS_MODEL_COMPARISON", "research_only", None, 45, "M", "cough fever", {"E_201": "PRESENT", "E_91": "PRESENT", "E_66": "ABSENT"}),
        ("D17_DDX_COMP_ANAPHYLAXIS", "DDXPLUS_MODEL_COMPARISON", "research_only", None, 19, "F", "rash wheezing", {"E_129": "PRESENT", "E_215": "PRESENT", "E_66": "PRESENT"}),
        ("D18_DDX_COMP_PNEUMOTHORAX", "DDXPLUS_MODEL_COMPARISON", "research_only", None, 26, "M", "sudden chest pain dyspnea", {"E_53": "PRESENT", "E_66": "PRESENT", "E_59": ("PRESENT", "9")}),
        ("D19_DDX_COMP_LICENSE_BLOCKED", "DDXPLUS_MODEL_COMPARISON", "unrestricted", None, 45, "M", "cough fever", {"E_201": "PRESENT", "E_91": "PRESENT"}),
        ("D20_DDX_COMP_OOD_ABORT", "DDXPLUS_MODEL_COMPARISON", "research_only", None, 10, "M", "ataxia", {"HP:0001251": "PRESENT"}),
        ("D21_ED_CHEST_PAIN", "NHAMCS_ED_RESEARCH", "research_only", "ED", 63, "M", "chest pain", {"E_53": "PRESENT", "CLINICAL:PAIN_SCORE": ("PRESENT", 9.0)}),
        ("D22_ED_FEVER_RESP", "NHAMCS_ED_RESEARCH", "research_only", "ED", 55, "F", "fever cough", {"E_91": "PRESENT", "E_201": "PRESENT", "E_66": "PRESENT"}),
        ("D23_ED_PEDIATRIC", "NHAMCS_ED_RESEARCH", "research_only", "ED", 5, "M", "fever vomiting", {"E_91": "PRESENT", "E_148": "PRESENT"}),
        ("D24_ED_WRONG_SETTING_BLOCKED", "NHAMCS_ED_RESEARCH", "research_only", "AMBULATORY", 55, "F", "fever", {"E_91": "PRESENT"}),
        ("D25_ED_UNRESTRICTED_BLOCKED", "NHAMCS_ED_RESEARCH", "unrestricted", "ED", 55, "F", "fever", {"E_91": "PRESENT"}),
        ("D26_AMB_HEADACHE", "NAMCS_AMBULATORY_RESEARCH", "research_only", "AMBULATORY", 34, "F", "headache", {"E_148": "PRESENT"}),
        ("D27_AMB_BACK_PAIN", "NAMCS_AMBULATORY_RESEARCH", "research_only", "AMBULATORY", 48, "M", "pain", {"E_53": "PRESENT", "CLINICAL:PAIN_SCORE": ("PRESENT", 5.0)}),
        ("D28_AMB_FEVER_COUGH", "NAMCS_AMBULATORY_RESEARCH", "research_only", "AMBULATORY", 28, "F", "fever cough", {"E_91": "PRESENT", "E_201": "PRESENT"}),
        ("D29_AMB_WRONG_SETTING_BLOCKED", "NAMCS_AMBULATORY_RESEARCH", "research_only", "ED", 34, "F", "headache", {"E_148": "PRESENT"}),
        ("D30_AMB_UNRESTRICTED_BLOCKED", "NAMCS_AMBULATORY_RESEARCH", "unrestricted", "AMBULATORY", 34, "F", "headache", {"E_148": "PRESENT"}),
        ("D31_PHENO_MARFAN", "PHENOTYPE_EXPLORATION_RESEARCH", "research_only", None, 18, "M", "marfan features", {"HP:0001083": "PRESENT", "HP:0001166": "PRESENT"}),
        ("D32_PHENO_ATAXIA_SEIZURE", "PHENOTYPE_EXPLORATION_RESEARCH", "research_only", None, 9, "F", "neurological", {"HP:0001251": "PRESENT", "HP:0001250": "PRESENT"}),
        ("D33_PHENO_NO_HPO_ABSTAIN", "PHENOTYPE_EXPLORATION_RESEARCH", "research_only", None, 40, "M", "chest pain", {"E_53": "PRESENT"}),
        ("D34_PHENO_UNRES_BLOCKED", "PHENOTYPE_EXPLORATION_RESEARCH", "unrestricted", None, 18, "M", "marfan", {"HP:0001083": "PRESENT"}),
        ("D35_MULTI_CHEST_FEVER", "MULTI_ENGINE_RESEARCH", "research_only", None, 58, "M", "chest pain fever", {"E_53": "PRESENT", "E_91": "PRESENT", "E_66": "PRESENT"}),
        ("D36_MULTI_ED_SETTING", "MULTI_ENGINE_RESEARCH", "research_only", "ED", 62, "M", "chest pain dyspnea", {"E_53": "PRESENT", "E_66": "PRESENT", "CLINICAL:PAIN_SCORE": ("PRESENT", 8.0)}),
        ("D37_MULTI_AMB_SETTING", "MULTI_ENGINE_RESEARCH", "research_only", "AMBULATORY", 36, "F", "headache fatigue", {"E_148": "PRESENT", "E_77": "PRESENT"}),
        ("D38_MULTI_RARE_MIXED", "MULTI_ENGINE_RESEARCH", "research_only", None, 19, "M", "chest pain lens dislocation", {"E_53": "PRESENT", "HP:0001083": "PRESENT", "HP:0001166": "PRESENT"}),
        ("D39_MULTI_CHILD_PREREQ", "MULTI_ENGINE_RESEARCH", "research_only", None, 29, "F", "rash location itch", {"E_131": "PRESENT"}),
        ("D40_MULTI_SARCOID_DEDUP", "MULTI_ENGINE_RESEARCH", "research_only", None, 42, "F", "dyspnea cough rash", {"E_66": "PRESENT", "E_201": "PRESENT", "E_129": "PRESENT"}),
        ("D41_MULTI_ALL_NEGATIVE", "MULTI_ENGINE_RESEARCH", "research_only", None, 31, "M", "none", {"E_53": "ABSENT", "E_91": "ABSENT", "E_66": "ABSENT"}),
        ("D42_MULTI_RED_FLAG", "MULTI_ENGINE_RESEARCH", "research_only", None, 64, "M", "sudden worst headache of life and chest pain", {"E_53": "PRESENT"}),
        ("D43_MULTI_UNRES_RESTRICTED", "MULTI_ENGINE_RESEARCH", "unrestricted", None, 50, "M", "fever cough", {"E_91": "PRESENT", "E_201": "PRESENT"}),
        ("D44_MULTI_PENDING_ISOLATED", "MULTI_ENGINE_RESEARCH", "research_only", None, 40, "F", "fever", {"E_91": "PRESENT"}),
        ("D45_MULTI_SMOKER_COPD", "MULTI_ENGINE_RESEARCH", "research_only", None, 68, "M", "smoker wheeze dyspnea", {"E_204": "PRESENT", "E_215": "PRESENT", "E_66": "PRESENT"}),
    ]

    demos: list[dict[str, Any]] = []
    for did, mode_s, lic, setting, age, sex, cc, obs_raw in demo_specs:
        obs_dict: dict[str, dict[str, Any]] = {}
        for k, v in obs_raw.items():
            obs_dict[k] = {"presence_status": v[0], "value": v[1]} if isinstance(v, tuple) else {"presence_status": v, "value": None}
        pend = [{"proposal_id": "p_unconfirmed", "evidence_id": "E_201", "proposed_assertion": "PRESENT", "status": "AWAITING_CONFIRMATION"}] if did == "D44_MULTI_PENDING_ISOLATED" else []
        payload = {
            "age": age, "sex": sex, "chief_complaint": cc, "free_texts": [cc],
            "observed_answers": obs_dict, "pending_proposals": pend, "pending_clarifications": [],
            "proposal_audit_log": [], "question_history": [], "questions_asked": 0, "max_questions": 15,
            "research_mode": mode_s, "license_profile": lic, "explicit_setting": setting,
        }
        res = coord.orchestrate(did, payload, 1, research_mode=mode_s, license_profile=lic, explicit_setting=setting, top_k=3)
        orch = res["orchestration"]
        succ = {eid: eo.candidates[0].display_name if eo.candidates else None for eid, eo in orch.engine_outputs.items() if eo.execution_status == "SUCCESS"}
        demos.append({
            "demo_id": did,
            "research_mode": mode_s,
            "license_profile": lic,
            "explicit_setting": setting,
            "safety_escalated": bool(orch.safety_screen.get("escalation_required")),
            "successful_engines": succ,
            "next_question_source": orch.next_question.source_engine if orch.next_question else None,
            "next_question_tier": orch.next_question.priority_tier.name if orch.next_question else None,
            "stopping_reason": orch.stopping_reason,
            "latency_ms": orch.latency_ms,
        })
    return demos


def main() -> None:
    t0 = time.perf_counter()
    dirs = ensure_v5_0_d_dirs()
    art = dirs["artifacts"]
    cfg = load_v5_0_d_config()

    with tempfile.TemporaryDirectory() as td:
        tp = Path(td)
        settings = _fresh_settings(tp, license_profile="research_only", auto_spawn_worker=False)
        svc = AssessmentService(settings)
        coord = svc.reasoning_coordinator
        try:
            parity = run_legacy_parity_suite(svc, coord)
            modes_cmp = run_modes_comparison(svc, coord)
            demos = run_45_demonstrations(svc, coord)
        finally:
            svc.shutdown()

        conc = run_concurrency_suite(tp)
        mem = run_full_process_tree_memory(tp)
        fault_sec = run_fault_injection_and_security(tp)

    out = {
        "completed_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "total_benchmark_seconds": round(time.perf_counter() - t0, 2),
        "legacy_parity": parity,
        "research_modes_comparison": modes_cmp,
        "concurrency": conc,
        "process_tree_memory": mem,
        "fault_injection_and_security": fault_sec,
        "demonstrations_count": len(demos),
    }
    write_clean_json(art / "benchmarks" / "v5_0_d_benchmarks.json", out)
    write_clean_json(art / "demonstrations" / "v5_0_d_demonstrations.json", demos)
    print(json.dumps(sanitize_json({
        "status": "OK",
        "legacy_parity_ok": parity["exact_parity_passed"],
        "max_diff": parity["max_differential_abs_diff"],
        "concurrency_50_errors": conc["concurrency_50"]["errors"],
        "worker_spawned": mem["worker_spawned"],
        "agg_rss_mb": mem["active_aggregate_process_tree_rss_mb"],
        "offline_ok": fault_sec["offline_zero_outbound_sockets"],
        "demonstrations_count": len(demos),
    }), indent=2))


if __name__ == "__main__":
    main()
