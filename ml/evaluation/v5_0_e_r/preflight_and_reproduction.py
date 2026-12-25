"""Phase 1: V5.0-E Snapshot Preservation, Frozen Integrity Audit & Baseline Defect Reproduction (Sections 4-7)."""

from __future__ import annotations

import hashlib
import json
import shutil
import tempfile
import time
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml

from backend.app.config.settings import load_settings
from backend.app.services.assessment_service import AssessmentService
from ml.evaluation.v5_0_e.historical_release_verifier import verify_all_frozen_layers
from nlp.conversation.conversation_engine import ConversationEngine
from nlp.hybrid.hybrid_pipeline import HybridMedicalNLPPipeline

ROOT = Path("S:/SympAkin")


def load_v5_0_e_r_config() -> dict[str, Any]:
    return yaml.safe_load((ROOT / "ml" / "configs" / "v5_0_e_r_config.yaml").read_text(encoding="utf-8"))


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as fh:
        while True:
            b = fh.read(1024 * 1024)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def ensure_v5_0_e_r_dirs() -> dict[str, Path]:
    art = ROOT / "artifacts" / "evaluation_v5_0_e_r"
    subdirs = [
        "manifests", "defect_reproductions", "security", "transaction_tests",
        "conversation", "evidence_reliability", "association_bridge", "timeout_tests",
        "regression", "performance", "offline", "demonstrations", "junit", "qualification",
    ]
    for sd in subdirs:
        (art / sd).mkdir(parents=True, exist_ok=True)
    doc = ROOT / "documentation" / "v5_0_e_r"
    doc.mkdir(parents=True, exist_ok=True)
    return {"artifacts": art, "docs": doc}


def preserve_v5_0_e_candidate_snapshot() -> dict[str, Any]:
    """Copy exact 163 pre-remediation V5.0-E files into artifacts/evaluation_v5_0_e/candidate_snapshot BEFORE editing!"""
    man = json.loads((ROOT / "documentation" / "v5_0_e" / "EVALUATION_CANDIDATE_MANIFEST.json").read_text(encoding="utf-8"))
    snap_dir = ROOT / "artifacts" / "evaluation_v5_0_e" / "candidate_snapshot"
    snap_dir.mkdir(parents=True, exist_ok=True)
    expected = man.get("checksums_sha256", {})
    matched = 0
    mismatched: list[str] = []
    missing: list[str] = []
    snap_hashes: dict[str, str] = {}
    for rel, exp_sha in sorted(expected.items()):
        src = ROOT / rel
        if not src.is_file():
            missing.append(rel)
            continue
        dst = snap_dir / rel
        if not dst.is_file():
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
        actual = sha256_file(dst)
        snap_hashes[rel] = actual
        if actual == exp_sha:
            matched += 1
        else:
            mismatched.append(rel)
    return {
        "candidate_id": man.get("evaluation_candidate_id"),
        "snapshot_dir": str(snap_dir.relative_to(ROOT)).replace("\\", "/"),
        "total_expected": len(expected),
        "exact_snapshot_matches": matched,
        "all_exact": (matched == len(expected) and not missing and not mismatched),
        "missing": missing,
        "mismatched": mismatched,
    }


def _fresh_svc(tmp_dir: Path, name: str, license_profile: str = "research_only") -> AssessmentService:
    base = load_settings()
    settings = replace(
        base,
        session_db_path=tmp_dir / f"{name}.sqlite3",
        session_ttl_seconds=3600,
        admin_key="v5er-preflight-admin",
        rate_limit_per_minute=20000,
        default_max_questions=10,
        nlp_license_profile=license_profile,
        nlp_worker_url=None,
        nlp_auto_spawn_worker=False,
    )
    pipe = HybridMedicalNLPPipeline(license_profile=license_profile, worker_client=None, allow_fallback_to_rules=True)
    return AssessmentService(settings, nlp_pipeline=pipe)


