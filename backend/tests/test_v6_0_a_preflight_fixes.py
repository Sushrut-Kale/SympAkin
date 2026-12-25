"""V6.0-A Mandatory Backend Preflight Verification & Discrepancy Remediation Tests."""

from __future__ import annotations

import json
import sqlite3
from dataclasses import replace
from pathlib import Path

from fastapi.testclient import TestClient

from backend.app.config.settings import load_settings
from backend.app.main import create_app
from backend.app.services.assessment_service import AssessmentService
from nlp.hybrid.hybrid_pipeline import HybridMedicalNLPPipeline


def test_discrepancy_2_resolver_wheezing_and_clinical_aliases() -> None:
    meta_p = Path("S:/SympAkin/artifacts/models/ddxplus_bayesian_eig_v3/ddxplus_metadata.json")
    from backend.app.terminology.resolver import TerminologyResolver

    res = TerminologyResolver(meta_p)
    assert res.resolve_ddxplus_evidence("wheezing")[0]["evidence_id"] == "E_214"
    assert res.resolve_ddxplus_evidence("palpitations")[0]["evidence_id"] == "E_155"
    assert res.resolve_ddxplus_evidence("diarrhea")[0]["evidence_id"] == "E_51"
    assert res.resolve_ddxplus_evidence("sore throat")[0]["evidence_id"] == "E_97"
    assert res.resolve_ddxplus_evidence("runny nose")[0]["evidence_id"] == "E_181"
    assert res.resolve_ddxplus_evidence("dizziness")[0]["evidence_id"] == "E_76"


def test_discrepancy_3_correction_staging_preserves_confirmed_evidence_until_confirmed(tmp_path: Path) -> None:
    cfg = replace(load_settings(), session_db_path=tmp_path / "corr_stage.sqlite3", admin_key=None, nlp_auto_spawn_worker=False)
    app = create_app(cfg)
    with TestClient(app) as client:
        st = client.post("/api/v1/assessment/start-nl", json={"age": 42, "sex": "F", "chief_complaint_text": "I have fever"}).json()
        sid, tok, rev = st["session_id"], st["session_token"], st["revision"]
        pid = next(p["proposal_id"] for p in st["pending_proposals"] if p["evidence_id"] == "E_91")
        hdr = {"X-Session-Token": tok}

        c1 = client.post(
            f"/api/v1/assessment/{sid}/evidence-confirm",
            headers=hdr,
            json={"items": [{"proposal_id": pid, "action": "CONFIRM"}], "expected_revision": rev},
        )
        assert c1.status_code == 200
        rev = c1.json()["revision"]

        # Stage CORRECT -> E_91 = ABSENT: confirmed observation MUST remain PRESENT!
        stg = client.post(
            f"/api/v1/assessment/{sid}/evidence-confirm",
            headers=hdr,
            json={"items": [{"evidence_id": "E_91", "action": "CORRECT", "presence_status": "ABSENT"}], "expected_revision": rev},
        )
        assert stg.status_code == 200
        st_j = stg.json()
        assert st_j["correction_confirmation_required"] is True
        rev = st_j["revision"]
        corr_pid = st_j["staged_correction_proposals"][0]["proposal_id"]

        led_mid = client.get(f"/api/v1/assessment/{sid}/evidence-ledger", headers=hdr).json()
        e91_mid = [e for e in led_mid["entries"] if e["original_source_concept"] == "E_91" and e["confirmation_status"] == "CONFIRMED"]
        assert len(e91_mid) == 1 and e91_mid[0]["evidence_state"] == "PRESENT"

        # Invalid override on replacement CONFIRM fails 422 -> existing confirmed observation STILL intact!
        bad_rep = client.post(
            f"/api/v1/assessment/{sid}/evidence-confirm",
            headers=hdr,
            json={"items": [{"proposal_id": corr_pid, "action": "CONFIRM", "presence_status": "UNKNOWN"}], "expected_revision": rev},
        )
        assert bad_rep.status_code == 422
        led_after_fail = client.get(f"/api/v1/assessment/{sid}/evidence-ledger", headers=hdr).json()
        e91_after_fail = [e for e in led_after_fail["entries"] if e["original_source_concept"] == "E_91" and e["confirmation_status"] == "CONFIRMED"]
        assert len(e91_after_fail) == 1 and e91_after_fail[0]["evidence_state"] == "PRESENT"

        # Valid explicit CONFIRM commits atomically
        ok_rep = client.post(
            f"/api/v1/assessment/{sid}/evidence-confirm",
            headers=hdr,
            json={"items": [{"proposal_id": corr_pid, "action": "CONFIRM"}], "expected_revision": rev},
        )
        assert ok_rep.status_code == 200
        led_final = client.get(f"/api/v1/assessment/{sid}/evidence-ledger", headers=hdr).json()
        e91_final = [e for e in led_final["entries"] if e["original_source_concept"] == "E_91" and e["confirmation_status"] == "CONFIRMED"]
        assert len(e91_final) == 1 and e91_final[0]["evidence_state"] == "ABSENT"


def test_discrepancy_5_and_7_hmac_key_persistence_and_readiness_endpoint(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.delenv("SYMPAKIN_PROPOSAL_HMAC_KEY", raising=False)
    monkeypatch.delenv("SYMPAKIN_ADMIN_KEY", raising=False)
    db_p = tmp_path / "restart.sqlite3"
    cfg = replace(load_settings(), session_db_path=db_p, admin_key=None, nlp_auto_spawn_worker=False)

    pipe = HybridMedicalNLPPipeline(license_profile="research_only", worker_client=None, allow_fallback_to_rules=True)
    svc1 = AssessmentService(cfg, nlp_pipeline=pipe)
    try:
        st = svc1.start_assessment_nl(36, "M", "I have chest pain and cough")
        sid, tok, rev = st["session_id"], st["session_token"], st["revision"]
        pid = st["pending_proposals"][0]["proposal_id"]
    finally:
        svc1.shutdown()

    # Key file created automatically next to sqlite db for server restart continuity
    assert (tmp_path / ".sympakin_proposal_hmac.key").is_file()

    # Restart backend on same DB without env secret -> valid staged proposal still confirms cleanly!
    svc2 = AssessmentService(cfg, nlp_pipeline=pipe)
    try:
        ready = svc2.get_association_readiness()
        assert "state" in ready and ready["state"] in ("COLD", "WARMING", "READY", "FAILED")
        conf = svc2.confirm_evidence_batch(sid, tok, items=[{"proposal_id": pid, "action": "CONFIRM"}], expected_revision=rev)
        assert conf["confirmed_items_count"] == 1
    finally:
        svc2.shutdown()

    # Health readiness exposes association_readiness cleanly
    app = create_app(cfg)
    with TestClient(app) as client:
        r = client.get("/health/ready")
        assert r.status_code == 200
        j = r.json()
        assert j["safety_subsystem"] == "active"
        assert "association_readiness" in j and j["association_readiness"]["state"] in ("COLD", "WARMING", "READY")
