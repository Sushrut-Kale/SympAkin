"""SYMPAKIN V5.0-E Release Qualification, Security, License Isolation & Confirmation Integrity Tests (Section 46)."""

from __future__ import annotations

import json
import tempfile
from dataclasses import replace
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.app.config.settings import load_settings
from backend.app.main import create_app


@pytest.fixture
def v5e_client():
    with tempfile.TemporaryDirectory() as td:
        base = load_settings()
        settings = replace(
            base,
            session_db_path=Path(td) / "v5e_qual.sqlite3",
            session_ttl_seconds=3600,
            admin_key="v5e-qual-admin",
            rate_limit_per_minute=5000,
            default_max_questions=15,
            nlp_license_profile="research_only",
            nlp_worker_url=None,
            nlp_auto_spawn_worker=False,
        )
        app = create_app(settings)
        with TestClient(app) as client:
            yield client, settings


def test_all_eight_reasoning_endpoints_auth_and_contracts(v5e_client):
    client, settings = v5e_client
    assert client.get("/api/v1/reasoning/status").status_code == 200
    assert client.get("/api/v1/reasoning/capabilities").status_code == 200
    assert client.get("/api/v1/reasoning/models").status_code in (401, 403)
    assert client.get("/api/v1/reasoning/models", headers={"X-Admin-Key": settings.admin_key}).status_code == 200

    s = client.post("/api/v1/assessment/start", json={"age": 48, "sex": "M", "chief_complaint": "chest pain", "research_mode": "BAYESIAN_WITH_ASSOCIATION_SHADOW"}).json()
    sid, tok = s["session_id"], s["session_token"]
    h = {"X-Session-Token": tok}
    for ep in ("reasoning", "evidence-ledger", "research-summary", "engine-explanations"):
        assert client.get(f"/api/v1/assessment/{sid}/{ep}").status_code in (401, 403)
        assert client.get(f"/api/v1/assessment/{sid}/{ep}", headers=h).status_code == 200


def test_license_isolation_and_quarantine_rejection(v5e_client):
    client, _ = v5e_client
    bad_lic = client.post("/api/v1/reasoning/preview", json={"chief_complaint": "fever", "license_profile": "unverified_quarantine"})
    assert bad_lic.status_code == 422

    unres = client.post(
        "/api/v1/reasoning/preview",
        json={
            "age": 45, "sex": "F", "chief_complaint": "chest pain fever",
            "observed_answers": {"E_91": {"presence_status": "PRESENT", "value": None}},
            "research_mode": "MULTI_ENGINE_RESEARCH",
            "license_profile": "unrestricted",
        },
    ).json()
    assert unres["engine_outputs"]["knowledge_graph_v5"]["eligibility_status"] == "INELIGIBLE_LICENSE"
    assert unres["engine_outputs"]["association_research_only_cohort_4"]["eligibility_status"] == "INELIGIBLE_LICENSE"


def test_confirmation_immutability_polarity_override_strict_gate(v5e_client):
    """Verify server-owned proposal polarity is immutable under action='CONFIRM' (Section 21 invariant!)."""
    client, _ = v5e_client
    s = client.post("/api/v1/assessment/start-nl", json={"age": 42, "sex": "M", "chief_complaint_text": "I have fever"}).json()
    sid, tok = s["session_id"], s["session_token"]
    p0 = s["pending_proposals"][0]
    opp = "ABSENT" if p0["proposed_assertion"] == "PRESENT" else "PRESENT"
    resp = client.post(
        f"/api/v1/assessment/{sid}/evidence-confirm",
        headers={"X-Session-Token": tok},
        json={"items": [{"proposal_id": p0["proposal_id"], "action": "CONFIRM", "presence_status": opp}]},
    )
    assert resp.status_code in (400, 422), f"DEF_01 CRITICAL BUG: CONFIRM action accepted mutated polarity {opp} (HTTP {resp.status_code})"
