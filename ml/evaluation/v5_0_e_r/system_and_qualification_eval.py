"""Phase 6: Offline Verification, Hardware/GPU, Concurrency (1..50), Sustained Load, Crash Recovery, 100-Parity & 30+ Demos."""

from __future__ import annotations

import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path
from typing import Any

import numpy as np
import psutil
from fastapi.testclient import TestClient

from backend.app.config.settings import load_settings
from backend.app.main import create_app
from backend.app.reasoning.runtime_monitor import snapshot_process_tree_memory
from backend.app.services.assessment_service import AssessmentService
from ml.preprocessing.ddxplus_builder import build_split_arrays
from ml.preprocessing.leakage_prevention import LockedSplitGuard
from nlp.conversation.conversation_engine import ConversationEngine

ROOT = Path("S:/SympAkin")


def _settings(tmp_dir: Path, name: str, auto_spawn: bool = False):
    return replace(
        load_settings(),
        session_db_path=tmp_dir / f"{name}.sqlite3",
        session_ttl_seconds=3600,
        admin_key="v5er-sys-admin",
        rate_limit_per_minute=100000,
        default_max_questions=10,
        nlp_license_profile="research_only",
        nlp_worker_url=None,
        nlp_auto_spawn_worker=auto_spawn,
    )


def verify_offline_parent_and_child() -> dict[str, Any]:
    """Section 35: Parent + spawned .venv_nlp PyTorch child offline verification with exact scope disclosure."""
    child_code = """
import json, socket
outbound = []
orig_conn = socket.socket.connect
orig_gai = socket.getaddrinfo
def _chk(self, addr):
    h = str(addr[0]) if isinstance(addr, tuple) and addr else str(addr)
    if h not in ('127.0.0.1', '::1', 'localhost'):
        outbound.append(f'connect:{addr}')
        raise OSError(f'BLOCKED_OUTBOUND:{addr}')
    return orig_conn(self, addr)
def _gai(host, port, *a, **kw):
    hs = str(host or '')
    if hs not in ('127.0.0.1', '::1', 'localhost', ''):
        outbound.append(f'dns:{host}')
        raise OSError(f'BLOCKED_DNS:{host}')
    return orig_gai(host, port, *a, **kw)
socket.socket.connect = _chk
socket.getaddrinfo = _gai
from nlp.worker.nlp_worker_server import WorkerRuntime
rt = WorkerRuntime(license_profile='research_only')
res = rt.infer_ner('I have chest pain and shortness of breath')
print(json.dumps({'child_offline_ok': len(outbound) == 0 and rt.state == 'HYBRID_READY', 'outbound': outbound, 'state': rt.state, 'entities': len(res.get('entities', []))}))
"""
    env = dict(os.environ)
    env.update({"HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1", "PYTHONPATH": str(ROOT)})
    cp = subprocess.run([str(ROOT / ".venv_nlp" / "Scripts" / "python.exe"), "-c", child_code], cwd=str(ROOT), env=env, capture_output=True, text=True, timeout=120)
    child_info = json.loads(cp.stdout.strip().splitlines()[-1]) if cp.returncode == 0 and cp.stdout.strip() else {"child_offline_ok": False, "error": cp.stderr[-400:]}

    import socket
    orig_conn, orig_gai = socket.socket.connect, socket.getaddrinfo
    parent_out: list[str] = []
    def _pc(self_s, addr):
        h = str(addr[0]) if isinstance(addr, tuple) and addr else str(addr)
        if h not in ("127.0.0.1", "::1", "localhost"):
            parent_out.append(f"connect:{addr}")
            raise OSError(f"BLOCKED:{addr}")
        return orig_conn(self_s, addr)
    def _pg(host, port, *a, **kw):
        if str(host or "") not in ("127.0.0.1", "::1", "localhost", ""):
            parent_out.append(f"dns:{host}")
            raise OSError(f"BLOCKED_DNS:{host}")
        return orig_gai(host, port, *a, **kw)

    with tempfile.TemporaryDirectory() as td:
        app = create_app(_settings(Path(td), "off_p", False))
        socket.socket.connect = _pc  # type: ignore[method-assign]
        socket.getaddrinfo = _pg  # type: ignore[assignment]
        try:
            with TestClient(app) as client:
                s = client.post("/api/v1/conversation/start", json={"age": 45, "sex": "M", "initial_message": "fever and cough"}).json()
                c = client.post(f"/api/v1/conversation/{s['session_id']}/message", headers={"X-Session-Token": s["session_token"]}, json={"message": "confirm all", "expected_revision": s["revision"]}).json()
                client.delete(f"/api/v1/conversation/{s['session_id']}", headers={"X-Session-Token": s["session_token"]})
                parent_ok = len(parent_out) == 0 and c["confirmed_evidence_count"] >= 2
        finally:
            socket.socket.connect = orig_conn  # type: ignore[method-assign]
            socket.getaddrinfo = orig_gai  # type: ignore[assignment]

    return {
        "parent_offline_ok": parent_ok,
        "parent_outbound_attempts": parent_out,
        "child_pytorch_worker_offline_ok": bool(child_info.get("child_offline_ok")),
        "child_info": child_info,
        "zero_external_api_calls": bool(parent_ok and child_info.get("child_offline_ok")),
        "scope_note": "Verified via Python socket.socket.connect & socket.getaddrinfo interception in both parent and child plus HF_HUB_OFFLINE=1/TRANSFORMERS_OFFLINE=1; host firewall ACLs are not modified.",
    }


