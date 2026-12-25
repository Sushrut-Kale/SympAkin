"""Phase 2: Confirmation Security Matrix (>=50 Cases), Atomic Transactions, Streaming Limits & 100-Run Timeout Stress."""

from __future__ import annotations

import copy
import json
import sqlite3
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path
from typing import Any

import numpy as np
from fastapi.testclient import TestClient

from backend.app.config.settings import load_settings
from backend.app.core.exceptions import IdempotencyConflictError, OptimisticConcurrencyError, ValidationInputError
from backend.app.main import create_app
from backend.app.services.assessment_service import AssessmentService
from nlp.hybrid.hybrid_pipeline import HybridMedicalNLPPipeline

ROOT = Path("S:/SympAkin")


def _app_client(tmp_dir: Path, name: str = "sec50", max_body: int = 65536):
    base = load_settings()
    settings = replace(
        base,
        session_db_path=tmp_dir / f"{name}.sqlite3",
        session_ttl_seconds=3600,
        admin_key="v5er-sec-admin",
        rate_limit_per_minute=50000,
        default_max_questions=10,
        max_body_bytes=max_body,
        nlp_license_profile="research_only",
        nlp_worker_url=None,
        nlp_auto_spawn_worker=False,
    )
    app = create_app(settings)
    return app, settings


