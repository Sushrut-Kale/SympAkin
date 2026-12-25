"""Comprehensive Verification Tests for SYMPAKIN V5.0-D Multi-Engine Orchestration & Research Backend."""

from __future__ import annotations

import hashlib
import json
import socket
import tempfile
from dataclasses import replace
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.app.config.settings import load_settings
from backend.app.core.exceptions import ValidationInputError
from backend.app.main import create_app
from backend.app.reasoning.artifact_loader import BoundedRuntimeArtifactManager
from backend.app.reasoning.capability_registry import discover_engine_capabilities
from backend.app.reasoning.configuration import sha256_file
from backend.app.reasoning.disease_identity import resolve_disease_identity
from backend.app.reasoning.evidence_ledger import build_ledger_from_session_payload, ledger_confirmed_only
from backend.app.reasoning.evidence_projection import project_ledger_for_engine
from backend.app.reasoning.schemas import ResearchMode, RoutingStatus, ScoreType
from backend.app.reasoning.score_semantics import validate_no_incompatible_score_combination
from nlp.hybrid.hybrid_pipeline import HybridMedicalNLPPipeline
from nlp.worker.worker_client import LocalNLPWorkerClient


@pytest.fixture
def tmp_client():
    with tempfile.TemporaryDirectory() as td:
        base = load_settings()
        settings = replace(
            base,
            session_db_path=Path(td) / "v5d_test.sqlite3",
            session_ttl_seconds=3600,
            admin_key="test-admin-key-v5d",
            rate_limit_per_minute=5000,
            default_max_questions=15,
            nlp_license_profile="research_only",
            nlp_worker_url=None,
            nlp_auto_spawn_worker=False,
        )
        app = create_app(settings)
        with TestClient(app) as client:
            yield client, settings


def test_frozen_v3_checksum_and_registry_integrity():
    v3_sha = sha256_file(Path("S:/SympAkin/artifacts/models/ddxplus_bayesian_eig_v3/model_weights.npz"))
    assert v3_sha == "bed9633e70e3895b4f1917de858e113ac62dffb73d391f25713f8d3e8d771462"
    caps = discover_engine_capabilities()
    assert "ddxplus_bayesian_eig_v3" in caps
    assert caps["ddxplus_bayesian_eig_v3"].activation_status == "LEGACY_DEFAULT_ACTIVE"
    assert "namcs_ambulatory_logreg_v5c" not in caps
    assert "namcs_ambulatory_nb_v5c" in caps
    assert len(caps) >= 12


def test_legacy_bayesian_default_exact_parity(tmp_client):
    client, _ = tmp_client
    r = client.post("/api/v1/assessment/start", json={"age": 54, "sex": "M", "chief_complaint": "chest pain"})
    assert r.status_code == 200
    d = r.json()
    sid, tok = d["session_id"], d["session_token"]
    h = {"X-Session-Token": tok}
    nq = d["next_question"]["evidence_id"]
    client.post(f"/api/v1/assessment/{sid}/answer", headers=h, json={"evidence_id": nq, "presence_status": "PRESENT"})
    leg_diff = client.get(f"/api/v1/assessment/{sid}/differential?top_k=5", headers=h).json()
    orch = client.get(f"/api/v1/assessment/{sid}/reasoning?top_k=5", headers=h).json()
    assert orch["research_mode"] == "LEGACY_BAYESIAN"
    v3_cands = {c["raw_class_id"]: c["score_value"] for c in orch["engine_outputs"]["ddxplus_bayesian_eig_v3"]["candidates"]}
    for lc in leg_diff["candidates"]:
        assert abs(lc["calibrated_benchmark_score"] - v3_cands[lc["disease_id"]]) < 1e-6


def test_score_fusion_forbidden():
    with pytest.raises(ValueError, match="SCORE_SEMANTICS_VIOLATION"):
        validate_no_incompatible_score_combination([ScoreType.CLOSED_SET_MODEL_PROBABILITY, ScoreType.ASSOCIATION_RELEVANCE_SCORE])
    with pytest.raises(ValueError, match="SCORE_SEMANTICS_VIOLATION"):
        validate_no_incompatible_score_combination([ScoreType.SOURCE_SPECIFIC_CLASS_PROBABILITY, ScoreType.CONDITIONAL_PHENOTYPE_FREQUENCY])


