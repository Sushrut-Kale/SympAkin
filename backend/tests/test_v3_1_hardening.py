"""SYMPAKIN V3.1 Hardening, Adversarial Leakage, Fault-Injection & Offline Verification Tests."""

from __future__ import annotations

import json
import socket
from pathlib import Path

import duckdb
import numpy as np
import pytest
from fastapi.testclient import TestClient

from backend.app.config.settings import Settings
from backend.app.core.exceptions import RepositoryUnavailableError
from backend.app.explainability.explainer import build_assessment_explanation
from backend.app.inference.math_engine import (
    apply_temperature_scaling_log_probs,
    binary_evidence_log_likelihood,
    categorical_evidence_log_likelihood,
    expected_information_gain_binary_batch,
    expected_information_gain_multivalue,
    shannon_entropy_bits,
)
from backend.app.knowledge_graph.retriever import KnowledgeGraphRetriever
from backend.app.main import create_app
from backend.app.safety.screener import CHEST_PAIN_E55_V_CODES, SafetyScreener
from backend.app.terminology.resolver import TerminologyResolver
from ml.preprocessing.leakage_prevention import (
    LeakageViolationError,
    PatientSimulatorView,
)


@pytest.fixture()
def v31_client(tmp_path: Path):
    settings = Settings(
        env="test",
        dataset_snapshot_version="V2_FROZEN_2026_12_24",
        model_dir=Path(r"S:\SympAkin\artifacts\models\ddxplus_bayesian_eig_v3"),
        session_db_path=tmp_path / "v31_sessions.db",
        session_ttl_seconds=3600,
        default_max_questions=10,
        min_eig_threshold=0.015,
        entropy_abstention_threshold=2.8,
        confidence_abstention_threshold=0.25,
        max_body_bytes=2048,
        rate_limit_per_minute=500,
        allowed_origins=("http://127.0.0.1:3000",),
        admin_key="v31-admin-key",
    )
    app = create_app(settings_override=settings)
    with TestClient(app) as client:
        yield client, settings


def test_defect_001_safety_negation_and_chest_pain_localization(v31_client) -> None:
    client, _ = v31_client
    screener = SafetyScreener(initialized=True)

    # 1. Negated red flag text MUST NOT trigger false emergency escalation
    res_neg = screener.screen(
        free_text_inputs=["patient denies chest pain, no fainting, no vomiting blood"],
        observed_answers={"E_91": {"presence_status": "PRESENT", "value": None}},
    )
    assert res_neg.escalation_required is False
    assert len(res_neg.triggered_rules) == 0

    # 2. Non-chest pain (e.g. headache V_165 / ankle V_21) + dyspnea MUST NOT falsely trigger RF_ACUTE_CHEST_CARDIORESPIRATORY
    res_non_chest = screener.screen(
        free_text_inputs=["ankle pain"],
        observed_answers={
            "E_53": {"presence_status": "PRESENT", "value": None},
            "E_55": {"presence_status": "PRESENT", "value": "V_21"},
            "E_66": {"presence_status": "PRESENT", "value": None},
        },
    )
    assert res_non_chest.escalation_required is False

    # 3. Genuine chest-localized pain (V_101 upper chest) + dyspnea E_66 MUST escalate
    res_chest = screener.screen(
        free_text_inputs=[],
        observed_answers={
            "E_55": {"presence_status": "PRESENT", "value": "V_101"},
            "E_66": {"presence_status": "PRESENT", "value": None},
        },
    )
    assert res_chest.escalation_required is True
    assert res_chest.triggered_rules[0]["rule_id"] == "RF_ACUTE_CHEST_CARDIORESPIRATORY"
    assert "V_101" in CHEST_PAIN_E55_V_CODES

    # 4. API level check: headache + dyspnea does not escalate under fixed rule
    st = client.post("/api/v1/assessment/start", json={"age": 30, "sex": "F", "chief_complaint": "headache", "include_kg_context": False}).json()
    hdrs = {"X-Session-Token": st["session_token"]}
    r_ans = client.post(
        f"/api/v1/assessment/{st['session_id']}/answer",
        headers=hdrs,
        json={"evidence_id": "E_66", "presence_status": "PRESENT"},
    )
    assert r_ans.status_code == 200
    assert r_ans.json()["safety_screen"]["escalation_required"] is False