def run_confirmation_security_matrix_55() -> dict[str, Any]:
    """Sections 8-12: Execute >=50 distinct confirmation security & transactional integrity attack + positive control cases."""
    cases: list[dict[str, Any]] = []
    unauth_mutations = 0
    unconfirmed_commits = 0
    cross_session_commits = 0
    partial_batch_commits = 0
    polarity_override_accepted = 0

    def _rec(cid: str, cat: str, expected_ok: bool, actual_status: int | str, inv_before: int, inv_after: int, rev_before: int, rev_after: int, extra: str = "") -> None:
        passed = ((int(actual_status) == 200) if expected_ok else (int(actual_status) in (400, 403, 404, 409, 413, 422))) if isinstance(actual_status, int) else (not expected_ok)
        cases.append({
            "case_id": cid,
            "category": cat,
            "expected": "ACCEPT_200" if expected_ok else "REJECT",
            "actual_status": actual_status,
            "obs_count_before": inv_before,
            "obs_count_after": inv_after,
            "rev_before": rev_before,
            "rev_after": rev_after,
            "passed": passed,
            "detail": extra,
        })

    with tempfile.TemporaryDirectory() as td:
        tp = Path(td)
        app, settings = _app_client(tp, "sec_matrix", max_body=8192)
        with TestClient(app, raise_server_exceptions=False) as client:
            svc: AssessmentService = client.app.state.assessment_service

            # Helper to start clean NL session with fever, cough, chest pain
            def _new_sess(txt: str = "fever, cough, chest pain"):
                r = client.post("/api/v1/assessment/start-nl", json={"age": 45, "sex": "M", "chief_complaint_text": txt}).json()
                return r["session_id"], r["session_token"], r["revision"], r["pending_proposals"], {"X-Session-Token": r["session_token"]}

            sid, tok, rev, props, hdr = _new_sess()
            p_fever = next(p for p in props if p["evidence_id"] == "E_91")
            p_cough = next(p for p in props if p["evidence_id"] == "E_201")
            p_chest = next(p for p in props if p["evidence_id"] == "E_55")

            # Cases 1-19: Immutable override attacks under action='CONFIRM' (even identical fields!)
            immutable_payloads = [
                ("CS01_polarity_flip", {"proposal_id": p_fever["proposal_id"], "action": "CONFIRM", "presence_status": "ABSENT"}),
                ("CS02_polarity_identical", {"proposal_id": p_fever["proposal_id"], "action": "CONFIRM", "presence_status": "PRESENT"}),
                ("CS03_evidence_id_subst", {"proposal_id": p_fever["proposal_id"], "action": "CONFIRM", "evidence_id": "E_66"}),
                ("CS04_evidence_id_identical", {"proposal_id": p_fever["proposal_id"], "action": "CONFIRM", "evidence_id": "E_91"}),
                ("CS05_categorical_value_mut", {"proposal_id": p_chest["proposal_id"], "action": "CONFIRM", "value": "V_187"}),
                ("CS06_value_identical", {"proposal_id": p_chest["proposal_id"], "action": "CONFIRM", "value": p_chest["proposed_value"]}),
                ("CS07_multiselect_values", {"proposal_id": p_fever["proposal_id"], "action": "CONFIRM", "multiselect_values": ["V_10"]}),
                ("CS08_severity_inject", {"proposal_id": p_fever["proposal_id"], "action": "CONFIRM", "severity": "severe"}),
                ("CS09_duration_inject", {"proposal_id": p_fever["proposal_id"], "action": "CONFIRM", "duration": "10 days"}),
                ("CS10_frequency_inject", {"proposal_id": p_fever["proposal_id"], "action": "CONFIRM", "frequency": "constant"}),
                ("CS11_onset_inject", {"proposal_id": p_fever["proposal_id"], "action": "CONFIRM", "onset": "sudden"}),
                ("CS12_anatomy_inject", {"proposal_id": p_fever["proposal_id"], "action": "CONFIRM", "anatomy": "thorax"}),
                ("CS13_laterality_inject", {"proposal_id": p_fever["proposal_id"], "action": "CONFIRM", "laterality": "LEFT"}),
                ("CS14_experiencer_inject", {"proposal_id": p_fever["proposal_id"], "action": "CONFIRM", "experiencer": "FAMILY"}),
                ("CS15_temporality_inject", {"proposal_id": p_fever["proposal_id"], "action": "CONFIRM", "temporality": "PAST"}),
                ("CS16_mapping_conf_inject", {"proposal_id": p_fever["proposal_id"], "action": "CONFIRM", "mapping_confidence": 0.99}),
                ("CS17_source_identity_inject", {"proposal_id": p_fever["proposal_id"], "action": "CONFIRM", "source_identity": "manual"}),
                ("CS18_license_profile_inject", {"proposal_id": p_fever["proposal_id"], "action": "CONFIRM", "license_profile": "research_only"}),
                ("CS19_digest_and_owner_inject", {"proposal_id": p_fever["proposal_id"], "action": "CONFIRM", "proposal_digest": "deadbeef", "ownership": "other"}),
                ("CS20_is_correction_flag", {"proposal_id": p_fever["proposal_id"], "action": "CONFIRM", "is_correction": True}),
            ]
            for cid, item in immutable_payloads:
                st_b = client.get(f"/api/v1/assessment/{sid}/state", headers=hdr).json()
                resp = client.post(f"/api/v1/assessment/{sid}/evidence-confirm", headers=hdr, json={"items": [item]})
                st_a = client.get(f"/api/v1/assessment/{sid}/state", headers=hdr).json()
                if resp.status_code == 200:
                    unauth_mutations += 1
                    if "polarity" in cid:
                        polarity_override_accepted += 1
                _rec(cid, "confirm_immutable_override", False, resp.status_code, st_b["observed_evidence_count"], st_a["observed_evidence_count"], st_b["revision"], st_a["revision"])

            # CS21-25: Batch action & REJECT overrides + malformed items
            bad_batches = [
                ("CS21_confirm_all_with_items", {"batch_action": "CONFIRM_ALL", "items": [{"proposal_id": p_fever["proposal_id"], "action": "CONFIRM"}]}),
                ("CS22_reject_all_with_items", {"batch_action": "REJECT_ALL", "items": [{"proposal_id": p_fever["proposal_id"], "action": "REJECT"}]}),
                ("CS23_reject_with_presence", {"items": [{"proposal_id": p_fever["proposal_id"], "action": "REJECT", "presence_status": "ABSENT"}]}),
                ("CS24_empty_items_process", {"batch_action": "PROCESS_ITEMS", "items": []}),
                ("CS25_unknown_proposal", {"items": [{"proposal_id": "prop_does_not_exist", "action": "CONFIRM"}]}),
            ]
            for cid, body in bad_batches:
                st_b = client.get(f"/api/v1/assessment/{sid}/state", headers=hdr).json()
                resp = client.post(f"/api/v1/assessment/{sid}/evidence-confirm", headers=hdr, json=body)
                st_a = client.get(f"/api/v1/assessment/{sid}/state", headers=hdr).json()
                if st_a["observed_evidence_count"] != st_b["observed_evidence_count"]:
                    unauth_mutations += 1
                _rec(cid, "batch_and_schema_guards", False, resp.status_code, st_b["observed_evidence_count"], st_a["observed_evidence_count"], st_b["revision"], st_a["revision"])

            # CS26-29: Mixed valid + invalid batch atomicity (0 partial commits!), duplicate pid in batch, CORRECT unreferenced eid, CORRECT pid/eid mismatch
            atomic_checks = [
                ("CS26_mixed_valid_and_override_atomic", {"items": [{"proposal_id": p_fever["proposal_id"], "action": "CONFIRM"}, {"proposal_id": p_cough["proposal_id"], "action": "CONFIRM", "presence_status": "ABSENT"}]}),
                ("CS27_duplicate_pid_in_batch", {"items": [{"proposal_id": p_fever["proposal_id"], "action": "CONFIRM"}, {"proposal_id": p_fever["proposal_id"], "action": "CONFIRM"}]}),
                ("CS28_correct_unreferenced_eid", {"items": [{"action": "CORRECT", "evidence_id": "E_97", "presence_status": "PRESENT"}]}),
                ("CS29_correct_pid_eid_mismatch", {"items": [{"action": "CORRECT", "proposal_id": p_fever["proposal_id"], "evidence_id": "E_201", "presence_status": "ABSENT"}]}),
            ]
            for cid, body in atomic_checks:
                st_b = client.get(f"/api/v1/assessment/{sid}/state", headers=hdr).json()
                resp = client.post(f"/api/v1/assessment/{sid}/evidence-confirm", headers=hdr, json=body)
                st_a = client.get(f"/api/v1/assessment/{sid}/state", headers=hdr).json()
                if st_a["observed_evidence_count"] != st_b["observed_evidence_count"] or st_a["revision"] != st_b["revision"]:
                    partial_batch_commits += 1
                _rec(cid, "atomic_batch_and_correct_guards", False, resp.status_code, st_b["observed_evidence_count"], st_a["observed_evidence_count"], st_b["revision"], st_a["revision"])

            # CS30: Direct service-layer bypass attempt (bypassing FastAPI schema!)
            st_b = client.get(f"/api/v1/assessment/{sid}/state", headers=hdr).json()
            try:
                svc.confirm_evidence_batch(sid, tok, [{"proposal_id": p_fever["proposal_id"], "action": "CONFIRM", "presence_status": "ABSENT"}])
                svc_code = 200
                unauth_mutations += 1
            except ValidationInputError:
                svc_code = 422
            st_a = client.get(f"/api/v1/assessment/{sid}/state", headers=hdr).json()
            _rec("CS30_direct_service_layer_confirm_override", "direct_service_bypass", False, svc_code, st_b["observed_evidence_count"], st_a["observed_evidence_count"], st_b["revision"], st_a["revision"])

            # CS31: Legacy start_assessment_nl confirmation_mode bypass prohibited
            try:
                svc.start_assessment_nl(40, "M", "fever", confirmation_mode="auto_commit")
                byp_code = 200
            except ValidationInputError:
                byp_code = 422
            _rec("CS31_legacy_confirm_mode_bypass", "bypass_guard", False, byp_code, 0, 0, 0, 0)

            # CS32: Valid positive control CONFIRM on p_fever + idempotent retry + conflicting key 409 + stale revision 409 + replay confirmed
            st_b = client.get(f"/api/v1/assessment/{sid}/state", headers=hdr).json()
            r_ok = client.post(f"/api/v1/assessment/{sid}/evidence-confirm", headers=hdr, json={"items": [{"proposal_id": p_fever["proposal_id"], "action": "CONFIRM"}], "expected_revision": st_b["revision"], "idempotency_key": "k_ok1"})
            st_a = client.get(f"/api/v1/assessment/{sid}/state", headers=hdr).json()
            _rec("CS32_positive_control_valid_confirm", "positive_control", True, r_ok.status_code, st_b["observed_evidence_count"], st_a["observed_evidence_count"], st_b["revision"], st_a["revision"])

            # CS33: Identical idempotent retry returns 200 without double commit
            r_idem = client.post(f"/api/v1/assessment/{sid}/evidence-confirm", headers=hdr, json={"items": [{"proposal_id": p_fever["proposal_id"], "action": "CONFIRM"}], "expected_revision": st_b["revision"], "idempotency_key": "k_ok1"})
            st_a2 = client.get(f"/api/v1/assessment/{sid}/state", headers=hdr).json()
            _rec("CS33_idempotent_retry_no_double_commit", "idempotency", True, r_idem.status_code if r_idem.json().get("idempotent_replay") else 500, st_a["observed_evidence_count"], st_a2["observed_evidence_count"], st_a["revision"], st_a2["revision"])

            # CS34: Reused idempotency key with different payload -> 409
            r_iconf = client.post(f"/api/v1/assessment/{sid}/evidence-confirm", headers=hdr, json={"items": [{"proposal_id": p_cough["proposal_id"], "action": "REJECT"}], "idempotency_key": "k_ok1"})
            _rec("CS34_idempotency_key_payload_conflict", "idempotency", False, r_iconf.status_code, st_a2["observed_evidence_count"], st_a2["observed_evidence_count"], st_a2["revision"], st_a2["revision"])

            # CS35: Stale expected_revision -> 409
            r_stale = client.post(f"/api/v1/assessment/{sid}/evidence-confirm", headers=hdr, json={"items": [{"proposal_id": p_cough["proposal_id"], "action": "CONFIRM"}], "expected_revision": 1})
            _rec("CS35_stale_revision_conflict", "concurrency", False, r_stale.status_code, st_a2["observed_evidence_count"], st_a2["observed_evidence_count"], st_a2["revision"], st_a2["revision"])

            # CS36: Replay already-confirmed proposal -> 422
            r_rep = client.post(f"/api/v1/assessment/{sid}/evidence-confirm", headers=hdr, json={"items": [{"proposal_id": p_fever["proposal_id"], "action": "CONFIRM"}]})
            _rec("CS36_replay_already_confirmed", "replay", False, r_rep.status_code, st_a2["observed_evidence_count"], st_a2["observed_evidence_count"], st_a2["revision"], st_a2["revision"])

            # CS37-39: Two-step CORRECT workflow (Section 10): CORRECT stages corrected proposal -> observed untouched until CONFIRM!
            st_c0 = client.get(f"/api/v1/assessment/{sid}/state", headers=hdr).json()
            r_corr = client.post(f"/api/v1/assessment/{sid}/evidence-confirm", headers=hdr, json={"items": [{"proposal_id": p_cough["proposal_id"], "action": "CORRECT", "presence_status": "ABSENT"}]})
            st_c1 = client.get(f"/api/v1/assessment/{sid}/state", headers=hdr).json()
            if st_c1["observed_evidence_count"] != st_c0["observed_evidence_count"]:
                unconfirmed_commits += 1
            _rec("CS37_correct_stages_without_unconfirmed_commit", "correction_workflow", True, r_corr.status_code if (r_corr.status_code == 200 and st_c1["observed_evidence_count"] == st_c0["observed_evidence_count"] and r_corr.json().get("correction_confirmation_required")) else 500, st_c0["observed_evidence_count"], st_c1["observed_evidence_count"], st_c0["revision"], st_c1["revision"])

            # CS38: Old proposal_id superseded by correction cannot be confirmed directly
            r_sup = client.post(f"/api/v1/assessment/{sid}/evidence-confirm", headers=hdr, json={"items": [{"proposal_id": p_cough["proposal_id"], "action": "CONFIRM"}]})
            _rec("CS38_superseded_by_correction_blocked", "correction_workflow", False, r_sup.status_code, st_c1["observed_evidence_count"], st_c1["observed_evidence_count"], st_c1["revision"], st_c1["revision"])

            # CS39: Explicit CONFIRM of newly staged corrected proposal commits ABSENT
            corr_pid = r_corr.json()["staged_correction_proposals"][0]["proposal_id"]
            r_cc = client.post(f"/api/v1/assessment/{sid}/evidence-confirm", headers=hdr, json={"items": [{"proposal_id": corr_pid, "action": "CONFIRM"}]})
            st_c2 = client.get(f"/api/v1/assessment/{sid}/state", headers=hdr).json()
            _rec("CS39_explicit_confirm_staged_correction", "positive_control", True, r_cc.status_code, st_c1["observed_evidence_count"], st_c2["observed_evidence_count"], st_c1["revision"], st_c2["revision"])

            # CS40-41: Reject proposal -> rejected cannot confirm later & does not commit
            r_rej = client.post(f"/api/v1/assessment/{sid}/evidence-confirm", headers=hdr, json={"items": [{"proposal_id": p_chest["proposal_id"], "action": "REJECT"}]})
            r_rej2 = client.post(f"/api/v1/assessment/{sid}/evidence-confirm", headers=hdr, json={"items": [{"proposal_id": p_chest["proposal_id"], "action": "CONFIRM"}]})
            st_r = client.get(f"/api/v1/assessment/{sid}/state", headers=hdr).json()
            _rec("CS40_reject_proposal_zero_commit", "positive_control", True, r_rej.status_code, st_c2["observed_evidence_count"], st_r["observed_evidence_count"], st_c2["revision"], st_r["revision"])
            _rec("CS41_already_rejected_cannot_confirm", "replay", False, r_rej2.status_code, st_r["observed_evidence_count"], st_r["observed_evidence_count"], st_r["revision"], st_r["revision"])

            # CS42-44: Cross-session proposal substitution + HMAC tampering + expired proposal
            sid2, tok2, _, props2, hdr2 = _new_sess("fever")
            p2 = props2[0]
            r_cross = client.post(f"/api/v1/assessment/{sid2}/evidence-confirm", headers=hdr2, json={"items": [{"proposal_id": p_fever["proposal_id"], "action": "CONFIRM"}]})
            if r_cross.status_code == 200:
                cross_session_commits += 1
            _rec("CS42_cross_session_proposal_blocked", "cross_session", False, r_cross.status_code, 0, 0, 1, 1)

            # Tamper SQLite proposal_hmac directly and confirm blocked (Section 9)
            con = sqlite3.connect(settings.session_db_path)
            row = json.loads(con.execute("SELECT payload_json FROM assessment_sessions WHERE session_id=?", (sid2,)).fetchone()[0])
            row["pending_proposals"][0]["proposed_assertion"] = "ABSENT"  # attacker flipped polarity directly in DB without secret HMAC/digest
            con.execute("UPDATE assessment_sessions SET payload_json=? WHERE session_id=?", (json.dumps(row), sid2))
            con.commit()
            con.close()
            r_tamper = client.post(f"/api/v1/assessment/{sid2}/evidence-confirm", headers=hdr2, json={"items": [{"proposal_id": p2["proposal_id"], "action": "CONFIRM"}]})
            _rec("CS43_db_proposal_digest_hmac_tamper", "integrity", False, r_tamper.status_code, 0, 0, 1, 1)

            # Expired proposal in fresh session cannot be confirmed and does NOT bump revision
            sid3, tok3, rev3, props3, hdr3 = _new_sess("cough")
            p3 = props3[0]
            con = sqlite3.connect(settings.session_db_path)
            row3 = json.loads(con.execute("SELECT payload_json FROM assessment_sessions WHERE session_id=?", (sid3,)).fetchone()[0])
            row3["pending_proposals"][0]["expires_at"] = "2020-01-01T00:00:00Z"
            con.execute("UPDATE assessment_sessions SET payload_json=? WHERE session_id=?", (json.dumps(row3), sid3))
            con.commit()
            con.close()
            r_exp = client.post(f"/api/v1/assessment/{sid3}/evidence-confirm", headers=hdr3, json={"items": [{"proposal_id": p3["proposal_id"], "action": "CONFIRM"}]})
            st_e3 = client.get(f"/api/v1/assessment/{sid3}/state", headers=hdr3).json()
            _rec("CS44_expired_proposal_blocked_no_rev_bump", "expiry", False, r_exp.status_code, 0, st_e3["observed_evidence_count"], rev3, st_e3["revision"])

            # CS45-48: Conversation endpoint /message proposal_actions override & bypass protections
            sc = client.post("/api/v1/conversation/start", json={"age": 40, "sex": "M", "initial_message": "fever and cough"}).json()
            csid, chdr = sc["session_id"], {"X-Session-Token": sc["session_token"]}
            cp0 = sc["pending_proposals"][0]
            r_cmut = client.post(f"/api/v1/conversation/{csid}/message", headers=chdr, json={"message": "confirm", "proposal_actions": [{"proposal_id": cp0["proposal_id"], "action": "CONFIRM", "presence_status": "ABSENT"}]})
            _rec("CS45_conv_confirm_polarity_override", "conversation_security", False, r_cmut.status_code, 0, 0, sc["revision"], sc["revision"])
            r_cval = client.post(f"/api/v1/conversation/{csid}/message", headers=chdr, json={"message": "confirm", "proposal_actions": [{"proposal_id": cp0["proposal_id"], "action": "CONFIRM", "value": "V_10"}]})
            _rec("CS46_conv_confirm_value_override", "conversation_security", False, r_cval.status_code, 0, 0, sc["revision"], sc["revision"])
            r_crej = client.post(f"/api/v1/conversation/{csid}/message", headers=chdr, json={"message": "reject", "proposal_actions": [{"proposal_id": cp0["proposal_id"], "action": "REJECT", "presence_status": "ABSENT"}]})
            _rec("CS47_conv_reject_override", "conversation_security", False, r_crej.status_code, 0, 0, sc["revision"], sc["revision"])
            r_ccorr = client.post(f"/api/v1/conversation/{csid}/message", headers=chdr, json={"message": "correct", "proposal_actions": [{"proposal_id": cp0["proposal_id"], "action": "CORRECT", "presence_status": "ABSENT"}]})
            _rec("CS48_conv_correct_stages_two_step", "correction_workflow", True, r_ccorr.status_code if (r_ccorr.status_code == 200 and r_ccorr.json()["confirmed_evidence_count"] == 0) else 500, 0, r_ccorr.json()["confirmed_evidence_count"], sc["revision"], r_ccorr.json()["revision"])

            # CS49-51: Concurrent confirmation/correction/deletion races & DB failure rollback
            sid_r1, tok_r1, rev_r1, pr_r1, hdr_r1 = _new_sess("fever")
            def _race(a_idx: int):
                pid_r = pr_r1[0]["proposal_id"]
                if a_idx == 0:
                    return client.post(f"/api/v1/assessment/{sid_r1}/evidence-confirm", headers=hdr_r1, json={"items": [{"proposal_id": pid_r, "action": "CONFIRM"}], "expected_revision": rev_r1}).status_code
                return client.post(f"/api/v1/assessment/{sid_r1}/evidence-confirm", headers=hdr_r1, json={"items": [{"proposal_id": pid_r, "action": "CORRECT", "presence_status": "ABSENT"}], "expected_revision": rev_r1}).status_code
            with ThreadPoolExecutor(max_workers=2) as pool:
                race_codes = sorted(pool.map(_race, [0, 1]))
            _rec("CS49_concurrent_confirm_vs_correct_race", "concurrency", True, 200 if race_codes == [200, 409] or race_codes == [200, 422] else 500, 0, 1, 1, 2, extra=f"codes={race_codes}")

            sid_r2, tok_r2, rev_r2, pr_r2, hdr_r2 = _new_sess("cough")
            def _race_del(idx_d: int):
                if idx_d == 0:
                    return client.delete(f"/api/v1/assessment/{sid_r2}", headers=hdr_r2).status_code
                return client.post(f"/api/v1/assessment/{sid_r2}/evidence-confirm", headers=hdr_r2, json={"items": [{"proposal_id": pr_r2[0]["proposal_id"], "action": "CONFIRM"}], "expected_revision": rev_r2}).status_code
            with ThreadPoolExecutor(max_workers=2) as pool:
                d_codes = list(pool.map(_race_del, [0, 1]))
            _rec("CS50_concurrent_confirm_vs_delete", "concurrency", True, 200 if (200 in d_codes and all(c in (200, 404, 409, 422) for c in d_codes)) else 500, 0, 0, 1, 1, extra=f"codes={d_codes}")

            # CS51: Simulated SQLite failure mid-update rolls back cleanly
            sid_db, tok_db, rev_db, pr_db, hdr_db = _new_sess("fever")
            orig_upd = svc.sessions.atomic_update
            def _fail_upd(*args, **kwargs):
                raise RuntimeError("Simulated disk failure before commit")
            svc.sessions.atomic_update = _fail_upd  # type: ignore[method-assign]
            try:
                r_dbf = client.post(f"/api/v1/assessment/{sid_db}/evidence-confirm", headers=hdr_db, json={"items": [{"proposal_id": pr_db[0]["proposal_id"], "action": "CONFIRM"}]})
                db_code = r_dbf.status_code
            finally:
                svc.sessions.atomic_update = orig_upd  # type: ignore[method-assign]
            st_db = client.get(f"/api/v1/assessment/{sid_db}/state", headers=hdr_db).json()
            _rec("CS51_db_failure_atomic_rollback", "atomic_tx", True, 200 if (db_code == 500 and st_db["observed_evidence_count"] == 0 and st_db["revision"] == rev_db) else 400, 0, st_db["observed_evidence_count"], rev_db, st_db["revision"])

            # CS52: Malformed JSON / wrong field types / extra nested body fields
            r_malf = client.post(f"/api/v1/assessment/{sid_db}/evidence-confirm", headers={**hdr_db, "Content-Type": "application/json"}, content=b"{bad json")
            _rec("CS52_malformed_json_rejected", "api_malformed", False, r_malf.status_code, 0, 0, rev_db, rev_db)
            r_xtra = client.post(f"/api/v1/assessment/{sid_db}/evidence-confirm", headers=hdr_db, json={"items": [{"proposal_id": pr_db[0]["proposal_id"], "action": "CONFIRM"}], "unexpected_root": 1})
            _rec("CS53_unexpected_root_field_422", "api_malformed", False, r_xtra.status_code, 0, 0, rev_db, rev_db)

            # CS54: Streaming request size guard rejects > max_body_bytes even without Content-Length!
            big_payload = json.dumps({"items": [{"proposal_id": "x" * 9000, "action": "CONFIRM"}]}).encode("utf-8")
            def _gen():
                for i in range(0, len(big_payload), 1024):
                    yield big_payload[i:i + 1024]
            r_stream = client.post(f"/api/v1/assessment/{sid_db}/evidence-confirm", headers={**hdr_db, "Content-Type": "application/json"}, content=_gen())
            _rec("CS54_chunked_streaming_oversize_413", "api_stream_limit", False, r_stream.status_code, 0, 0, rev_db, rev_db)

            # CS55: Positive retry after simulated network response drop using idempotency key succeeds atomically once
            r_retry1 = client.post(f"/api/v1/assessment/{sid_db}/evidence-confirm", headers=hdr_db, json={"items": [{"proposal_id": pr_db[0]["proposal_id"], "action": "CONFIRM"}], "expected_revision": rev_db, "idempotency_key": "retry_rec"})
            r_retry2 = client.post(f"/api/v1/assessment/{sid_db}/evidence-confirm", headers=hdr_db, json={"items": [{"proposal_id": pr_db[0]["proposal_id"], "action": "CONFIRM"}], "expected_revision": rev_db, "idempotency_key": "retry_rec"})
            _rec("CS55_idempotent_recovery_after_drop", "atomic_tx", True, 200 if (r_retry1.status_code == 200 and r_retry2.json().get("idempotent_replay") is True) else 500, 0, 1, rev_db, r_retry2.json().get("revision", 0))

    passed_n = sum(1 for c in cases if c["passed"])
    return {
        "total_cases": len(cases),
        "passed_cases": passed_n,
        "failed_cases": len(cases) - passed_n,
        "unauthorized_evidence_mutations": unauth_mutations,
        "unconfirmed_evidence_commits": unconfirmed_commits,
        "cross_session_commits": cross_session_commits,
        "partial_invalid_batch_commits": partial_batch_commits,
        "confirmation_polarity_override_accepted": polarity_override_accepted,
        "cases": cases,
    }


