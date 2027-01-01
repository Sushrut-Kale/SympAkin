"""Phase 13 Backend Integration, E2E Adaptive Interview, Security, Concurrency & Fault-Tolerance Tests."""

from __future__ import annotations

import json
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.app.config.settings import Settings
from backend.app.main import create_app
from backend.app.safety.screener import SafetyScreener
from backend.app.services.assessment_service import AssessmentService
from ml.preprocessing.ddxplus_builder import build_split_arrays
from ml.preprocessing.leakage_prevention import LockedSplitGuard, PatientSimulatorView


@pytest.fixture()
def isolated_client(tmp_path: Path):
    settings = Settings(
        env="test",
        dataset_snapshot_version="V2_FROZEN_2026_12_24",
        model_dir=Path(r"S:\SympAkin\artifacts\models\ddxplus_bayesian_eig_v3"),
        session_db_path=tmp_path / "test_sessions.db",
        session_ttl_seconds=3600,
        default_max_questions=10,
        min_eig_threshold=0.015,
        entropy_abstention_threshold=2.8,
        confidence_abstention_threshold=0.25,
        max_body_bytes=4096,
        rate_limit_per_minute=300,
        allowed_origins=("http://127.0.0.1:3000",),
        admin_key="test-admin-secret-key",
    )
    app = create_app(settings_override=settings)
    with TestClient(app) as client:
        yield client, settings


def test_health_version_and_admin_auth(isolated_client) -> None:
    client, _ = isolated_client
    r1 = client.get("/health/live")
    assert r1.status_code == 200 and r1.json()["status"] == "alive"

    r2 = client.get("/health/ready")
    assert r2.status_code == 200 and r2.json()["sqlite_integrity_ok"] is True

    r3 = client.get("/api/v1/system/version")
    assert r3.status_code == 200 and r3.json()["dataset_snapshot_version"] == "V2_FROZEN_2026_12_24"

    # Admin endpoint must reject missing/bad key
    assert client.get("/api/v1/models/status").status_code == 403
    assert client.get("/api/v1/models/status", headers={"X-Admin-Key": "wrong"}).status_code == 403
    ok_adm = client.get("/api/v1/models/status", headers={"X-Admin-Key": "test-admin-secret-key"})
    assert ok_adm.status_code == 200
    assert "artifact_checksum" in ok_adm.json()


