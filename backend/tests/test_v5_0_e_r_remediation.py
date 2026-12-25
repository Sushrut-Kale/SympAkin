"""SYMPAKIN V5.0-E-R Verification Suite Covering DEF_01, DEF_02, DEF_03, Streaming Limits & Bridge Safety (Section 41)."""

from __future__ import annotations

import json
import sqlite3
import tempfile
import time
from dataclasses import replace
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.app.config.settings import load_settings
from backend.app.core.exceptions import ValidationInputError
from backend.app.main import create_app
from backend.app.reasoning.evidence_ledger import build_ledger_from_session_payload
from backend.app.reasoning.evidence_projection import project_ledger_for_engine
from nlp.conversation.conversation_engine import ConversationEngine


@pytest.fixture
def er_client():
    with tempfile.TemporaryDirectory() as td:
        settings = replace(
            load_settings(),
            session_db_path=Path(td) / "v5er_test.sqlite3",
            session_ttl_seconds=3600,
            admin_key="v5er-unit-admin",
            rate_limit_per_minute=20000,
            default_max_questions=10,
            max_body_bytes=4096,
            nlp_license_profile="research_only",
            nlp_worker_url=None,
            nlp_auto_spawn_worker=False,
        )
        app = create_app(settings)
        with TestClient(app) as client:
            yield client, settings


def test_def01_immutable_confirm_and_two_step_correction(er_client):
    client, settings = er_client
    s = client.post("/api/v1/assessment/start-nl", json={"age": 42, "sex": "M", "chief_complaint_text": "fever, cough, chest pain"}).json()
    sid, tok, rev = s["session_id"], s["session_token"], s["revision"]
    hdr = {"X-Session-Token": tok}
    p_fev = next(p for p in s["pending_proposals"] if p["evidence_id"] == "E_91")
    p_cgh = next(p for p in s["pending_proposals"] if p["evidence_id"] == "E_201")

    # Reject polarity override, identical field override, digest tamper & unreferenced CORRECT
    assert client.post(f"/api/v1/assessment/{sid}/evidence-confirm", headers=hdr, json={"items": [{"proposal_id": p_fev["proposal_id"], "action": "CONFIRM", "presence_status": "ABSENT"}]}).status_code == 422
    assert client.post(f"/api/v1/assessment/{sid}/evidence-confirm", headers=hdr, json={"items": [{"proposal_id": p_fev["proposal_id"], "action": "CONFIRM", "presence_status": "PRESENT"}]}).status_code == 422
    assert client.post(f"/api/v1/assessment/{sid}/evidence-confirm", headers=hdr, json={"items": [{"proposal_id": p_fev["proposal_id"], "action": "CONFIRM", "evidence_id": "E_91"}]}).status_code == 422
    assert client.post(f"/api/v1/assessment/{sid}/evidence-confirm", headers=hdr, json={"items": [{"action": "CORRECT", "evidence_id": "E_97", "presence_status": "PRESENT"}]}).status_code == 422

    # Service-layer direct check rejects CONFIRM override cleanly
    with pytest.raises(ValidationInputError):
        client.app.state.assessment_service.confirm_evidence_batch(sid, tok, [{"proposal_id": p_fev["proposal_id"], "action": "CONFIRM", "presence_status": "ABSENT"}])

    # Atomic mixed valid + invalid batch commits NOTHING
    r_mix = client.post(
        f"/api/v1/assessment/{sid}/evidence-confirm", headers=hdr,
        json={"items": [{"proposal_id": p_fev["proposal_id"], "action": "CONFIRM"}, {"proposal_id": "unknown_pid", "action": "CONFIRM"}]},
    )
    assert r_mix.status_code == 422
    assert client.get(f"/api/v1/assessment/{sid}/state", headers=hdr).json()["observed_evidence_count"] == 0

    # Two-step CORRECT workflow requires explicit confirmation before modifying observed_answers
    r_corr = client.post(
        f"/api/v1/assessment/{sid}/evidence-confirm", headers=hdr,
        json={"items": [{"proposal_id": p_cgh["proposal_id"], "action": "CORRECT", "presence_status": "ABSENT"}], "expected_revision": rev},
    )
    assert r_corr.status_code == 200
    assert r_corr.json()["correction_confirmation_required"] is True
    assert client.get(f"/api/v1/assessment/{sid}/state", headers=hdr).json()["observed_evidence_count"] == 0
    corr_pid = r_corr.json()["staged_correction_proposals"][0]["proposal_id"]

    # Confirm corrected proposal cleanly
    r_conf = client.post(f"/api/v1/assessment/{sid}/evidence-confirm", headers=hdr, json={"items": [{"proposal_id": corr_pid, "action": "CONFIRM"}]})
    assert r_conf.status_code == 200
    assert client.get(f"/api/v1/assessment/{sid}/state", headers=hdr).json()["observed_evidence_count"] == 1