def test_license_boundary_blocks_research_only_under_unrestricted(tmp_client):
    client, _ = tmp_client
    r = client.post(
        "/api/v1/reasoning/preview",
        json={
            "age": 45,
            "sex": "M",
            "chief_complaint": "cough fever",
            "observed_answers": {
                "E_53": {"presence_status": "PRESENT", "value": None},
                "E_66": {"presence_status": "PRESENT", "value": None},
                "E_91": {"presence_status": "ABSENT", "value": None},
            },
            "research_mode": "MULTI_ENGINE_RESEARCH",
            "license_profile": "unrestricted",
        },
    )
    assert r.status_code == 200
    body = r.json()
    assert body["engine_outputs"]["knowledge_graph_v5"]["eligibility_status"] == RoutingStatus.INELIGIBLE_LICENSE.value
    assert body["engine_outputs"]["association_research_only_cohort_4"]["eligibility_status"] == RoutingStatus.INELIGIBLE_LICENSE.value
    assert body["engine_outputs"]["ddxplus_bayesian_eig_v3"]["eligibility_status"] == RoutingStatus.ELIGIBLE.value
    assert body["engine_outputs"]["ddxplus_bayesian_eig_v3"]["execution_status"] in ("EXECUTED", "ABSTAINED")
    assert len(body["engine_outputs"]["ddxplus_bayesian_eig_v3"]["candidates"]) > 0


def test_explicit_setting_gating_for_ed_and_ambulatory(tmp_client):
    client, _ = tmp_client
    r_ed_blocked = client.post(
        "/api/v1/reasoning/preview",
        json={
            "age": 60,
            "sex": "M",
            "chief_complaint": "chest pain",
            "observed_answers": {"E_53": {"presence_status": "PRESENT", "value": None}},
            "research_mode": "NHAMCS_ED_RESEARCH",
            "license_profile": "research_only",
            "explicit_setting": "AMBULATORY",
        },
    ).json()
    assert r_ed_blocked["engine_outputs"]["nhamcs_ed_logreg_v5c"]["eligibility_status"] == RoutingStatus.INELIGIBLE_SCOPE.value

    r_ed_ok = client.post(
        "/api/v1/reasoning/preview",
        json={
            "age": 60,
            "sex": "M",
            "chief_complaint": "chest pain",
            "observed_answers": {
                "E_53": {"presence_status": "PRESENT", "value": None},
                "CLINICAL:PAIN_SCORE": {"presence_status": "PRESENT", "value": 8.0},
            },
            "research_mode": "NHAMCS_ED_RESEARCH",
            "license_profile": "research_only",
            "explicit_setting": "ED",
        },
    ).json()
    assert r_ed_ok["engine_outputs"]["nhamcs_ed_logreg_v5c"]["execution_status"] == "EXECUTED"


def test_disease_identity_and_comparator_pool_resolution():
    s = resolve_disease_identity("MONDO:0008399", "ddxplus_bayesian_eig_v3", "Sarcoidosis")
    assert s["canonical_disease_id"] == "CANDIS_6449c372dfbf5d"
    o = resolve_disease_identity("OTHER_ED_DIAGNOSIS", "nhamcs_ed_logreg_v5c", "Other pooled ED")
    assert o["disease_type"] == "OTHER_COMPARATOR_POOL_NOT_INDIVIDUAL_DISEASE"


def test_pending_proposal_excluded_and_tamper_rejected(tmp_client):
    client, _ = tmp_client
    r = client.post("/api/v1/assessment/start-nl", json={"age": 40, "sex": "M", "chief_complaint_text": "I have chest pain and fever"})
    assert r.status_code == 200
    d = r.json()
    sid, tok = d["session_id"], d["session_token"]
    h = {"X-Session-Token": tok}

    led = client.get(f"/api/v1/assessment/{sid}/evidence-ledger", headers=h).json()
    assert led["confirmed_count"] == 0
    assert led["total_ledger_records"] >= 1

    # Bypass confirmation_mode prohibited at service layer
    svc = client.app.state.assessment_service
    with pytest.raises(ValidationInputError):
        svc.start_assessment_nl(40, "M", "fever", confirmation_mode="auto_commit")

    # Mismatched evidence_id vs proposal_id rejected
    props = d["pending_proposals"]
    if props:
        p0 = props[0]
        bad = client.post(
            f"/api/v1/assessment/{sid}/evidence-confirm",
            headers=h,
            json={"items": [{"proposal_id": p0["proposal_id"], "evidence_id": "E_999_WRONG", "action": "CONFIRM"}]},
        )
        assert bad.status_code == 422


