"""SYMPAKIN V4.0-E Independent Evaluation, Regression, Isolation & Security Test Suite."""
from __future__ import annotations

import hashlib
import json
import socket
import sys
from dataclasses import replace
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

ROOT = Path("S:/SympAkin")
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.app.config.settings import load_settings
from backend.app.main import create_app
from backend.app.safety.screener import SafetyScreener
from backend.app.services.assessment_service import AssessmentService
from nlp.hybrid.hybrid_pipeline import HybridMedicalNLPPipeline
from nlp.models.registry.nlp_registry import NLPModelRegistryError, verify_nlp_model_artifact
from nlp.worker.worker_client import LocalNLPWorkerClient, WorkerUnavailableError


def test_frozen_release_supplement_and_protocol_present_and_untouched() -> None:
    supp_p = ROOT / "artifacts" / "nlp_v4_0_e" / "frozen_release" / "FROZEN_RELEASE_SUPPLEMENTARY_MANIFEST.json"
    prot_p = ROOT / "documentation" / "v4_0_e" / "NLP_EVALUATION_PROTOCOL_FROZEN.json"
    assert supp_p.is_file()
    assert prot_p.is_file()
    supp = json.loads(supp_p.read_text(encoding="utf-8"))
    assert supp["v2_verified"] == "67/67"
    assert supp["v4a_verified"] == "117/117"
    for name, m in supp["v4c_models"].items():
        assert m["model_ok"] and m["tokenizer_ok"] and m["calibration_ok"], f"Model tampered: {name}"
    for iname, idx in supp["v4c_indexes"].items():
        assert idx["vectors_ok"] and idx["concepts_ok"], f"Index tampered: {iname}"
    # Verify all 20 preserved V4.0-D behavior files in the immutable baseline snapshot match byte-for-byte
    import os
    verify_root = ROOT if os.environ.get("SYMPAKIN_VERIFY_LIVE_V4_0_D_FREEZE") == "1" else (ROOT / "artifacts" / "nlp_v4_0_e_r" / "v4_0_d_baseline_snapshot")
    assert len(supp["behavior_code_sha256"]) == 20
    for rel, expected_sha in supp["behavior_code_sha256"].items():
        h = hashlib.sha256((verify_root / rel).read_bytes()).hexdigest()
        assert h == expected_sha, f"Frozen V4.0-D behavior file changed: {rel}"


def test_evaluation_partition_strict_zero_overlap() -> None:
    diag = json.loads((ROOT / "artifacts" / "nlp_v4_0_e" / "frozen_release" / "_stage1_audit_and_dev_diag.json").read_text(encoding="utf-8"))
    lk = diag["leakage_and_exposure"]
    assert lk["ner_train_eval_text_overlap"] == 0
    assert lk["ner_val_eval_text_overlap"] == 0
    assert lk["semantic_train_eval_term_overlap"] == 0
    assert lk["semantic_val_eval_term_overlap"] == 0
    assert lk["answer_train_eval_qa_overlap"] == 0
    assert lk["answer_train_eval_conv_overlap"] == 0
    assert lk["context_train_eval_conv_overlap"] == 0


def test_incorrect_commit_regression_documented_not_concealed() -> None:
    reg_csv = ROOT / "documentation" / "v4_0_e" / "INCORRECT_EVIDENCE_COMMIT_REGISTER.csv"
    assert reg_csv.is_file()
    rows = reg_csv.read_text(encoding="utf-8").strip().splitlines()
    assert len(rows) == 6  # header + all 5 observed incorrect commits preserved!
    assert "E_53=ABSENT" in rows[1]


def test_unrestricted_license_profile_enforced_across_api_and_worker(tmp_path: Path) -> None:
    cfg = replace(load_settings(), session_db_path=tmp_path / "e_unr.db", nlp_license_profile="unrestricted", nlp_auto_spawn_worker=False)
    app = create_app(cfg)
    with TestClient(app) as client:
        st = client.get("/api/v1/nlp/status")
        assert st.status_code == 200
        assert st.json()["dense_channel_active"] is False
        # Request body injection attempt rejected cleanly
        bad = client.post("/api/v1/nlp/extract", json={"text": "fever", "nlp_license_profile": "research_only"})
        assert bad.status_code == 422

    unr_w = LocalNLPWorkerClient(license_profile="unrestricted", auto_spawn=True)
    try:
        with pytest.raises(PermissionError):
            unr_w.extract_ner("fever")
        with pytest.raises(PermissionError):
            unr_w.encode_texts(["fever"])
    finally:
        unr_w.shutdown()


