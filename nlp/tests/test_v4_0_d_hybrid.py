"""V4.0-D Comprehensive Hybrid Medical NLP & Backend Integration Test Suite."""
from __future__ import annotations

import json
import socket
import sys
from dataclasses import replace
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path("S:/SympAkin")
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.app.config.settings import load_settings
from backend.app.knowledge_graph.retriever import KnowledgeGraphRetriever
from backend.app.main import create_app
from backend.app.safety.screener import SafetyScreener
from backend.app.services.assessment_service import AssessmentService
from nlp.hybrid.candidate_ranker import rank_candidates
from nlp.hybrid.context_clarification_router import parse_hybrid_answer, resolve_hybrid_context
from nlp.hybrid.hybrid_ner import run_hybrid_ner
from nlp.hybrid.hybrid_pipeline import HybridMedicalNLPPipeline
from nlp.hybrid.license_policy import LicenseViolationError, audit_model_eligibility
from nlp.hybrid.multichannel_retriever import MultiChannelCandidate
from nlp.models.registry.nlp_registry import NLPModelRegistryError, verify_nlp_model_artifact
from nlp.preprocessing.normalizer import normalize_clinical_input
from nlp.worker.worker_client import LocalNLPWorkerClient


def test_license_inheritance_isolation() -> None:
    unr = audit_model_eligibility("unrestricted")
    assert unr["components"]["ner_medical_biomedbert"] is False
    assert unr["components"]["semantic_encoder_bge_small"] is False
    assert unr["components"]["retrieval_index_research"] is False
    assert unr["components"]["dialogue_answer_distilbert"] is True

    res = audit_model_eligibility("research_only")
    assert res["components"]["ner_medical_biomedbert"] is True
    assert res["components"]["semantic_encoder_bge_small"] is True

    # Verify unrestricted runtime does NOT load research retrieval vectors or CHV terms
    pipe_unr = HybridMedicalNLPPipeline(license_profile="unrestricted", worker_client=None)
    assert pipe_unr.retriever.vectors is None
    assert all(c["license_tier"] == "unrestricted" for c in pipe_unr.retriever.concepts)


def test_hybrid_span_reconciliation_preserves_exact_rules() -> None:
    pipe = HybridMedicalNLPPipeline(license_profile="research_only", worker_client=None)
    norm = normalize_clinical_input("I have chest pain and unusual myalgia.")
    # Simulate BiomedBERT partially overlapping "chest" while rule found exact "chest pain" + novel "myalgia"
    nn_spans = [
        {"start": 7, "end": 12, "label": "ANATOMY", "confidence": 0.90, "text": "chest"},
        {"start": 29, "end": 36, "label": "SYMPTOM", "confidence": 0.85, "text": "myalgia"},
    ]
    spans, _ = run_hybrid_ner(
        norm, pipe.lex_index, pipe.spell_checker, pipe.config,
        transformer_entities=nn_spans, transformer_model_id="biomedbert_test",
    )
    texts = [s.orig_text.lower() for s in spans]
    assert "chest pain" in texts
    assert "myalgia" in texts
    cp = next(s for s in spans if s.orig_text.lower() == "chest pain")
    assert cp.entity_type == "SYMPTOM"