def test_correction_supersession_and_unknown_not_absent(tmp_client):
    client, _ = tmp_client
    r = client.post("/api/v1/assessment/start", json={"age": 45, "sex": "F", "chief_complaint": "fever", "research_mode": "BAYESIAN_WITH_ASSOCIATION_SHADOW"})
    d = r.json()
    sid, tok = d["session_id"], d["session_token"]
    h = {"X-Session-Token": tok}
    nq = d["next_question"]["evidence_id"]

    client.post(f"/api/v1/assessment/{sid}/answer", headers=h, json={"evidence_id": nq, "presence_status": "UNKNOWN"})
    client.post(f"/api/v1/assessment/{sid}/answer", headers=h, json={"evidence_id": nq, "presence_status": "PRESENT", "is_correction": True})
    client.post(f"/api/v1/assessment/{sid}/answer", headers=h, json={"evidence_id": nq, "presence_status": "ABSENT", "is_correction": True})

    led = client.get(f"/api/v1/assessment/{sid}/evidence-ledger", headers=h).json()
    sup = [e for e in led["entries"] if e["supersession_status"] == "SUPERSEDED"]
    act = [e for e in led["entries"] if e["supersession_status"] == "ACTIVE" and e["original_source_concept"] == nq]
    assert len(sup) >= 1
    assert len(act) == 1
    assert act[0]["evidence_state"] == "ABSENT"


def test_partial_and_ambiguous_projection_and_parent_child_gating():
    # E_55 is a child of E_53; E_53 absent -> child feature gated as not eligible on ddxplus_mixed_parent_nb_v5c!
    # E_53 / E_148 are AMBIGUOUS in DDXPlus crosswalk -> blocked on secondary association engines!
    payload = {
        "observed_answers": {
            "E_55": {"presence_status": "PRESENT", "value": "V_123"},
            "E_148": {"presence_status": "PRESENT", "value": None},
        },
        "pending_proposals": [],
        "proposal_audit_log": [],
        "license_profile": "research_only",
    }
    ledger = build_ledger_from_session_payload("proj_chk", payload, revision=1)
    assert len(ledger_confirmed_only(ledger)) == 2
    pr_mixed = project_ledger_for_engine(ledger, "ddxplus_mixed_parent_nb_v5c", target_license="research_only")
    assert any((not r.eligible) and ("PARENT_NOT_CONFIRMED_PRESENT:E_53" in (r.rejection_reason or "")) for r in pr_mixed["records"])
    pr_assoc = project_ledger_for_engine(ledger, "association_research_only_cohort_4", target_license="research_only")
    assert pr_assoc["coverage"].ambiguous_observation_count >= 1
    assert pr_assoc["coverage"].unsupported_observation_count >= 1


def test_multi_tier_question_coordination_and_fault_isolation(tmp_client):
    client, _ = tmp_client
    svc = client.app.state.assessment_service
    coord = svc.reasoning_coordinator

    # Safety red-flag must block non-urgent next question (Tier 1)
    r_saf = coord.orchestrate(
        "t_saf",
        {
            "age": 60,
            "sex": "M",
            "chief_complaint": "crushing chest pain radiating to left arm",
            "free_texts": ["crushing chest pain radiating to left arm"],
            "observed_answers": {"E_53": {"presence_status": "PRESENT", "value": None}},
            "pending_proposals": [{"proposal_id": "p1", "evidence_id": "E_91", "status": "AWAITING_CONFIRMATION"}],
            "pending_clarifications": [{"clarification_id": "c1", "prompt": "Clarify?"}],
        },
        revision=1,
        research_mode="MULTI_ENGINE_RESEARCH",
        license_profile="research_only",
    )
    assert r_saf["orchestration"].safety_screen["escalation_required"] is True
    assert r_saf["orchestration"].next_question is None

    # Inject tamper fault on one research model; healthy V3.1 & safety continue cleanly
    coord.loader.inject_fault("ddxplus_logreg_v5c", RuntimeError("Checksum tamper fault"))
    r_flt = coord.orchestrate(
        "t_flt",
        {
            "age": 35,
            "sex": "F",
            "chief_complaint": "cough",
            "free_texts": ["cough"],
            "observed_answers": {
                "E_53": {"presence_status": "PRESENT", "value": None},
                "E_66": {"presence_status": "PRESENT", "value": None},
                "E_201": {"presence_status": "PRESENT", "value": None},
            },
        },
        revision=1,
        research_mode="DDXPLUS_MODEL_COMPARISON",
        license_profile="research_only",
    )
    coord.loader.clear_faults()
    assert r_flt["orchestration"].engine_outputs["ddxplus_logreg_v5c"].eligibility_status == RoutingStatus.ARTIFACT_INVALID
    assert r_flt["orchestration"].engine_outputs["ddxplus_bayesian_eig_v3"].execution_status == "EXECUTED"