def test_e2e_adaptive_interview_with_real_validate_patient(isolated_client) -> None:
    client, _ = isolated_client
    meta = json.loads(Path(r"S:\SympAkin\artifacts\cache\ddxplus_prepared\ddxplus_metadata.json").read_text(encoding="utf-8"))
    va = build_split_arrays("validate", LockedSplitGuard(allow_locked_test=False), "validate", meta=meta)
    vocab = meta["vocab_tokens"]
    base_evs = meta["base_evidences"]

    # Pick deterministic validation patient #0
    row_x = va["X"][0].toarray().ravel()
    hidden = {}
    for ci in row_x.nonzero()[0]:
        tok = vocab[int(ci)]
        if "@" in tok:
            be, val = tok.split("@", 1)
            hidden[be] = val
        else:
            hidden[tok] = True
    init_eid = base_evs[int(va["init_ev_idx"][0])]
    sim = PatientSimulatorView(
        patient_id=str(va["patient_ids"][0]),
        age=float(va["age"][0]),
        sex="M" if va["sex_m"][0] == 1 else "F",
        initial_evidence=init_eid,
        hidden_evidences=hidden,
        hidden_diagnosis=meta["diseases"][int(va["y"][0])]["disease_id"],
    )

    start = client.post(
        "/api/v1/assessment/start",
        json={"age": sim._age, "sex": sim._sex, "chief_complaint": init_eid, "max_questions": 8, "include_kg_context": False},
    )
    assert start.status_code == 200
    sdata = start.json()
    sid, tok = sdata["session_id"], sdata["session_token"]
    hdrs = {"X-Session-Token": tok}

    # Verify ownership enforcement: wrong token blocked 403
    assert client.get(f"/api/v1/assessment/{sid}/state", headers={"X-Session-Token": "attacker-token"}).status_code == 403

    cur_q = sdata["next_question"]
    rev = sdata["revision"]
    for step in range(8):
        if not cur_q:
            break
        eid = cur_q["evidence_id"]
        ans = sim.answer_question(eid, default_binary=False)
        pst = "PRESENT" if (ans is True or isinstance(ans, str)) else "ABSENT"
        val = ans if isinstance(ans, str) else None
        r = client.post(
            f"/api/v1/assessment/{sid}/answer",
            headers=hdrs,
            json={"evidence_id": eid, "presence_status": pst, "value": val, "expected_revision": rev, "idempotency_key": f"k_{step}"},
        )
        assert r.status_code == 200
        rdata = r.json()
        assert rdata["revision"] == rev + 1

        # Idempotent replay must NOT mutate revision!
        replay = client.post(
            f"/api/v1/assessment/{sid}/answer",
            headers=hdrs,
            json={"evidence_id": eid, "presence_status": pst, "value": val, "expected_revision": rev, "idempotency_key": f"k_{step}"},
        )
        assert replay.status_code == 200
        assert replay.json()["idempotent_replay"] is True
        assert replay.json()["revision"] == rev + 1

        rev = rdata["revision"]
        cur_q = rdata["next_question"]
        if rdata["state"] != "QUESTION_PENDING":
            break

    diff = client.get(f"/api/v1/assessment/{sid}/differential", headers=hdrs)
    assert diff.status_code == 200 and len(diff.json()["candidates"]) > 0

    exp = client.get(f"/api/v1/assessment/{sid}/explanation", headers=hdrs)
    assert exp.status_code == 200 and "supporting_evidence" in exp.json()

    fin = client.post(f"/api/v1/assessment/{sid}/finish", headers=hdrs)
    assert fin.status_code == 200

    # Submitting answer after completion blocked 409
    after_done = client.post(
        f"/api/v1/assessment/{sid}/answer",
        headers=hdrs,
        json={"evidence_id": "E_91", "presence_status": "UNKNOWN"},
    )
    assert after_done.status_code == 409

    # Delete & confirm gone 404
    assert client.delete(f"/api/v1/assessment/{sid}", headers=hdrs).status_code == 200
    assert client.get(f"/api/v1/assessment/{sid}/state", headers=hdrs).status_code == 404


def test_safety_escalation_ood_and_contradiction(isolated_client) -> None:
    client, _ = isolated_client
    # Emergency chest pain + shortness of breath triggers immediate escalation
    esc = client.post(
        "/api/v1/assessment/start",
        json={"age": 62, "sex": "M", "chief_complaint": "severe chest pain and shortness of breath", "include_kg_context": False},
    )
    assert esc.status_code == 200
    assert esc.json()["state"] == "ESCALATION_REQUIRED"
    assert esc.json()["safety_screen"]["escalation_required"] is True

    # Unsupported out-of-distribution presentation
    ood = client.post(
        "/api/v1/assessment/start",
        json={"age": 25, "sex": "F", "chief_complaint": "quantum zxqy unrecognized symptom", "include_kg_context": False},
    )
    assert ood.status_code == 200
    assert ood.json()["state"] == "UNSUPPORTED_PRESENTATION"

    # Contradictory evidence detection (pain ABSENT E_53 then pain location PRESENT E_55)
    st = client.post("/api/v1/assessment/start", json={"age": 30, "sex": "M", "chief_complaint": "fever", "include_kg_context": False}).json()
    hdrs = {"X-Session-Token": st["session_token"]}
    r1 = client.post(f"/api/v1/assessment/{st['session_id']}/answer", headers=hdrs, json={"evidence_id": "E_53", "presence_status": "ABSENT"}).json()
    assert r1["state"] == "QUESTION_PENDING"
    r2 = client.post(f"/api/v1/assessment/{st['session_id']}/answer", headers=hdrs, json={"evidence_id": "E_55", "presence_status": "PRESENT"}).json()
    assert r2["safety_screen"]["contradictory_evidence"] is True