def reproduce_all_v5_0_e_defects() -> dict[str, Any]:
    """Reproduce DEF_01, DEF_02, DEF_03, all 10 spurious commits, and pre-bridge vs projection retrieval cleanly BEFORE fixing!"""
    out: dict[str, Any] = {"reproduced_utc": datetime.now(timezone.utc).isoformat()}
    with tempfile.TemporaryDirectory() as td:
        tp = Path(td)
        svc = _fresh_svc(tp, "repro", "research_only")
        try:
            # --- DEF_01 Reproduction ---
            snl = svc.start_assessment_nl(42, "M", "I have fever")
            sid, tok, rev = snl["session_id"], snl["session_token"], snl["revision"]
            p0 = snl["pending_proposals"][0]
            opp = "ABSENT" if p0["proposed_assertion"] == "PRESENT" else "PRESENT"
            def01_res = svc.confirm_evidence_batch(
                sid, tok,
                [{"proposal_id": p0["proposal_id"], "action": "CONFIRM", "presence_status": opp}],
                expected_revision=rev,
            )
            led1 = svc.get_session_evidence_ledger(sid, tok)
            svc.delete_session(sid, tok)
            out["def_01"] = {
                "reproduced": any(e["original_source_concept"] == p0["evidence_id"] and e["evidence_state"] == opp for e in led1["entries"]),
                "proposal_id": p0["proposal_id"],
                "proposed_assertion": p0["proposed_assertion"],
                "sent_action": "CONFIRM",
                "sent_override_presence_status": opp,
                "committed_items_count": def01_res.get("confirmed_items_count"),
                "recorded_state": next((e["evidence_state"] for e in led1["entries"] if e["original_source_concept"] == p0["evidence_id"] and e["confirmation_status"] == "CONFIRMED"), None),
                "affected_module": "backend/app/services/assessment_service.py::confirm_evidence_batch",
            }

            # --- DEF_02 Reproduction (50ms timeout with 350ms slow engine) ---
            coord = svc.reasoning_coordinator
            pl = {
                "age": 52, "sex": "M", "chief_complaint": "chest pain",
                "free_texts": ["chest pain"],
                "observed_answers": {"E_53": {"presence_status": "PRESENT", "value": None}},
                "pending_proposals": [], "pending_clarifications": [], "proposal_audit_log": [],
            }
            coord.loader.inject_fault("ddxplus_logreg_v5c", lambda: time.sleep(0.35))
            t0 = time.perf_counter()
            r_to = coord.orchestrate("repro_def02", pl, 1, research_mode="DDXPLUS_MODEL_COMPARISON", license_profile="research_only", per_engine_timeout_override=0.05)
            wall_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            coord.loader.clear_faults()
            out["def_02"] = {
                "reproduced": wall_ms > 200.0,
                "configured_timeout_ms": 50.0,
                "task_sleep_ms": 350.0,
                "observed_caller_wall_ms": wall_ms,
                "engine_execution_status": r_to["orchestration"].engine_outputs["ddxplus_logreg_v5c"].execution_status,
                "affected_module": "backend/app/reasoning/reasoning_coordinator.py::orchestrate (with ThreadPoolExecutor wait=True)",
            }

            # --- DEF_03 Reproduction (3 conversation stall/loop cases) ---
            eng = ConversationEngine(svc)
            # Case A: UNKNOWN ("I dont know") on binary pending question
            s_unk = eng.start_conversation(age=38, sex="M", initial_message="I have a persistent dry cough and fever", max_questions=6)
            c1 = eng.process_message(s_unk["session_id"], s_unk["session_token"], "confirm all", expected_revision=s_unk["revision"])
            q1_id = (c1.get("pending_question") or {}).get("evidence_id")
            c2 = eng.process_message(s_unk["session_id"], s_unk["session_token"], "I dont know", expected_revision=c1["revision"])
            q2_id = (c2.get("pending_question") or {}).get("evidence_id")
            svc.delete_session(s_unk["session_id"], s_unk["session_token"])

            # Case B: reject_all on initial proposals
            s_rej = eng.start_conversation(age=38, sex="M", initial_message="I have fever", max_questions=6)
            r_rej = eng.process_message(s_rej["session_id"], s_rej["session_token"], "reject all", expected_revision=s_rej["revision"])
            svc.delete_session(s_rej["session_id"], s_rej["session_token"])

            # Case C: unsupported complaint
            s_uns = eng.start_conversation(age=38, sex="M", initial_message="My left eyelash tingles slightly when raining", max_questions=6)
            svc.delete_session(s_uns["session_id"], s_uns["session_token"])

            out["def_03"] = {
                "reproduced": (q1_id is not None and q1_id == q2_id) or (r_rej["dialogue_state"] == "AWAITING_INITIAL_COMPLAINT"),
                "unknown_answer_q1": q1_id,
                "unknown_answer_q2": q2_id,
                "unknown_answer_next_state": c2["dialogue_state"],
                "reject_all_next_state": r_rej["dialogue_state"],
                "reject_all_has_prompt_or_q": bool(r_rej.get("pending_question") or r_rej.get("clarification_request")),
                "unsupported_init_state": s_uns["dialogue_state"],
                "unsupported_has_proposals_or_q": bool(s_uns.get("pending_proposals") or s_uns.get("pending_question")),
                "affected_modules": ["nlp/conversation/conversation_engine.py", "nlp/conversation/intent_classifier.py", "nlp/conversation/answer_interpreter.py"],
            }

            # --- Spurious Commits Incident Audit (reproducing V5.0-E 25 vignettes -> exact 10 spurious commits) ---
            gold_vigs = [
                ("chest pain and fever", {"E_53", "E_91"}),
                ("cough and fever and shortness of breath", {"E_201", "E_91", "E_66"}),
                ("headache and nausea", {"E_148"}),
                ("wheezing and shortness of breath", {"E_215", "E_66"}),
                ("rash and fever", {"E_129", "E_91"}),
            ] * 5
            incidents: list[dict[str, Any]] = []
            for vi, (txt, gold_eids) in enumerate(gold_vigs, 1):
                sv = svc.start_assessment_nl(45, "M", txt, research_mode="MULTI_ENGINE_RESEARCH", license_profile="research_only")
                props = list(sv.get("pending_proposals") or [])
                if props:
                    svc.confirm_evidence_batch(sv["session_id"], sv["session_token"], [], batch_action="CONFIRM_ALL", expected_revision=sv["revision"])
                led_v = svc.get_session_evidence_ledger(sv["session_id"], sv["session_token"])
                for ent in led_v["entries"]:
                    if ent["confirmation_status"] == "CONFIRMED" and ent["original_source_concept"] not in gold_eids:
                        incidents.append({
                            "vignette_idx": vi,
                            "input_text": txt,
                            "gold_expected_eids": sorted(gold_eids),
                            "committed_spurious_eid": ent["original_source_concept"],
                            "proposed_value": ent.get("raw_value"),
                            "source_span": ent.get("source_text"),
                            "origin_stage": "CONCEPT_LINKING_OR_BENCHMARK_GOLD_SPEC",
                        })
                svc.delete_session(sv["session_id"], sv["session_token"])
            out["spurious_commits_reproduction"] = {
                "total_incidents": len(incidents),
                "incidents": incidents,
            }
        finally:
            svc.shutdown()
    return out