def test_worker_auth_and_restart_and_graceful_degraded_fallback(tmp_path: Path) -> None:
    w = LocalNLPWorkerClient(license_profile="research_only", auto_spawn=True)
    try:
        assert w.health()["status"] == "HYBRID_READY"
        assert httpx.get(f"{w.base_url}/health", headers={"X-Worker-Token": "wrong"}, timeout=2.0).status_code == 401
        assert httpx.get(f"{w.base_url}/health", timeout=2.0).status_code == 401
    finally:
        w.shutdown()

    # Broken worker triggers graceful DEGRADED mode with zero crash
    dead_w = LocalNLPWorkerClient(base_url="http://127.0.0.1:59997", token="x", timeout_s=0.2)
    pipe = HybridMedicalNLPPipeline(license_profile="research_only", worker_client=dead_w, allow_fallback_to_rules=True)
    out = pipe.analyze("I have fever and cough")
    assert out["runtime_state"] == "DEGRADED"
    assert any(u["evidence_id"] == "E_91" for u in out["accepted_evidence"])


def test_preview_isolation_transaction_atomicity_and_safety_fail_closed(tmp_path: Path) -> None:
    cfg = replace(load_settings(), session_db_path=tmp_path / "e_tx.db", nlp_license_profile="unrestricted", nlp_auto_spawn_worker=False)
    app = create_app(cfg)
    with TestClient(app) as client:
        s = client.post("/api/v1/assessment/start-nl", json={"age": 42, "sex": "F", "chief_complaint_text": "I have fever."}).json()
        sid, tok, rev = s["session_id"], s["session_token"], s["revision"]
        hdr = {"X-Session-Token": tok}

        # Preview does NOT change revision or state
        p_res = client.post(f"/api/v1/assessment/{sid}/answer-nl", headers=hdr, json={"user_text": "Yes, nausea and cough.", "preview_only": True})
        assert p_res.status_code == 200
        assert p_res.json()["revision"] == rev

        # Failed atomic batch (one valid + one invalid evidence_id) leaves revision untouched (zero partial commit!)
        bad_batch = client.post(
            f"/api/v1/assessment/{sid}/evidence-confirm",
            headers=hdr,
            json={
                "items": [
                    {"evidence_id": "E_201", "presence_status": "PRESENT"},
                    {"evidence_id": "E_NONEXISTENT_999", "presence_status": "PRESENT"},
                ],
                "expected_revision": rev,
            },
        )
        assert bad_batch.status_code == 422
        st_after = client.get(f"/api/v1/assessment/{sid}/state", headers=hdr).json()
        assert st_after["revision"] == rev
        assert st_after["observed_evidence_count"] == s["mapped_initial_evidence"].__len__()

    # Safety fail-closed
    broken = SafetyScreener(initialized=False)
    svc = AssessmentService(cfg, safety_screener=broken)
    with pytest.raises(Exception):
        svc.start_assessment_nl(30, "M", "mild cough")


def test_checksum_tamper_and_offline_isolation(tmp_path: Path) -> None:
    import shutil
    copy_idx = tmp_path / "tamper_ner"
    shutil.copytree(ROOT / "artifacts" / "nlp_v4_0_c" / "selected_models" / "ner_medical", copy_idx)
    mp = copy_idx / "model_manifest.json"
    m = json.loads(mp.read_text(encoding="utf-8"))
    m["model_checksum"] = "f" * 64
    mp.write_text(json.dumps(m), encoding="utf-8")
    with pytest.raises(NLPModelRegistryError, match="checksum mismatch"):
        verify_nlp_model_artifact(copy_idx)

    # Socket offline guard during full pipeline analysis
    orig_conn = socket.socket.connect
    outbound = []

    def _guard(self, addr):
        host = str(addr[0]) if isinstance(addr, tuple) and addr else str(addr)
        if host not in ("127.0.0.1", "::1", "localhost"):
            outbound.append(addr)
            raise RuntimeError(f"BLOCKED:{addr}")
        return orig_conn(self, addr)

    socket.socket.connect = _guard
    try:
        pipe = HybridMedicalNLPPipeline(license_profile="unrestricted", worker_client=None)
        res = pipe.analyze("Crushing chest pain radiating to left arm and shortness of breath")
        assert len(outbound) == 0
        assert res["safety_screen"]["escalation_required"] is True
    finally:
        socket.socket.connect = orig_conn