def test_streaming_chunked_oversize_and_hmac_tamper(er_client):
    client, settings = er_client
    big = json.dumps({"text": "a" * 5000}).encode("utf-8")
    def _stream():
        for i in range(0, len(big), 1024):
            yield big[i:i + 1024]
    r_over = client.post("/api/v1/nlp/extract", headers={"Content-Type": "application/json"}, content=_stream())
    assert r_over.status_code == 413

    s = client.post("/api/v1/assessment/start-nl", json={"age": 30, "sex": "F", "chief_complaint_text": "fever"}).json()
    sid, tok, pid = s["session_id"], s["session_token"], s["pending_proposals"][0]["proposal_id"]
    con = sqlite3.connect(settings.session_db_path)
    pj = json.loads(con.execute("SELECT payload_json FROM assessment_sessions WHERE session_id=?", (sid,)).fetchone()[0])
    pj["pending_proposals"][0]["proposed_assertion"] = "ABSENT"
    con.execute("UPDATE assessment_sessions SET payload_json=? WHERE session_id=?", (json.dumps(pj), sid))
    con.commit()
    con.close()
    assert client.post(f"/api/v1/assessment/{sid}/evidence-confirm", headers={"X-Session-Token": tok}, json={"items": [{"proposal_id": pid, "action": "CONFIRM"}]}).status_code == 422


def test_def02_bounded_timeout_and_late_isolation(er_client):
    client, _ = er_client
    coord = client.app.state.assessment_service.reasoning_coordinator
    pl = {"age": 50, "sex": "M", "chief_complaint": "chest pain", "observed_answers": {"E_53": {"presence_status": "PRESENT", "value": None}}, "free_texts": ["chest pain"]}
    coord.orchestrate("warm", pl, 1, research_mode="DDXPLUS_MODEL_COMPARISON", license_profile="research_only")
    coord.loader.inject_fault("ddxplus_logreg_v5c", lambda: time.sleep(0.35))
    t0 = time.perf_counter()
    res = coord.orchestrate("to1", pl, 1, research_mode="DDXPLUS_MODEL_COMPARISON", license_profile="research_only", per_engine_timeout_override=0.05)
    wall_ms = (time.perf_counter() - t0) * 1000.0
    coord.loader.clear_faults()
    time.sleep(0.4)
    assert res["orchestration"].engine_outputs["ddxplus_logreg_v5c"].execution_status == "TIMED_OUT"
    assert wall_ms < 180.0
    assert coord.runtime_pool_metrics()["late_results_discarded"] >= 1


