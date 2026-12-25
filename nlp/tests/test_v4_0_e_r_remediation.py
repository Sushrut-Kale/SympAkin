"""SYMPAKIN V4.0-E-R Comprehensive Remediation, Negation, Confirmation-First & Integrity Tests."""
from __future__ import annotations

import json
import socket
import sys
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path("S:/SympAkin")
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.app.config.settings import load_settings
from backend.app.main import create_app
from backend.app.safety.screener import SafetyScreener
from backend.app.services.assessment_service import AssessmentService
from nlp.annotation.human_review_workflow import validate_imported_human_review
from nlp.context.context_resolver import resolve_entity_context
from nlp.core.configuration import load_nlp_config
from nlp.core.resources import get_spell_checker, get_terminology_index
from nlp.evaluation.run_frozen_v4_0_d_baseline import verify_snapshot_hashes
from nlp.hybrid.hybrid_ner import run_hybrid_ner
from nlp.hybrid.hybrid_pipeline import HybridMedicalNLPPipeline
from nlp.preprocessing.normalizer import normalize_clinical_input

NEGATION_CHALLENGE_CASES = [
    ("fever without cough, headache present", [("fever", "PRESENT"), ("cough", "ABSENT"), ("headache", "PRESENT")]),
    ("No fever, cough, or headache.", [("fever", "ABSENT"), ("cough", "ABSENT"), ("headache", "ABSENT")]),
    ("No nausea or vomiting, abdominal pain present", [("nausea", "ABSENT"), ("vomiting", "ABSENT"), ("abdominal pain", "PRESENT")]),
    ("I have a cough, no fever, and severe headache", [("cough", "PRESENT"), ("fever", "ABSENT"), ("headache", "PRESENT")]),
    ("fever without cough or chills, headache present", [("fever", "PRESENT"), ("cough", "ABSENT"), ("chills", "ABSENT"), ("headache", "PRESENT")]),
    ("Denies nausea, vomiting, or diarrhea.", [("nausea", "ABSENT"), ("vomiting", "ABSENT"), ("diarrhea", "ABSENT")]),
    ("I had fever yesterday, but not now", [("fever", "ABSENT")]),
    ("I previously denied cough, but now I have it", [("cough", "PRESENT")]),
    ("My mother has asthma, and I have a cough", [("asthma", "PRESENT"), ("cough", "PRESENT")]),
    ("I have no history of asthma.", [("asthma", "ABSENT")]),
    ("I cannot say I do not have a headache.", [("headache", "PRESENT")]),
    ("I don't think the headache is severe.", [("headache", "PRESENT")]),
    ("If I develop chest pain tomorrow, what should I do?", [("chest pain", "UNKNOWN")]),
    ("Chest pain without shortness of breath, dizziness present", [("chest pain", "PRESENT"), ("shortness of breath", "ABSENT"), ("dizziness", "PRESENT")]),
    ("I had a cough last week, but it is gone now.", [("cough", "ABSENT")]),
]


def test_p0_negation_scope_and_experiencer_challenge_suite() -> None:
    for text, expectations in NEGATION_CHALLENGE_CASES:
        low = text.lower()
        for span_txt, expected_assertion in expectations:
            s = low.index(span_txt.lower())
            e = s + len(span_txt)
            ctx = resolve_entity_context(text, s, e, span_txt)
            assert ctx["assertion"] == expected_assertion, f"Failed '{span_txt}' in '{text}': got {ctx}"

    # Verify experiencer split explicitly
    m_asthma = resolve_entity_context("My mother has asthma, and I have a cough", 14, 20, "asthma")
    m_cough = resolve_entity_context("My mother has asthma, and I have a cough", 35, 40, "cough")
    assert m_asthma["experiencer"] == "FAMILY_MEMBER"
    assert m_cough["experiencer"] == "PATIENT"

    # Pipeline check on former failing dev_sim case
    pipe = HybridMedicalNLPPipeline(license_profile="unrestricted", worker_client=None)
    out = pipe.analyze("fever without cough, headache present")
    by_eid = {u["evidence_id"]: u["presence_status"] for u in out["accepted_evidence"]}
    assert by_eid == {"E_91": "PRESENT", "E_201": "ABSENT", "E_53": "PRESENT"}