def test_defect_002_idempotency_conflict_and_evidence_correction(v31_client) -> None:
    client, _ = v31_client
    st = client.post("/api/v1/assessment/start", json={"age": 40, "sex": "M", "chief_complaint": "fever", "include_kg_context": False}).json()
    sid, rev = st["session_id"], st["revision"]
    hdrs = {"X-Session-Token": st["session_token"]}

    # Initial answer with idempotency_key="key-1"
    r1 = client.post(
        f"/api/v1/assessment/{sid}/answer",
        headers=hdrs,
        json={"evidence_id": "E_201", "presence_status": "ABSENT", "expected_revision": rev, "idempotency_key": "key-1"},
    )
    assert r1.status_code == 200
    d_abs = client.get(f"/api/v1/assessment/{sid}/differential", headers=hdrs).json()

    # Exact replay with same payload + same key -> 200 idempotent_replay=True
    r_rep = client.post(
        f"/api/v1/assessment/{sid}/answer",
        headers=hdrs,
        json={"evidence_id": "E_201", "presence_status": "ABSENT", "expected_revision": rev, "idempotency_key": "key-1"},
    )
    assert r_rep.status_code == 200 and r_rep.json()["idempotent_replay"] is True

    # Different payload reusing same idempotency_key -> 409 IDEMPOTENCY_CONFLICT
    r_conf = client.post(
        f"/api/v1/assessment/{sid}/answer",
        headers=hdrs,
        json={"evidence_id": "E_201", "presence_status": "PRESENT", "expected_revision": rev, "idempotency_key": "key-1"},
    )
    assert r_conf.status_code == 409
    assert r_conf.json()["error_code"] == "IDEMPOTENCY_CONFLICT"

    # Evidence correction without flag blocked 422; WITH is_correction=True recomputes clean posterior without drift
    r_dup = client.post(
        f"/api/v1/assessment/{sid}/answer",
        headers=hdrs,
        json={"evidence_id": "E_201", "presence_status": "PRESENT"},
    )
    assert r_dup.status_code == 422

    r_corr = client.post(
        f"/api/v1/assessment/{sid}/answer",
        headers=hdrs,
        json={"evidence_id": "E_201", "presence_status": "PRESENT", "is_correction": True, "idempotency_key": "key-corr-1"},
    )
    assert r_corr.status_code == 200
    assert r_corr.json()["questions_asked"] == 1  # Correction does NOT inflate asked count
    d_pres = client.get(f"/api/v1/assessment/{sid}/differential", headers=hdrs).json()
    assert d_pres["candidates"][0] != d_abs["candidates"][0] or abs(d_pres["candidates"][0]["calibrated_benchmark_score"] - d_abs["candidates"][0]["calibrated_benchmark_score"]) > 1e-4


def test_defect_006_categorical_value_validation(v31_client) -> None:
    client, _ = v31_client
    st = client.post("/api/v1/assessment/start", json={"age": 35, "sex": "F", "chief_complaint": "fever", "include_kg_context": False}).json()
    hdrs = {"X-Session-Token": st["session_token"]}

    bad_val = client.post(
        f"/api/v1/assessment/{st['session_id']}/answer",
        headers=hdrs,
        json={"evidence_id": "E_55", "presence_status": "PRESENT", "value": "INVALID_CODE_999"},
    )
    assert bad_val.status_code == 422
    assert bad_val.json()["error_code"] == "INVALID_INPUT"

    ok_val = client.post(
        f"/api/v1/assessment/{st['session_id']}/answer",
        headers=hdrs,
        json={"evidence_id": "E_55", "presence_status": "PRESENT", "value": "V_101"},
    )
    assert ok_val.status_code == 200


def test_defect_004_and_005_fault_injection_and_chunked_limit(v31_client, monkeypatch) -> None:
    client, _ = v31_client

    # Chunked / headerless oversized payload bypassing Content-Length must still hit 413
    def gen_large():
        yield b'{"age": 30, "sex": "M", "chief_complaint": "' + (b"x" * 2500) + b'"}'

    r_chunk = client.post("/api/v1/assessment/start", content=gen_large(), headers={"Content-Type": "application/json"})
    assert r_chunk.status_code == 413
    assert r_chunk.json()["error_code"] == "PAYLOAD_TOO_LARGE"

    # DuckDB fault injection -> RepositoryUnavailableError (not raw 500)
    def broken_duck(*args, **kwargs):
        raise duckdb.IOException("simulated missing parquet")

    monkeypatch.setattr(duckdb, "connect", broken_duck)
    kg = KnowledgeGraphRetriever()
    with pytest.raises(RepositoryUnavailableError):
        kg.retrieve_tier_b_associations(["fever"])

    res = TerminologyResolver(Path(r"S:\SympAkin\artifacts\cache\ddxplus_prepared\ddxplus_metadata.json"))
    with pytest.raises(RepositoryUnavailableError):
        res.resolve_ontology_symptoms("fever")