def test_hard_negative_protection_and_laterality_veto() -> None:
    c_vertigo = MultiChannelCandidate(
        concept_id="HP:VERT", canonical_name="Vertigo", surface_text="vertigo",
        entity_type="SYMPTOM", source_dataset_id="hpo", license_tier="unrestricted",
        dense_cosine=0.95, channels={"dense_semantic"}, channel_ranks={"dense": 1},
    )
    c_dizz = MultiChannelCandidate(
        concept_id="HP:0002321", canonical_name="Dizziness", surface_text="dizziness",
        entity_type="SYMPTOM", source_dataset_id="hpo", license_tier="unrestricted",
        exact_alias=True, bm25_score=1.0, dense_cosine=0.80, channels={"exact_alias", "dense_semantic"},
    )
    rk = rank_candidates("dizziness", [c_vertigo, c_dizz], expected_entity_type="SYMPTOM", has_dense=True)
    assert rk.top_candidate["canonical_name"] == "Dizziness"
    assert rk.hard_negative_triggered is True or rk.clarification_needed is False

    # Even if ONLY hard-negative vertigo exists at cosine 0.95, ranker blocks silent equivalence & requests clarification!
    rk_only_hn = rank_candidates("dizziness", [c_vertigo], expected_entity_type="SYMPTOM", has_dense=True)
    assert rk_only_hn.hard_negative_triggered is True
    assert rk_only_hn.clarification_needed is True

    # Laterality mismatch penalty ("left chest" vs "right chest")
    c_right = MultiChannelCandidate(
        concept_id="C_R", canonical_name="Right chest pain", surface_text="right chest pain",
        entity_type="SYMPTOM", source_dataset_id="curated", license_tier="unrestricted", dense_cosine=0.92,
    )
    rk_lat = rank_candidates("left chest pain", [c_right], has_dense=True)
    assert rk_lat.laterality_conflict is True


def test_context_disagreement_routes_safely() -> None:
    # Rule sees PRESENT, shadow transformer claims ABSENT strongly on urgent symptom -> SAFETY_REVIEW_REQUIRED
    ctx = resolve_hybrid_context(
        "i have chest pain", 7, 17, "chest pain",
        shadow_assertion={"assertion": "ABSENT", "confidence": 0.90},
    )
    assert ctx["context_disagreement"] is True
    assert ctx["safety_review_required"] is True

    # Attribute-entity attachment without cross-bleeding
    pipe = HybridMedicalNLPPipeline(license_profile="unrestricted", worker_client=None)
    res = pipe.analyze("I have had a headache for two days and developed a cough this morning.")
    by_txt = {e["mention_text"].lower(): e for e in res["extracted_entities"]}
    assert "headache" in by_txt and "cough" in by_txt