def test_def03_unknown_uncertain_rejected_unsupported_progress(er_client):
    client, _ = er_client
    svc = client.app.state.assessment_service
    eng = ConversationEngine(svc)

    # UNKNOWN and UNCERTAIN never become ABSENT and never repeat active question
    s = eng.start_conversation(age=38, sex="M", initial_message="I have a persistent dry cough and fever", max_questions=6)
    c1 = eng.process_message(s["session_id"], s["session_token"], "confirm all", expected_revision=s["revision"])
    q1 = c1["pending_question"]["evidence_id"]
    c2 = eng.process_message(s["session_id"], s["session_token"], "I dont know", expected_revision=c1["revision"])
    q2 = c2["pending_question"]["evidence_id"]
    assert q2 != q1
    assert eng.get_state(s["session_id"], s["session_token"])["confirmed_observations"][q1]["presence_status"] == "UNKNOWN"

    c3 = eng.process_message(s["session_id"], s["session_token"], "Not sure", expected_revision=c2["revision"])
    q3 = c3["pending_question"]["evidence_id"]
    assert q3 != q2
    assert eng.get_state(s["session_id"], s["session_token"])["confirmed_observations"][q2]["presence_status"] == "UNCERTAIN"

    # Reject initial offers guided clarification rather than empty loop
    sr = eng.start_conversation(age=38, sex="M", initial_message="I have fever", max_questions=6)
    r1 = eng.process_message(sr["session_id"], sr["session_token"], "reject all", expected_revision=sr["revision"])
    assert r1["dialogue_state"] == "AWAITING_CLARIFICATION" and r1["clarification_request"] is not None

    # Persistent unsupported symptom abstains safely on repeat
    su = eng.start_conversation(age=38, sex="M", initial_message="My toenail tingles softly on Tuesdays", max_questions=6)
    assert su["dialogue_state"] == "AWAITING_CLARIFICATION"
    su2 = eng.process_message(su["session_id"], su["session_token"], "My eyebrow shines gently", expected_revision=su["revision"])
    assert su2["dialogue_state"] == "INSUFFICIENT_INFORMATION"


def test_association_bridge_and_evidence_mapper_accuracy(er_client):
    from nlp.integration.evidence_mapper import CANONICAL_TO_DDXPLUS, SURFACE_TO_DDXPLUS
    client, _ = er_client
    svc = client.app.state.assessment_service
    # Direct accepted clinical evidence IDs (not alcohol/smoking/worse after eating!)
    for phr, exp_eid in (("wheezing", "E_214"), ("diarrhea", "E_51"), ("palpitations", "E_155"), ("chills", "E_94")):
        out = svc.nlp_pipeline.analyze(f"I have {phr}")
        eids = {u["evidence_id"] for u in out.get("accepted_evidence") or []}
        assert exp_eid in eids
    # Clarification-routed synonyms keep verified DDXPlus targets cleanly
    for phr, exp_eid in (("sore throat", "E_97"), ("runny nose", "E_181")):
        out = svc.nlp_pipeline.analyze(f"I have {phr}")
        assert SURFACE_TO_DDXPLUS[phr][0] == exp_eid
        clar_eids = {
            CANONICAL_TO_DDXPLUS[opt["concept_id"]][0]
            for cl in (out.get("clarification_requests") or [])
            for opt in (cl.get("options") or [])
            if isinstance(opt, dict) and opt.get("concept_id") in CANONICAL_TO_DDXPLUS
        }
        assert exp_eid in clar_eids

    # Pre-warm Cohort 4 index (cold Parquet load ~10s exceeds 5s per-engine default SLA; warm inference <20ms)
    svc.reasoning_coordinator.loader.get_association_engine(license_profile="research_only", cohort=4)
    # Association adapter projects verified E_91 + E_201 without AMBIGUOUS E_53 or PARTIAL E_7
    pr = client.post(
        "/api/v1/reasoning/preview",
        json={
            "age": 45, "sex": "M", "chief_complaint": "fever cough",
            "observed_answers": {"E_91": {"presence_status": "PRESENT"}, "E_201": {"presence_status": "PRESENT"}, "E_53": {"presence_status": "PRESENT"}},
            "research_mode": "EXPANDED_ASSOCIATION_RESEARCH", "license_profile": "research_only",
        },
    ).json()
    assoc = pr["engine_outputs"]["association_research_only_cohort_4"]
    assert assoc["execution_status"] == "EXECUTED"
    assert assoc["coverage"]["ambiguous_observation_count"] >= 1