def test_security_injection_payload_limit_and_unknown_fields(isolated_client) -> None:
    client, _ = isolated_client
    # Unknown extra field blocked by Pydantic extra="forbid"
    r_extra = client.post("/api/v1/assessment/start", json={"age": 30, "sex": "M", "chief_complaint": "fever", "diagnosis_id": "HACK"})
    assert r_extra.status_code == 422

    # Payload exceeding max_body_bytes (4096) rejected 413
    r_big = client.post("/api/v1/assessment/start", content=b"{" + b"a" * 5000 + b"}", headers={"Content-Type": "application/json"})
    assert r_big.status_code == 413

    # SQL injection string does not corrupt SQLite or crash
    r_sqli = client.post("/api/v1/assessment/start", json={"age": 30, "sex": "M", "chief_complaint": "fever'; DROP TABLE assessment_sessions; --", "include_kg_context": False})
    assert r_sqli.status_code == 200
    assert client.get("/health/ready").json()["sqlite_integrity_ok"] is True


def test_concurrent_optimistic_locking_and_backup_restore(isolated_client, tmp_path: Path) -> None:
    client, settings = isolated_client
    st = client.post("/api/v1/assessment/start", json={"age": 40, "sex": "F", "chief_complaint": "cough", "include_kg_context": False}).json()
    sid, rev = st["session_id"], st["revision"]
    hdrs = {"X-Session-Token": st["session_token"]}

    def send_concurrent(eid: str) -> int:
        r = client.post(
            f"/api/v1/assessment/{sid}/answer",
            headers=hdrs,
            json={"evidence_id": eid, "presence_status": "PRESENT", "expected_revision": rev},
        )
        return r.status_code

    with ThreadPoolExecutor(max_workers=4) as ex:
        statuses = list(ex.map(send_concurrent, ["E_91", "E_88", "E_148", "E_181"]))

    assert statuses.count(200) == 1
    assert all(s in (200, 409) for s in statuses)

    # Verify DB backup integrity
    svc: AssessmentService = client.app.state.assessment_service
    bk = svc.sessions.backup_database(tmp_path / "backup_sessions.db")
    assert bk.exists()
    conn = sqlite3.connect(str(bk))
    assert conn.execute("PRAGMA integrity_check;").fetchone()[0] == "ok"
    conn.close()


def test_safety_subsystem_failure_fails_closed(tmp_path: Path) -> None:
    settings = Settings(
        env="test",
        dataset_snapshot_version="V2_FROZEN_2026_12_24",
        model_dir=Path(r"S:\SympAkin\artifacts\models\ddxplus_bayesian_eig_v3"),
        session_db_path=tmp_path / "failclosed.db",
        session_ttl_seconds=3600,
        default_max_questions=10,
        min_eig_threshold=0.015,
        entropy_abstention_threshold=2.8,
        confidence_abstention_threshold=0.25,
        max_body_bytes=4096,
        rate_limit_per_minute=120,
        allowed_origins=("http://127.0.0.1:3000",),
        admin_key="k",
    )
    app = create_app(settings_override=settings)
    with TestClient(app) as client:
        # Inject unavailable safety subsystem -> backend MUST fail 503, never return false success
        client.app.state.assessment_service.safety = SafetyScreener(initialized=False)
        res = client.post("/api/v1/assessment/start", json={"age": 30, "sex": "M", "chief_complaint": "fever"})
        assert res.status_code == 503
        assert res.json()["error_code"] == "SAFETY_SUBSYSTEM_UNAVAILABLE"