def test_reasoning_endpoints_auth_and_conversation_summary(tmp_client):
    client, settings = tmp_client
    assert client.get("/api/v1/reasoning/status").status_code == 200
    assert client.get("/api/v1/reasoning/capabilities").status_code == 200
    assert client.get("/api/v1/reasoning/models").status_code in (401, 403)
    assert client.get("/api/v1/reasoning/models", headers={"X-Admin-Key": settings.admin_key}).status_code == 200

    # Conversation session in research mode exposes multi_engine_research_summary
    rc = client.post(
        "/api/v1/conversation/start",
        json={"age": 50, "sex": "M", "initial_message": "I have chest pain and fever", "research_mode": "BAYESIAN_WITH_ASSOCIATION_SHADOW"},
    )
    assert rc.status_code == 200
    cd = rc.json()
    csid, ctok = cd["session_id"], cd["session_token"]
    assert client.get(f"/api/v1/assessment/{csid}/reasoning").status_code in (401, 403)
    assert client.get(f"/api/v1/assessment/{csid}/research-summary", headers={"X-Session-Token": ctok}).status_code == 200
    assert client.get(f"/api/v1/assessment/{csid}/engine-explanations", headers={"X-Session-Token": ctok}).status_code == 200
    sum_resp = client.get(f"/api/v1/conversation/{csid}/summary", headers={"X-Session-Token": ctok}).json()
    assert "multi_engine_research_summary" in sum_resp


def test_nlp_worker_down_fallback_and_offline_socket_guard(tmp_client):
    broken_client = LocalNLPWorkerClient(base_url="http://127.0.0.1:59998", token="none")
    pipe = HybridMedicalNLPPipeline(license_profile="unrestricted", worker_client=broken_client, allow_fallback_to_rules=True)
    res = pipe.analyze("I have fever and cough")
    assert res.get("accepted_evidence") or res.get("extracted_entities")

    client, _ = tmp_client
    orig_conn = socket.socket.connect
    outbound: list[str] = []

    def _blk(self_s, addr):
        host = str(addr[0]) if isinstance(addr, tuple) and addr else str(addr)
        if host not in ("127.0.0.1", "::1", "localhost"):
            outbound.append(host)
            raise OSError("Blocked outbound socket")
        return orig_conn(self_s, addr)

    socket.socket.connect = _blk  # type: ignore[method-assign]
    try:
        r = client.post(
            "/api/v1/reasoning/preview",
            json={
                "age": 42,
                "sex": "M",
                "chief_complaint": "chest pain",
                "observed_answers": {"E_53": {"presence_status": "PRESENT", "value": None}},
                "research_mode": "MULTI_ENGINE_RESEARCH",
                "license_profile": "research_only",
            },
        )
        assert r.status_code == 200
        assert outbound == []
    finally:
        socket.socket.connect = orig_conn  # type: ignore[method-assign]


def test_bounded_lru_eviction():
    mgr = BoundedRuntimeArtifactManager(max_cached_association=2)
    mgr.get_association_engine("unrestricted", 1)
    mgr.get_association_engine("unrestricted", 4)
    mgr.get_association_engine("research_only", 1)
    summ = mgr.status_summary()
    assert len(summ["cached_association_bundles"]) == 2