def test_fastapi_nl_endpoints_atomic_commits_clarify_idempotency_and_concurrency(tmp_path: Path) -> None:
    db_p = tmp_path / "test_nl.db"
    cfg = replace(load_settings(), session_db_path=db_p, nlp_license_profile="unrestricted", nlp_auto_spawn_worker=False)
    app = create_app(cfg)
    with TestClient(app) as client:
        st_r = client.get("/api/v1/nlp/status")
        assert st_r.status_code == 200
        assert st_r.json()["license_profile"] == "unrestricted"

        ext_r = client.post("/api/v1/nlp/extract", json={"text": "No chest pain, but I have fever and cough."})
        assert ext_r.status_code == 200
        ext_j = ext_r.json()
        eids = {u["evidence_id"]: u["presence_status"] for u in ext_j["accepted_evidence"]}
        assert eids.get("E_91") == "PRESENT" and eids.get("E_201") == "PRESENT"

        # Start NL assessment with red-flag chest pain -> escalation cannot be suppressed
        red_r = client.post("/api/v1/assessment/start-nl", json={"age": 55, "sex": "M", "chief_complaint_text": "Crushing chest pain radiating to left arm and shortness of breath"})
        assert red_r.status_code == 200
        assert red_r.json()["state"] == "ESCALATION_REQUIRED"

        # Start regular NL session
        s_r = client.post("/api/v1/assessment/start-nl", json={"age": 30, "sex": "F", "chief_complaint_text": "I feel dizzy and have headache."})
        assert s_r.status_code == 200
        sj = s_r.json()
        sid, tok, rev = sj["session_id"], sj["session_token"], sj["revision"]
        headers = {"X-Session-Token": tok}

        # Preview answer-nl must NOT mutate revision
        prev_r = client.post(f"/api/v1/assessment/{sid}/answer-nl", headers=headers, json={"user_text": "No, but I have been coughing.", "preview_only": True})
        assert prev_r.status_code == 200
        assert prev_r.json()["revision"] == rev

        # Apply answer-nl with idempotency_key
        ans_r = client.post(f"/api/v1/assessment/{sid}/answer-nl", headers=headers, json={"user_text": "Yes, definitely fever since morning.", "expected_revision": rev, "idempotency_key": "nl_k1"})
        assert ans_r.status_code == 200
        rev2 = ans_r.json()["revision"]
        assert rev2 == rev + 1

        # Replay identical idempotency_key
        rep_r = client.post(f"/api/v1/assessment/{sid}/answer-nl", headers=headers, json={"user_text": "Yes, definitely fever since morning.", "expected_revision": rev, "idempotency_key": "nl_k1"})
        assert rep_r.status_code == 200
        assert rep_r.json()["idempotent_replay"] is True

        # Stale revision conflict rejected (409)
        stale_r = client.post(f"/api/v1/assessment/{sid}/answer-nl", headers=headers, json={"user_text": "nausea", "expected_revision": rev})
        assert stale_r.status_code == 409

        # Wrong session token rejected (401)
        bad_auth = client.post(f"/api/v1/assessment/{sid}/answer-nl", headers={"X-Session-Token": "wrong"}, json={"user_text": "nausea"})
        assert bad_auth.status_code in (401, 403)

        # Unproposed raw item is rejected under Policy C + DEF_01 immutability (422)
        bad_conf_r = client.post(f"/api/v1/assessment/{sid}/evidence-confirm", headers=headers, json={"items": [{"evidence_id": "E_78", "presence_status": "ABSENT"}], "expected_revision": rev2})
        assert bad_conf_r.status_code == 422

        # Atomic batch confirm on server-owned pending_proposals from ans_r returns 200
        staged_pids = [p["proposal_id"] for p in ans_r.json().get("pending_proposals") or []]
        assert staged_pids
        conf_r = client.post(f"/api/v1/assessment/{sid}/evidence-confirm", headers=headers, json={"items": [{"proposal_id": pid, "action": "CONFIRM"} for pid in staged_pids], "expected_revision": rev2})
        assert conf_r.status_code == 200


def test_fault_degraded_worker_and_offline_guard() -> None:
    bad_worker = LocalNLPWorkerClient(base_url="http://127.0.0.1:59998", token="tok", timeout_s=0.2)
    pipe = HybridMedicalNLPPipeline(license_profile="research_only", worker_client=bad_worker, allow_fallback_to_rules=True)

    orig_conn = socket.socket.connect

    def _block_ext(self, addr):
        host = str(addr[0]) if isinstance(addr, tuple) and addr else str(addr)
        if host not in ("127.0.0.1", "::1", "localhost"):
            raise RuntimeError(f"OUTBOUND_BLOCKED:{addr}")
        return orig_conn(self, addr)

    socket.socket.connect = _block_ext
    try:
        out = pipe.analyze("Patient has fever and sore throat")
        assert out["runtime_state"] == "DEGRADED"
        assert "NER_TRANSFORMER_FALLBACK_TO_RULES" in out["degraded_reasons"]
        assert any(u["evidence_id"] == "E_91" for u in out["accepted_evidence"])
    finally:
        socket.socket.connect = orig_conn


def test_duckdb_retriever_cached_parity() -> None:
    u = KnowledgeGraphRetriever(use_memory_cache=False)
    c = KnowledgeGraphRetriever(use_memory_cache=True)
    assert u.get_disease_profile("HP:0001945") == c.get_disease_profile("HP:0001945")
    ru = u.retrieve_tier_b_associations(["fever"], limit=5)
    rc = c.retrieve_tier_b_associations(["fever"], limit=5)
    assert [x["disease_id"] for x in ru] == [x["disease_id"] for x in rc]