def test_p0_confirmation_bypass_rejected_everywhere(tmp_path: Path) -> None:
    from backend.app.core.exceptions import ValidationInputError
    cfg = replace(load_settings(), session_db_path=tmp_path / "bypass.db", nlp_license_profile="unrestricted", nlp_auto_spawn_worker=False)
    app = create_app(cfg)
    with TestClient(app) as client:
        # API rejects confirmation_mode override and extra hidden fields with HTTP 422
        r_bad = client.post("/api/v1/assessment/start-nl", json={
            "age": 30, "sex": "F",
            "chief_complaint_text": "I have fever",
            "confirmation_mode": "auto_commit_legacy",
        })
        assert r_bad.status_code == 422

        s = client.post("/api/v1/assessment/start-nl", json={
            "age": 30, "sex": "F",
            "chief_complaint_text": "I have fever",
        }).json()
        r_bad2 = client.post(
            f"/api/v1/assessment/{s['session_id']}/answer-nl",
            headers={"X-Session-Token": s["session_token"]},
            json={"user_text": "cough", "confirmation_mode": "auto_commit_legacy"},
        )
        assert r_bad2.status_code == 422

    svc = AssessmentService(cfg)
    with pytest.raises(ValidationInputError):
        svc.start_assessment_nl(30, "F", "fever", confirmation_mode="auto_commit_legacy")
    s_ok = svc.start_assessment_nl(30, "F", "fever")
    with pytest.raises(ValidationInputError):
        svc.submit_answer_nl(s_ok["session_id"], s_ok["session_token"], "cough", confirmation_mode="auto_commit_legacy")


def test_p0_confirmation_first_policy_c_and_safety_independence(tmp_path: Path) -> None:
    cfg = replace(load_settings(), session_db_path=tmp_path / "er_polc.db", nlp_license_profile="unrestricted", nlp_auto_spawn_worker=False)
    app = create_app(cfg)
    with TestClient(app) as client:
        # 1. start-nl stages proposals (AWAITING_CONFIRMATION) & leaves observed_answers == 0!
        s = client.post("/api/v1/assessment/start-nl", json={
            "age": 35, "sex": "F",
            "chief_complaint_text": "fever without cough, headache present",
            "max_questions": 6,
        })
        assert s.status_code == 200
        sd = s.json()
        sid, tok, rev = sd["session_id"], sd["session_token"], sd["revision"]
        hdr = {"X-Session-Token": tok}
        assert sd["confirmation_policy"] == "POLICY_C_CONFIRMATION_FIRST"
        assert sd["confirmation_required"] is True
        assert len(sd["mapped_initial_evidence"]) == 0
        assert len(sd["pending_proposals"]) >= 3

        st0 = client.get(f"/api/v1/assessment/{sid}/state", headers=hdr).json()
        assert st0["observed_evidence_count"] == 0
        assert st0["pending_proposals_count"] == len(sd["pending_proposals"])

        props_before = client.get(f"/api/v1/assessment/{sid}/proposals", headers=hdr).json()
        assert props_before["active_pending_count"] == len(sd["pending_proposals"])
        eids = {p["evidence_id"]: p for p in props_before["pending_proposals"]}
        assert eids["E_91"]["proposed_assertion"] == "PRESENT"
        assert eids["E_201"]["proposed_assertion"] == "ABSENT"
        assert eids["E_53"]["proposed_assertion"] == "PRESENT"

        # 2. REJECT one proposal + stage CORRECT on another + CONFIRM one in an atomic batch (Section 10 two-step confirmation for corrections)
        conf_res = client.post(
            f"/api/v1/assessment/{sid}/evidence-confirm",
            headers=hdr,
            json={
                "items": [
                    {"proposal_id": eids["E_91"]["proposal_id"], "action": "CONFIRM"},
                    {"proposal_id": eids["E_201"]["proposal_id"], "action": "REJECT"},
                    {"proposal_id": eids["E_53"]["proposal_id"], "action": "CORRECT", "presence_status": "ABSENT"},
                ],
                "expected_revision": rev,
            },
        )
        assert conf_res.status_code == 200
        cd = conf_res.json()
        assert cd["confirmed_items_count"] == 1  # Only E_91 confirmed so far; E_53 correction staged pending explicit confirmation
        assert cd["rejected_items_count"] == 1
        assert cd["corrected_items_count"] == 1
        assert cd["correction_confirmation_required"] is True

        # Confirm the newly staged server-owned corrected proposal for E_53
        corr_pid = cd["staged_correction_proposals"][0]["proposal_id"]
        conf_corr = client.post(
            f"/api/v1/assessment/{sid}/evidence-confirm",
            headers=hdr,
            json={
                "items": [{"proposal_id": corr_pid, "action": "CONFIRM"}],
                "expected_revision": cd["revision"],
            },
        )
        assert conf_corr.status_code == 200
        assert conf_corr.json()["confirmed_items_count"] == 1

        st1 = client.get(f"/api/v1/assessment/{sid}/state", headers=hdr).json()
        assert st1["observed_evidence_count"] == 2
        assert st1["pending_proposals_count"] == 0

        # Trying to re-confirm an already REJECTED/CONFIRMED proposal fails cleanly (422)
        reconf = client.post(
            f"/api/v1/assessment/{sid}/evidence-confirm",
            headers=hdr,
            json={"items": [{"proposal_id": eids["E_201"]["proposal_id"], "action": "CONFIRM"}], "expected_revision": st1["revision"]},
        )
        assert reconf.status_code == 422

        # 3. answer-nl stages proposals without auto-committing & CONFIRM_ALL commits atomically
        ans_res = client.post(
            f"/api/v1/assessment/{sid}/answer-nl",
            headers=hdr,
            json={"user_text": "Yes, I also have diarrhea and sore throat.", "expected_revision": st1["revision"]},
        )
        assert ans_res.status_code == 200
        ad = ans_res.json()
        assert ad["committed_count"] == 0
        assert ad["confirmation_required"] is True
        st2 = client.get(f"/api/v1/assessment/{sid}/state", headers=hdr).json()
        assert st2["observed_evidence_count"] == 2  # Still 2 prior to confirmation!

        conf_all = client.post(
            f"/api/v1/assessment/{sid}/evidence-confirm",
            headers=hdr,
            json={"batch_action": "CONFIRM_ALL", "expected_revision": st2["revision"]},
        )
        assert conf_all.status_code == 200
        st3 = client.get(f"/api/v1/assessment/{sid}/state", headers=hdr).json()
        assert st3["observed_evidence_count"] > 2

        # 4. REJECT_ALL on answer-nl preserves observed_answers count
        ans2 = client.post(
            f"/api/v1/assessment/{sid}/answer-nl",
            headers=hdr,
            json={"user_text": "I have mild fatigue.", "expected_revision": st3["revision"]},
        ).json()
        obs_before_rej = client.get(f"/api/v1/assessment/{sid}/state", headers=hdr).json()["observed_evidence_count"]
        rej_all = client.post(
            f"/api/v1/assessment/{sid}/evidence-confirm",
            headers=hdr,
            json={"batch_action": "REJECT_ALL", "expected_revision": ans2["revision"]},
        )
        assert rej_all.status_code == 200
        assert client.get(f"/api/v1/assessment/{sid}/state", headers=hdr).json()["observed_evidence_count"] == obs_before_rej

        # 5. Red-flag in start-nl & answer-nl escalates IMMEDIATELY BEFORE patient confirmation!
        emerg = client.post("/api/v1/assessment/start-nl", json={
            "age": 55, "sex": "M",
            "chief_complaint_text": "Crushing chest pain and shortness of breath",
        })
        assert emerg.status_code == 200
        ed = emerg.json()
        assert ed["state"] == "ESCALATION_REQUIRED"
        assert ed["safety_screen"]["escalation_required"] is True
        assert len(ed["mapped_initial_evidence"]) == 0