def test_adversarial_simulator_isolation_and_immutability() -> None:
    hidden = {"E_91": True, "E_201": True}
    sim = PatientSimulatorView(
        patient_id="ADV_1",
        age=50.0,
        sex="F",
        initial_evidence="E_91",
        hidden_evidences=hidden,
        hidden_diagnosis="ICD10CM:J069",
    )
    # Mutating original caller dict must NOT leak into simulator or disclosed state
    hidden["E_66"] = True
    state = sim.initial_disclosed_state()

    # DisclosedState has no diagnosis or hidden_evidences attribute
    assert not hasattr(state, "hidden_diagnosis")
    assert not hasattr(state, "hidden_evidences")
    assert "E_201" not in state.observed_answers
    assert "E_66" not in state.observed_answers

    # Mutating frozen DisclosedState fails with FrozenInstanceError / TypeError
    with pytest.raises((AttributeError, TypeError)):
        state.observed_answers["E_201"] = True  # type: ignore[index]


def test_offline_socket_guard_e2e(v31_client, monkeypatch) -> None:
    client, _ = v31_client
    orig_connect = socket.socket.connect

    def guard_connect(self_sock, addr):
        host = addr[0] if isinstance(addr, (tuple, list)) and addr else str(addr)
        if host not in ("127.0.0.1", "localhost", "::1", ""):
            raise RuntimeError(f"Forbidden outbound network call: {addr}")
        return orig_connect(self_sock, addr)

    monkeypatch.setattr(socket.socket, "connect", guard_connect)
    r = client.post("/api/v1/assessment/start", json={"age": 32, "sex": "M", "chief_complaint": "fever", "include_kg_context": True})
    assert r.status_code == 200


def test_brute_force_eig_and_explainer_branches() -> None:
    # Exact brute force parity on 4-class, 3-question test
    post = np.array([0.4, 0.3, 0.2, 0.1], dtype=np.float64)
    p_yes = np.array([[0.9, 0.1, 0.5, 0.2], [0.2, 0.8, 0.7, 0.1], [0.5, 0.5, 0.5, 0.5]], dtype=np.float64)
    fast = expected_information_gain_binary_batch(post, p_yes)
    h0 = shannon_entropy_bits(post)
    for j in range(3):
        py_d = post * p_yes[j]
        pn_d = post * (1.0 - p_yes[j])
        p_y = float(np.sum(py_d))
        p_n = float(np.sum(pn_d))
        bf = h0 - (p_y * shannon_entropy_bits(py_d / p_y) + p_n * shannon_entropy_bits(pn_d / p_n))
        assert abs(float(fast[j]) - bf) < 1e-12

    # Neutral status yields exact 0.0 delta (never treats UNKNOWN/NOT_ASKED as ABSENT)
    assert np.all(categorical_evidence_log_likelihood(np.array([0.5, 0.5]), "UNKNOWN") == 0.0)
    assert np.all(categorical_evidence_log_likelihood(np.array([0.5, 0.5]), "NOT_ASKED") == 0.0)

    # Explainer branch check (supporting, contradictory, and unknown evidence)
    exp = build_assessment_explanation(
        posterior_probs=np.array([0.85, 0.15], dtype=np.float64),
        diseases=[
            {"disease_id": "D_1", "canonical_name": "URI"},
            {"disease_id": "D_2", "canonical_name": "Flu"},
        ],
        observed_answers={
            "E_91": {"presence_status": "PRESENT", "value": None},
            "E_201": {"presence_status": "ABSENT", "value": None},
            "E_66": {"presence_status": "UNKNOWN", "value": None},
        },
        base_ev_to_idx={"E_91": 0, "E_201": 1},
        p_base_given_d=np.array([[0.9, 0.1], [0.9, 0.1]], dtype=np.float64),
        prior_probs=np.array([0.5, 0.5], dtype=np.float64),
        evidence_meta={"E_91": {"question_en": "Fever?"}, "E_201": {"question_en": "Cough?"}, "E_66": {"question_en": "SOB?"}},
        question_history=[{"step": 1, "evidence_id": "E_201", "eig_bits": 0.25}],
        stopping_reason="MAX_QUESTIONS_REACHED",
        safety_result={"status": "CLEAR", "warnings": [], "triggered_rules": []},
    )
    assert len(exp["supporting_evidence"]) == 1
    assert len(exp["contradictory_evidence"]) == 1
    assert len(exp["unknown_or_uncertain_evidence"]) == 1