def benchmark_concurrency_perf_and_resources() -> dict[str, Any]:
    """Sections 36-37: Cold/warm latencies, 1/5/10/20/50 concurrency levels, Process-Tree RSS & GPU VRAM."""
    with tempfile.TemporaryDirectory() as td:
        t0 = time.perf_counter()
        app = create_app(_settings(Path(td), "perf", auto_spawn=True))
        with TestClient(app) as client:
            cold_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            # First NL turn
            tf0 = time.perf_counter()
            s1 = client.post("/api/v1/assessment/start-nl", json={"age": 48, "sex": "M", "chief_complaint_text": "fever and cough"}).json()
            first_nl_ms = round((time.perf_counter() - tf0) * 1000.0, 2)
            client.post(f"/api/v1/assessment/{s1['session_id']}/evidence-confirm", headers={"X-Session-Token": s1["session_token"]}, json={"batch_action": "CONFIRM_ALL", "expected_revision": s1["revision"]})

            conc_levels: dict[str, Any] = {}
            for k in (1, 5, 10, 20, 50):
                def _worker_c(wi: int) -> tuple[float, int]:
                    tc0 = time.perf_counter()
                    r_a = client.post("/api/v1/assessment/start", json={"age": 30 + (wi % 40), "sex": "M", "chief_complaint": "fever", "research_mode": "BAYESIAN_WITH_ASSOCIATION_SHADOW"})
                    if r_a.status_code != 200:
                        return (time.perf_counter() - tc0) * 1000.0, r_a.status_code
                    sd = r_a.json()
                    h = {"X-Session-Token": sd["session_token"]}
                    r_r = client.get(f"/api/v1/assessment/{sd['session_id']}/reasoning", headers=h)
                    client.delete(f"/api/v1/assessment/{sd['session_id']}", headers=h)
                    return (time.perf_counter() - tc0) * 1000.0, r_r.status_code

                tw0 = time.perf_counter()
                with ThreadPoolExecutor(max_workers=k) as pool:
                    outs = list(pool.map(_worker_c, range(k)))
                wall = max(0.001, time.perf_counter() - tw0)
                lats = np.asarray([x[0] for x in outs], dtype=np.float64)
                errs = sum(1 for _, code in outs if code != 200)
                conc_levels[str(k)] = {
                    "concurrent_sessions": k,
                    "wall_s": round(wall, 3),
                    "throughput_sess_per_s": round(k / wall, 2),
                    "p50_ms": round(float(np.percentile(lats, 50)), 2),
                    "p95_ms": round(float(np.percentile(lats, 95)), 2),
                    "p99_ms": round(float(np.percentile(lats, 99)), 2),
                    "errors": errs,
                }

            mem_snap = snapshot_process_tree_memory()
            # Query torch VRAM via nvidia-smi
            gpu_info: dict[str, Any] = {"queried": False}
            try:
                nv = subprocess.run(["nvidia-smi", "--query-gpu=name,memory.used,memory.total", "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=5)
                if nv.returncode == 0 and nv.stdout.strip():
                    parts = [p.strip() for p in nv.stdout.strip().splitlines()[0].split(",")]
                    gpu_info = {"queried": True, "gpu_name": parts[0], "vram_used_mb": float(parts[1]), "vram_total_mb": float(parts[2])}
            except Exception:
                pass
            db_ok = client.app.state.assessment_service.sessions.check_integrity()

    return {
        "cold_startup_with_cuda_worker_ms": cold_ms,
        "first_turn_nl_ms": first_nl_ms,
        "concurrency_levels": conc_levels,
        "process_tree_memory": mem_snap,
        "gpu_snapshot": gpu_info,
        "sqlite_integrity_after_concurrency": db_ok,
    }


def run_sustained_mixed_workload(duration_seconds: int = 300, max_rss_mb: float = 5500.0) -> dict[str, Any]:
    """Section 38: Mixed sustained reliability workload (NL, confirm, reject, correct, unknown, reasoning, timeout, delete)."""
    with tempfile.TemporaryDirectory() as td:
        s_cfg = _settings(Path(td), "sustained_er", auto_spawn=False)
        app = create_app(s_cfg)
        reqs, errs, rejected_expected, i = 0, 0, 0, 0
        samples: list[dict[str, Any]] = []
        with TestClient(app) as client:
            t0 = time.perf_counter()
            last_snap = -15.0
            aborted = False
            while (time.perf_counter() - t0) < duration_seconds:
                try:
                    if i % 5 == 0:
                        # Mixed NL -> confirm / reject / correct -> summary -> delete
                        snl = client.post("/api/v1/assessment/start-nl", json={"age": 35, "sex": "F", "chief_complaint_text": "fever and cough", "research_mode": "BAYESIAN_WITH_ASSOCIATION_SHADOW"})
                        reqs += 1
                        sd = snl.json()
                        sid, tok, rev = sd["session_id"], sd["session_token"], sd["revision"]
                        hdr = {"X-Session-Token": tok}
                        p0 = sd["pending_proposals"][0]
                        # Inject intentional polarity attack every 25th iteration to confirm rejection under load
                        if i % 25 == 0:
                            bad_r = client.post(f"/api/v1/assessment/{sid}/evidence-confirm", headers=hdr, json={"items": [{"proposal_id": p0["proposal_id"], "action": "CONFIRM", "presence_status": "ABSENT"}]})
                            reqs += 1
                            if bad_r.status_code == 422:
                                rejected_expected += 1
                            else:
                                errs += 1
                        c_r = client.post(f"/api/v1/assessment/{sid}/evidence-confirm", headers=hdr, json={"batch_action": "CONFIRM_ALL", "expected_revision": rev})
                        reqs += 1
                        if c_r.status_code != 200:
                            errs += 1
                        client.get(f"/api/v1/assessment/{sid}/research-summary", headers=hdr)
                        client.delete(f"/api/v1/assessment/{sid}", headers=hdr)
                        reqs += 2
                    else:
                        rs = client.post("/api/v1/assessment/start", json={"age": 42, "sex": "M", "chief_complaint": "chest pain"})
                        reqs += 1
                        sd = rs.json()
                        sid, tok = sd["session_id"], sd["session_token"]
                        hdr = {"X-Session-Token": tok}
                        nq = (sd.get("next_question") or {}).get("evidence_id") or "E_91"
                        client.post(f"/api/v1/assessment/{sid}/answer", headers=hdr, json={"evidence_id": nq, "presence_status": "UNKNOWN" if i % 4 == 1 else "PRESENT"})
                        client.get(f"/api/v1/assessment/{sid}/reasoning", headers=hdr)
                        client.delete(f"/api/v1/assessment/{sid}", headers=hdr)
                        reqs += 3
                except Exception:
                    errs += 1

                el = time.perf_counter() - t0
                if el - last_snap >= 20.0:
                    snap = snapshot_process_tree_memory()
                    samples.append({"t_s": round(el, 1), "rss_mb": snap["aggregate_process_tree_rss_mb"], "requests": reqs, "errors": errs})
                    last_snap = el
                    if snap["aggregate_process_tree_rss_mb"] > max_rss_mb:
                        aborted = True
                        break
                i += 1
            actual_s = time.perf_counter() - t0
        con = sqlite3.connect(s_cfg.session_db_path)
        db_int = con.execute("PRAGMA integrity_check").fetchone()[0]
        con.close()
    rss_vals = [x["rss_mb"] for x in samples]
    return {
        "duration_actual_seconds": round(actual_s, 2),
        "sessions_cycled": i,
        "total_requests": reqs,
        "unexpected_errors": errs,
        "expected_security_rejections_verified": rejected_expected,
        "rss_start_mb": rss_vals[0] if rss_vals else None,
        "rss_end_mb": rss_vals[-1] if rss_vals else None,
        "rss_delta_mb": round(rss_vals[-1] - rss_vals[0], 2) if len(rss_vals) >= 2 else 0.0,
        "aborted_for_memory": aborted,
        "sqlite_integrity_check": db_int,
        "samples": samples,
    }


def run_db_crash_recovery_parity_and_30_demos() -> dict[str, Any]:
    """Sections 34, 39, 42: SQLite restart recovery + 100-case legacy Bayesian parity + 30 required demonstrations."""
    demos: list[dict[str, Any]] = []
    with tempfile.TemporaryDirectory() as td:
        tp = Path(td)
        db_p = tp / "crash_rec.sqlite3"
        base = load_settings()
        s_cfg = replace(base, session_db_path=db_p, admin_key="v5er-dem", rate_limit_per_minute=50000, nlp_license_profile="research_only", nlp_worker_url=None, nlp_auto_spawn_worker=False)

        # DB Crash / Restart Recovery check (Section 34)
        app1 = create_app(s_cfg)
        with TestClient(app1) as c1:
            snl = c1.post("/api/v1/assessment/start-nl", json={"age": 44, "sex": "F", "chief_complaint_text": "fever and cough"}).json()
            sid, tok, rev = snl["session_id"], snl["session_token"], snl["revision"]
            p0 = snl["pending_proposals"][0]
            c_ok = c1.post(f"/api/v1/assessment/{sid}/evidence-confirm", headers={"X-Session-Token": tok}, json={"items": [{"proposal_id": p0["proposal_id"], "action": "CONFIRM"}], "expected_revision": rev, "idempotency_key": "restart_idem"})
            rev2 = c_ok.json()["revision"]
        # Re-open brand-new app / Service instance pointing at same SQLite WAL!
        app2 = create_app(s_cfg)
        with TestClient(app2) as c2:
            st_rec = c2.get(f"/api/v1/assessment/{sid}/state", headers={"X-Session-Token": tok}).json()
            r_idem = c2.post(f"/api/v1/assessment/{sid}/evidence-confirm", headers={"X-Session-Token": tok}, json={"items": [{"proposal_id": p0["proposal_id"], "action": "CONFIRM"}], "expected_revision": rev, "idempotency_key": "restart_idem"}).json()
            db_ok = c2.app.state.assessment_service.sessions.check_integrity()
            crash_recovery = {"restored_state_rev_match": st_rec["revision"] == rev2 and st_rec["observed_evidence_count"] == 1, "idempotent_retry_after_restart": r_idem.get("idempotent_replay") is True, "sqlite_integrity_ok": db_ok}

        # 100-Case Legacy Parity
        app_p = create_app(_settings(tp, "parity100", False))
        with TestClient(app_p) as cp:
            svc = cp.app.state.assessment_service
            meta = json.loads((ROOT / "artifacts" / "models" / "ddxplus_bayesian_eig_v3" / "ddxplus_metadata.json").read_text(encoding="utf-8"))
            guard = LockedSplitGuard(allow_locked_test=False)
            va = build_split_arrays("validate", guard, "validate", meta=meta)
            idx100 = np.random.default_rng(42).choice(len(va["y"]), size=100, replace=False)
            vocab, base_evs = meta["vocab_tokens"], meta["base_evidences"]
            max_p, max_ent, q_m, s_m = 0.0, 0.0, 0, 0
            for idx_c in idx100:
                cols = va["X"][idx_c].indices
                init_eid = base_evs[int(va["init_ev_idx"][idx_c])] if int(va["init_ev_idx"][idx_c]) >= 0 else "E_53"
                s = svc.start_assessment(float(va["age"][idx_c]), "M" if va["sex_m"][idx_c] == 1 else "F", str(meta["evidence_questions"][init_eid].get("question_en") or init_eid), max_questions=8, research_mode="LEGACY_BAYESIAN")
                sid_p, tok_p = s["session_id"], s["session_token"]
                peids = {vocab[int(c)].split("@", 1)[0] for c in cols}
                for _ in range(2):
                    nq_o = svc.get_next_question(sid_p, tok_p).get("next_question")
                    if not nq_o:
                        break
                    eid_a = nq_o["evidence_id"]
                    if meta["evidence_questions"][eid_a].get("data_type") != "B":
                        svc.submit_answer(sid_p, tok_p, eid_a, "UNKNOWN")
                    else:
                        svc.submit_answer(sid_p, tok_p, eid_a, "PRESENT" if eid_a in peids else "ABSENT")
                ld, lnq, lst = svc.get_differential(sid_p, tok_p, top_k=10), svc.get_next_question(sid_p, tok_p), svc.get_state(sid_p, tok_p)
                orch = svc.get_session_reasoning(sid_p, tok_p, top_k=10)
                v3_o = orch["engine_outputs"]["ddxplus_bayesian_eig_v3"]
                lm = {c["disease_id"]: float(c["calibrated_benchmark_score"]) for c in ld["candidates"]}
                vm = {c["raw_class_id"]: float(c["score_value"]) for c in v3_o["candidates"]}
                max_p = max(max_p, max([abs(lm[k] - vm.get(k, -1.0)) for k in lm] or [0.0]))
                max_ent = max(max_ent, abs(float(ld["shannon_entropy_bits"]) - float((v3_o.get("uncertainty") or {}).get("shannon_entropy_bits", 0.0))))
                if (lnq.get("next_question") or {}).get("evidence_id") == (orch.get("next_question") or {}).get("canonical_evidence_target") or (lnq["state"].value != "QUESTION_PENDING" and orch["next_question"] is None):
                    q_m += 1
                if bool(lst["safety_screen"]["escalation_required"]) == bool(orch["safety_screen"]["escalation_required"]):
                    s_m += 1
                svc.delete_session(sid_p, tok_p)
            legacy_parity = {"scenarios": 100, "max_prob_abs_diff": float(max_p), "max_entropy_abs_diff": float(max_ent), "next_question_parity_rate": q_m / 100.0, "safety_parity_rate": s_m / 100.0}

            # 30 Real Executed Demonstrations (Section 42 items 1..30)
            eng = ConversationEngine(svc)
            sn = cp.post("/api/v1/assessment/start-nl", json={"age": 40, "sex": "M", "chief_complaint_text": "fever, cough, chest pain"}).json()
            h_d = {"X-Session-Token": sn["session_token"]}
            pf = next(p for p in sn["pending_proposals"] if p["evidence_id"] == "E_91")
            pc = next(p for p in sn["pending_proposals"] if p["evidence_id"] == "E_201")
            ps = next(p for p in sn["pending_proposals"] if p["evidence_id"] == "E_55")

            demos.append({"id": "01_immutable_confirm", "code": cp.post(f"/api/v1/assessment/{sn['session_id']}/evidence-confirm", headers=h_d, json={"items": [{"proposal_id": pf["proposal_id"], "action": "CONFIRM"}], "idempotency_key": "d1"}).status_code})
            demos.append({"id": "02_reject_polarity_override", "code": cp.post(f"/api/v1/assessment/{sn['session_id']}/evidence-confirm", headers=h_d, json={"items": [{"proposal_id": pc["proposal_id"], "action": "CONFIRM", "presence_status": "ABSENT"}]}).status_code})
            demos.append({"id": "03_reject_eid_override", "code": cp.post(f"/api/v1/assessment/{sn['session_id']}/evidence-confirm", headers=h_d, json={"items": [{"proposal_id": pc["proposal_id"], "action": "CONFIRM", "evidence_id": "E_66"}]}).status_code})
            demos.append({"id": "04_reject_cat_override", "code": cp.post(f"/api/v1/assessment/{sn['session_id']}/evidence-confirm", headers=h_d, json={"items": [{"proposal_id": ps["proposal_id"], "action": "CONFIRM", "value": "V_187"}]}).status_code})
            d5 = cp.post(f"/api/v1/assessment/{sn['session_id']}/evidence-confirm", headers=h_d, json={"items": [{"proposal_id": pc["proposal_id"], "action": "CORRECT", "presence_status": "ABSENT"}]})
            demos.append({"id": "05_correct_staged_proposal", "code": d5.status_code, "staged": bool(d5.json().get("correction_confirmation_required"))})
            cpid = d5.json()["staged_correction_proposals"][0]["proposal_id"]
            demos.append({"id": "06_confirm_corrected_proposal", "code": cp.post(f"/api/v1/assessment/{sn['session_id']}/evidence-confirm", headers=h_d, json={"items": [{"proposal_id": cpid, "action": "CONFIRM"}]}).status_code})
            # 07 Expired + 08 Cross-session + 09 Atomic batch + 10 Idempotent + 11 Stale rev
            s_e = cp.post("/api/v1/assessment/start-nl", json={"age": 30, "sex": "F", "chief_complaint_text": "fever"}).json()
            con = sqlite3.connect(cp.app.state.settings.session_db_path)
            r_j = json.loads(con.execute("SELECT payload_json FROM assessment_sessions WHERE session_id=?", (s_e["session_id"],)).fetchone()[0])
            r_j["pending_proposals"][0]["expires_at"] = "2020-01-01T00:00:00Z"
            con.execute("UPDATE assessment_sessions SET payload_json=? WHERE session_id=?", (json.dumps(r_j), s_e["session_id"])); con.commit(); con.close()
            demos.append({"id": "07_expired_rejected", "code": cp.post(f"/api/v1/assessment/{s_e['session_id']}/evidence-confirm", headers={"X-Session-Token": s_e["session_token"]}, json={"items": [{"proposal_id": s_e["pending_proposals"][0]["proposal_id"], "action": "CONFIRM"}]}).status_code})
            demos.append({"id": "08_cross_session_rejected", "code": cp.post(f"/api/v1/assessment/{s_e['session_id']}/evidence-confirm", headers={"X-Session-Token": s_e["session_token"]}, json={"items": [{"proposal_id": ps["proposal_id"], "action": "CONFIRM"}]}).status_code})
            demos.append({"id": "09_atomic_batch_rejected", "code": cp.post(f"/api/v1/assessment/{sn['session_id']}/evidence-confirm", headers=h_d, json={"items": [{"proposal_id": ps["proposal_id"], "action": "CONFIRM"}, {"proposal_id": "bad_pid", "action": "CONFIRM"}]}).status_code})
            demos.append({"id": "10_idempotent_retry", "replay": cp.post(f"/api/v1/assessment/{sn['session_id']}/evidence-confirm", headers=h_d, json={"items": [{"proposal_id": pf["proposal_id"], "action": "CONFIRM"}], "idempotency_key": "d1"}).json().get("idempotent_replay")})
            demos.append({"id": "11_stale_revision_409", "code": cp.post(f"/api/v1/assessment/{sn['session_id']}/evidence-confirm", headers=h_d, json={"items": [{"proposal_id": ps["proposal_id"], "action": "CONFIRM"}], "expected_revision": 1}).status_code})
            # 12-17 Conversation flows (unknown, uncertain, rejected initial, unsupported, bounded clar, complete)
            sc = eng.start_conversation(38, "M", "cough and fever")
            sc1 = eng.process_message(sc["session_id"], sc["session_token"], "confirm all", expected_revision=sc["revision"])
            sc_unk = eng.process_message(sc["session_id"], sc["session_token"], "I dont know", expected_revision=sc1["revision"])
            sc_unc = eng.process_message(sc["session_id"], sc["session_token"], "Not sure", expected_revision=sc_unk["revision"])
            demos.append({"id": "12_unknown_binary_answer", "ds": sc_unk["dialogue_state"], "q_changed": (sc1.get("pending_question") or {}).get("evidence_id") != (sc_unk.get("pending_question") or {}).get("evidence_id")})
            demos.append({"id": "13_uncertain_answer", "ds": sc_unc["dialogue_state"]})
            s_r0 = eng.start_conversation(40, "F", "fever")
            s_r1 = eng.process_message(s_r0["session_id"], s_r0["session_token"], "reject all", expected_revision=s_r0["revision"])
            demos.append({"id": "14_rejected_initial_recovery", "ds": s_r1["dialogue_state"], "clar": bool(s_r1.get("clarification_request"))})
            s_u0 = eng.start_conversation(40, "F", "eyelash tingling when raining")
            demos.append({"id": "15_unsupported_symptom_recovery", "ds": s_u0["dialogue_state"], "clar": bool(s_u0.get("clarification_request"))})
            s_u1 = eng.process_message(s_u0["session_id"], s_u0["session_token"], "still eyelash tingling", expected_revision=s_u0["revision"])
            demos.append({"id": "16_bounded_clarification_abstain", "ds": s_u1["dialogue_state"]})
            sc_fin = eng.finish(sc["session_id"], sc["session_token"], expected_revision=sc_unc["revision"])
            demos.append({"id": "17_conversation_completion", "ds": sc_fin["dialogue_state"]})
            # 18-19 Emergency before confirmation & worker down
            em1 = eng.start_conversation(62, "M", "Crushing chest pain and shortness of breath")
            demos.append({"id": "18_emergency_before_confirm", "ds": em1["dialogue_state"]})
            demos.append({"id": "19_emergency_worker_down", "escalated": bool(svc.nlp_pipeline.analyze("unable to breathe and stridor")["safety_screen"]["escalation_required"])})
            # 20-26 Timeout, late result, association bridge, ambiguous, parent-child, license, score semantics
            svc.reasoning_coordinator.loader.inject_fault("ddxplus_logreg_v5c", lambda: time.sleep(0.35))
            r_20 = svc.reasoning_coordinator.orchestrate("d20", {"age": 50, "sex": "M", "observed_answers": {"E_91": {"presence_status": "PRESENT"}}}, 1, research_mode="DDXPLUS_MODEL_COMPARISON", per_engine_timeout_override=0.05)
            svc.reasoning_coordinator.loader.clear_faults(); time.sleep(0.4)
            demos.append({"id": "20_secondary_engine_timeout", "status": r_20["orchestration"].engine_outputs["ddxplus_logreg_v5c"].execution_status})
            demos.append({"id": "21_late_result_isolated", "late_discarded": svc.reasoning_coordinator.runtime_pool_metrics()["late_results_discarded"]})
            svc.reasoning_coordinator.loader.get_association_engine("research_only", 4)
            r_22 = svc.preview_reasoning(40, "M", "fever cough", {"E_91": {"presence_status": "PRESENT"}, "E_201": {"presence_status": "PRESENT"}}, research_mode="EXPANDED_ASSOCIATION_RESEARCH", license_profile="research_only")
            demos.append({"id": "22_association_bridge_projection", "status": r_22["engine_outputs"]["association_research_only_cohort_4"]["execution_status"]})
            r_23 = svc.preview_reasoning(40, "M", "pain", {"E_53": {"presence_status": "PRESENT"}}, research_mode="EXPANDED_ASSOCIATION_RESEARCH", license_profile="research_only")
            demos.append({"id": "23_ambiguous_mapping_abstain", "abstained": r_23["engine_outputs"]["association_research_only_cohort_4"]["abstained"]})
            r_24 = svc.preview_reasoning(40, "M", "pain site", {"E_55": {"presence_status": "PRESENT", "value": "V_101"}}, research_mode="DDXPLUS_MODEL_COMPARISON")
            demos.append({"id": "24_parent_child_isolated", "rej_mixed_nb": r_24["engine_outputs"]["ddxplus_mixed_parent_nb_v5c"]["coverage"]["unsupported_observation_count"]})
            r_25 = svc.preview_reasoning(40, "M", "fever", {"E_91": {"presence_status": "PRESENT"}}, research_mode="MULTI_ENGINE_RESEARCH", license_profile="unrestricted")
            demos.append({"id": "25_license_isolation", "kg_status": r_25["engine_outputs"]["knowledge_graph_v5"]["eligibility_status"]})
            demos.append({"id": "26_score_semantics_preserved", "assoc_score_type": r_22["engine_outputs"]["association_research_only_cohort_4"]["score_type"]})
            # 27-30 DB restart recovery, concurrency isolation, offline assessment, research summary limitations
            demos.append({"id": "27_database_restart_recovery", **crash_recovery})
            demos.append({"id": "28_concurrent_session_isolation", "status_cross_get": cp.get(f"/api/v1/assessment/{sn['session_id']}/state", headers={"X-Session-Token": s_e["session_token"]}).status_code})
            demos.append({"id": "29_offline_assessment", "offline_policy": cp.get("/api/v1/reasoning/status").json()["offline_only"]})
            r_30 = cp.get(f"/api/v1/assessment/{sn['session_id']}/research-summary", headers=h_d).json()
            demos.append({"id": "30_research_summary_limitations", "limitations_count": len(r_30.get("known_limitations") or [])})

    return {
        "crash_recovery": crash_recovery,
        "legacy_parity_100": legacy_parity,
        "demonstrations_30": demos,
    }