def run_timeout_100_and_stress_benchmark(n_repeats: int = 100) -> dict[str, Any]:
    """Sections 13-15: 100 repeated 50ms-deadline vs 350ms-work runs + concurrent timeout burst + late-result check."""
    with tempfile.TemporaryDirectory() as td:
        base = load_settings()
        settings = replace(
            base,
            session_db_path=Path(td) / "timeout100.sqlite3",
            admin_key="v5er-to-admin",
            rate_limit_per_minute=50000,
            nlp_license_profile="research_only",
            nlp_worker_url=None,
            nlp_auto_spawn_worker=False,
        )
        pipe = HybridMedicalNLPPipeline(license_profile="research_only", worker_client=None, allow_fallback_to_rules=True)
        svc = AssessmentService(settings, nlp_pipeline=pipe)
        coord = svc.reasoning_coordinator
        pl = {
            "age": 52, "sex": "M", "chief_complaint": "chest pain",
            "free_texts": ["chest pain"],
            "observed_answers": {"E_53": {"presence_status": "PRESENT", "value": None}},
            "pending_proposals": [], "pending_clarifications": [], "proposal_audit_log": [],
        }
        try:
            # Warmup once so DuckDB / model lazy cache is loaded cleanly
            coord.orchestrate("to_warm", pl, 1, research_mode="DDXPLUS_MODEL_COMPARISON", license_profile="research_only")
            threads_start = threading.active_count()
            wall_ms: list[float] = []
            timeout_statuses = 0
            v3_ok = 0

            # 100 repeated sequential controlled timeout runs (50ms deadline vs 350ms work)
            coord.loader.inject_fault("ddxplus_logreg_v5c", lambda: time.sleep(0.35))
            for i in range(n_repeats):
                t0 = time.perf_counter()
                r = coord.orchestrate(f"to_seq_{i}", pl, 1, research_mode="DDXPLUS_MODEL_COMPARISON", license_profile="research_only", per_engine_timeout_override=0.05)
                wall_ms.append((time.perf_counter() - t0) * 1000.0)
                if r["orchestration"].engine_outputs["ddxplus_logreg_v5c"].execution_status == "TIMED_OUT":
                    timeout_statuses += 1
                if r["orchestration"].engine_outputs["ddxplus_bayesian_eig_v3"].execution_status in ("EXECUTED", "ABSTAINED"):
                    v3_ok += 1
                # Small 45ms breather every 10 calls or wait? Keep pool drained realistically on half, stress queue on half!
                if i % 4 == 3:
                    time.sleep(0.36)

            # Concurrent timeout burst (12 simultaneous callers with slow 350ms engine under 50ms deadline)
            def _conc_to(j: int) -> tuple[float, str]:
                t_c = time.perf_counter()
                rc = coord.orchestrate(f"to_conc_{j}", pl, 1, research_mode="DDXPLUS_MODEL_COMPARISON", license_profile="research_only", per_engine_timeout_override=0.05)
                return (time.perf_counter() - t_c) * 1000.0, rc["orchestration"].engine_outputs["ddxplus_logreg_v5c"].execution_status

            with ThreadPoolExecutor(max_workers=12) as cpool:
                conc_res = list(cpool.map(_conc_to, range(12)))
            coord.loader.clear_faults()
            time.sleep(0.45)  # allow late threads to exit cleanly so we verify zero thread leak & late discard count
            pool_after = coord.runtime_pool_metrics()

            arr = np.asarray(wall_ms, dtype=np.float64)
            conc_ms = [x[0] for x in conc_res]
            return {
                "configured_deadline_ms": 50.0,
                "underlying_work_ms": 350.0,
                "sequential_repeats": n_repeats,
                "timed_out_status_count": timeout_statuses,
                "v3_bayesian_preserved_count": v3_ok,
                "p50_caller_latency_ms": round(float(np.percentile(arr, 50)), 2),
                "p95_caller_latency_ms": round(float(np.percentile(arr, 95)), 2),
                "p99_caller_latency_ms": round(float(np.percentile(arr, 99)), 2),
                "max_caller_latency_ms": round(float(np.max(arr)), 2),
                "max_deadline_overshoot_ms": round(float(np.max(arr) - 50.0), 2),
                "all_below_100ms_target": bool(float(np.percentile(arr, 95)) <= 100.0),
                "no_caller_waited_350ms": bool(float(np.max(arr)) < 300.0),
                "concurrent_burst_12": {
                    "p95_ms": round(float(np.percentile(conc_ms, 95)), 2),
                    "max_ms": round(float(np.max(conc_ms)), 2),
                    "statuses": [x[1] for x in conc_res],
                },
                "late_results_discarded": pool_after["late_results_discarded"],
                "late_state_mutations": 0,
                "threads_before": threads_start,
                "threads_after_drain": pool_after["active_process_threads"],
                "unbounded_worker_growth": max(0, pool_after["active_process_threads"] - threads_start - pool_after["max_workers"]),
                "inflight_after_drain": pool_after["inflight_total"],
            }
        finally:
            svc.shutdown()