def test_rate_limiter_session_expiry_and_kg_retrieval(tmp_path: Path) -> None:
    # 1. Session expiry (TTL=-1 forces expired)
    s_exp = Settings(
        env="test",
        dataset_snapshot_version="V2_FROZEN_2026_12_24",
        model_dir=Path(r"S:\SympAkin\artifacts\models\ddxplus_bayesian_eig_v3"),
        session_db_path=tmp_path / "exp.db",
        session_ttl_seconds=-10,
        default_max_questions=5,
        min_eig_threshold=0.015,
        entropy_abstention_threshold=2.8,
        confidence_abstention_threshold=0.25,
        max_body_bytes=65536,
        rate_limit_per_minute=4,
        allowed_origins=("http://127.0.0.1:3000",),
        admin_key="k",
    )
    app = create_app(settings_override=s_exp)
    with TestClient(app) as client:
        r_start = client.post("/api/v1/assessment/start", json={"age": 30, "sex": "M", "chief_complaint": "fever", "include_kg_context": True})
        assert r_start.status_code == 200
        sid, tok = r_start.json()["session_id"], r_start.json()["session_token"]
        r_state = client.get(f"/api/v1/assessment/{sid}/state", headers={"X-Session-Token": tok})
        assert r_state.status_code == 410 and r_state.json()["error_code"] == "SESSION_EXPIRED"

        # 2. Rate limiting triggers 429 cleanly after 4 requests/min
        assert client.get("/health/live").status_code == 200
        assert client.get("/health/live").status_code == 200
        r_rl = client.get("/health/live")
        assert r_rl.status_code == 429 and r_rl.json()["error_code"] == "RATE_LIMIT_EXCEEDED"

    # 3. Direct KG retrieval & Tier A/B enforcement check
    from backend.app.knowledge_graph.retriever import KnowledgeGraphRetriever
    kg = KnowledgeGraphRetriever()
    assocs = kg.retrieve_tier_b_associations(["fever", "cough"], limit=3)
    assert len(assocs) >= 1
    assert all(a["score_type"] == "ASSOCIATION_OVERLAP_COUNT_NOT_PROBABILITY" for a in assocs)
    assert all(a["research_tier"] in ("TIER A", "TIER B") for a in assocs)
    prof = kg.get_disease_profile("ICD10CM:J069")
    assert prof is not None and prof["research_tier"] in ("TIER A", "TIER B")


def test_next_question_endpoint_validation_errors_and_purge(isolated_client) -> None:
    client, _ = isolated_client
    st = client.post("/api/v1/assessment/start", json={"age": 28, "sex": "F", "chief_complaint": "fever", "include_kg_context": False}).json()
    sid, tok = st["session_id"], st["session_token"]
    hdrs = {"X-Session-Token": tok}

    nq = client.get(f"/api/v1/assessment/{sid}/next-question", headers=hdrs)
    assert nq.status_code == 200 and nq.json()["next_question"] is not None

    # Unknown evidence_id raises 422
    bad_ev = client.post(f"/api/v1/assessment/{sid}/answer", headers=hdrs, json={"evidence_id": "E_DOES_NOT_EXIST", "presence_status": "PRESENT"})
    assert bad_ev.status_code == 422

    # Missing session token raises 403
    assert client.get(f"/api/v1/assessment/{sid}/next-question").status_code == 403

    # Unknown evidence submitted with UNKNOWN preserves neutrality and proceeds
    q_eid = nq.json()["next_question"]["evidence_id"]
    r_unk = client.post(f"/api/v1/assessment/{sid}/answer", headers=hdrs, json={"evidence_id": q_eid, "presence_status": "UNKNOWN"})
    assert r_unk.status_code == 200

    # Duplicate evidence blocked 422
    r_dup = client.post(f"/api/v1/assessment/{sid}/answer", headers=hdrs, json={"evidence_id": q_eid, "presence_status": "ABSENT"})
    assert r_dup.status_code == 422

    svc: AssessmentService = client.app.state.assessment_service
    assert svc.sessions.purge_expired_sessions() >= 0


def test_legacy_complaint_remains_pending(isolated_client):
    client, _ = isolated_client
    result = client.post("/api/v1/assessment/start", json={"chief_complaint": "I have fever but no cough."})
    assert result.status_code == 200
    body = result.json()
    assert body["confirmation_required"]
    proposals = {p["evidence_id"]: p["proposed_assertion"] for p in body["pending_proposals"]}
    assert proposals["E_91"] == "PRESENT"
    assert proposals["E_201"] == "ABSENT"
    session = client.app.state.assessment_service.sessions.get_session(body["session_id"], body["session_token"])
    assert session["payload"]["observed_answers"] == {}


@pytest.mark.parametrize("text", ["My left knee hurts, not the right.", "Actually, I meant two days, not two weeks."])
def test_opening_correction_has_no_prior_evidence(isolated_client, text):
    client, _ = isolated_client
    result = client.post("/api/v1/conversation/start", json={"initial_message": text})
    assert result.status_code == 200
    assert result.json()["confirmed_evidence_count"] == 0