def test_p1_hybrid_ner_preserves_biomedbert_symptoms_and_unsupported() -> None:
    cfg = load_nlp_config()
    lex = get_terminology_index(cfg)
    speller = get_spell_checker(cfg, lex)

    # Simulate biomedical abstract text (>220 chars) where rule dictionary overlaps a BiomedBERT SYMPTOM span
    long_text = (
        "Clinical evaluation demonstrated persistent exertional dyspnea, bilateral lower-extremity edema, "
        "paroxysmal nocturnal dyspnea, and intermittent orthopnea over three weeks without documented myocardial ischemia. "
        "Patient also presented with brittle yellowed fingernails and mild fatigue during routine outpatient follow-up."
    )
    disp_s = long_text.index("exertional dyspnea")
    disp_e = disp_s + len("exertional dyspnea")
    nn_spans = [
        {"start": disp_s, "end": disp_e, "label": "SYMPTOM", "confidence": 0.91, "text": "exertional dyspnea"},
    ]
    hyb, _ = run_hybrid_ner(normalize_clinical_input(long_text, cfg.max_input_chars), lex, speller, cfg, nn_spans, "biomed_test")
    assert any(h.orig_start == disp_s and h.orig_end == disp_e and h.entity_type == "SYMPTOM" for h in hyb)


def test_p2_baseline_v4_0_d_snapshot_and_human_review_honesty() -> None:
    assert verify_snapshot_hashes() is True
    hr = validate_imported_human_review(ROOT / "nlp" / "data" / "annotations" / "human_review_queue_v4_0_b.csv")
    assert hr["total_rows"] == 750
    assert hr["accepted_adjudicated"] == 0
    assert hr["pending_human_review"] == 750


def test_p2_offline_isolation_confirmation_first(tmp_path: Path) -> None:
    orig_conn = socket.socket.connect
    outbound = []

    def _guard(self, addr):
        host = str(addr[0]) if isinstance(addr, tuple) and addr else str(addr)
        if host not in ("127.0.0.1", "::1", "localhost"):
            outbound.append(addr)
            raise RuntimeError(f"BLOCKED_OUTBOUND:{addr}")
        return orig_conn(self, addr)

    socket.socket.connect = _guard
    try:
        cfg = replace(load_settings(), session_db_path=tmp_path / "offline_er.db", nlp_license_profile="unrestricted", nlp_auto_spawn_worker=False)
        svc = AssessmentService(cfg)
        st = svc.start_assessment_nl(40, "M", "fever without cough, headache present")
        assert st["confirmation_policy"] == "POLICY_C_CONFIRMATION_FIRST"
        assert len(outbound) == 0
    finally:
        socket.socket.connect = orig_conn
