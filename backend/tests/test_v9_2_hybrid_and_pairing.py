"""Tests for SympAkin 9.2.0 Hybrid Cloud-Edge: Cloud Lite, Capabilities, Pairing Security, and Model Packs."""

from __future__ import annotations

import hashlib
import json
import sys
import zipfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.app.system.capabilities import (
    OperatingMode,
    build_capability_registry,
    detect_hardware_summary,
    select_execution_profile,
)
from backend.cloud_lite.app import create_cloud_lite_app
from companion.model_packs import (
    ModelPackError,
    build_default_model_pack_registry,
    install_model_pack,
    remove_model_pack,
    validate_manifest,
)
from companion.pairing import PairingManager, build_companion_router


def test_cloud_lite_has_zero_heavy_imports():
    app = create_cloud_lite_app()
    client = TestClient(app)
    r = client.get("/health/ready")
    assert r.status_code == 200
    assert r.json()["mode"] == "CLOUD_LITE"
    for forbidden in ("torch", "transformers", "duckdb", "onnxruntime", "fitz", "pymupdf"):
        assert forbidden not in sys.modules, f"Heavy module leaked into Cloud Lite: {forbidden}"


def test_cloud_lite_confirmation_first_negation_correction_unknown_safety_and_501():
    client = TestClient(create_cloud_lite_app())
    assert client.get("/health/live").status_code == 200
    assert len(client.get("/api/v1/cloud/scenarios").json()["scenarios"]) >= 4

    caps = client.get("/api/v1/system/capabilities").json()
    assert caps["capability_count"] == 20
    assert caps["capabilities"]["core_reasoning"]["available"] is True
    assert caps["capabilities"]["english_asr"]["available"] is False
    assert caps["capabilities"]["hindi_asr"]["status"] == "restricted"
    assert caps["capabilities"]["marathi_asr"]["status"] == "restricted"

    # Voice & research reasoning explicitly return 501 (no fake success)
    assert client.post("/api/v1/voice/transcribe").status_code == 501
    assert client.post("/api/v1/voice/synthesize").status_code == 501
    assert client.post("/api/v1/reasoning/preview").status_code == 501

    # Contrastive negation stages 2 separate proposals; zero auto-commits
    s = client.post("/api/v1/conversation/start", json={"initial_message": "I have fever and sore throat but no cough."}).json()
    sid, tok, rev = s["session_id"], s["session_token"], s["revision"]
    assert s["confirmed_evidence_count"] == 0
    props = {p["evidence_id"]: p for p in s["pending_proposals"]}
    assert props["S_FEVER"]["proposed_assertion"] == "PRESENT"
    assert props["S_COUGH"]["proposed_assertion"] == "ABSENT"

    # Missing HMAC tag rejected
    bad = client.post(
        f"/api/v1/conversation/{sid}/message",
        headers={"X-Session-Token": tok},
        json={"proposal_actions": [{"action": "CONFIRM", "proposal_id": props["S_FEVER"]["proposal_id"]}]},
    )
    assert bad.status_code == 422

    # Valid confirm fever + reject cough
    c = client.post(
        f"/api/v1/conversation/{sid}/message",
        headers={"X-Session-Token": tok},
        json={
            "expected_revision": rev,
            "proposal_actions": [
                {"action": "CONFIRM", "proposal_id": props["S_FEVER"]["proposal_id"], "hmac_tag": props["S_FEVER"]["hmac_tag"]},
                {"action": "REJECT", "proposal_id": props["S_COUGH"]["proposal_id"], "hmac_tag": props["S_COUGH"]["hmac_tag"]},
            ],
        },
    )
    assert c.status_code == 200
    assert c.json()["confirmed_evidence_count"] == 1

    # Stale revision -> 409
    stale = client.post(
        f"/api/v1/conversation/{sid}/message",
        headers={"X-Session-Token": tok},
        json={"expected_revision": rev, "message": "headache"},
    )
    assert stale.status_code == 409

    # Unknown answer distinct from ABSENT
    cur_rev = c.json()["revision"]
    unk = client.post(
        f"/api/v1/conversation/{sid}/message",
        headers={"X-Session-Token": tok},
        json={"expected_revision": cur_rev, "question_answer": {"evidence_id": "S_SNEEZING", "value": "UNKNOWN"}},
    )
    assert unk.status_code == 200
    assert unk.json()["confirmed_evidence_count"] == 1

    # Family history & remote historical clauses ignored
    ign = client.post(
        f"/api/v1/conversation/{sid}/message",
        headers={"X-Session-Token": tok},
        json={"message": "My father has fever and I had cough last year."},
    )
    assert ign.status_code == 200
    assert len(ign.json()["pending_proposals"]) == 1  # only sore throat still pending

    # Unauthorized cross-session access blocked
    assert client.get(f"/api/v1/conversation/{sid}/state", headers={"X-Session-Token": "wrong"}).status_code == 401

    # Safety red-flag escalation
    saf = client.post(
        f"/api/v1/conversation/{sid}/message",
        headers={"X-Session-Token": tok},
        json={"message": "I have crushing chest pain and trouble breathing."},
    )
    assert saf.status_code == 200
    assert saf.json()["safety_status"]["triggered"] is True
    assert saf.json()["dialogue_state"] == "SAFETY_ALERT"

    # Delete removes session
    assert client.delete(f"/api/v1/conversation/{sid}", headers={"X-Session-Token": tok}).status_code == 200
    assert client.get(f"/api/v1/conversation/{sid}/state", headers={"X-Session-Token": tok}).status_code == 404


def test_pairing_security_origin_host_replay_version_and_revocation(monkeypatch):
    from fastapi import FastAPI

    monkeypatch.setenv("SYMPAKIN_ALLOWED_PAIRING_ORIGINS", "https://sympakin.vercel.app")
    app = FastAPI()
    pm = PairingManager(engine_version="9.2.0")
    app.include_router(build_companion_router(pm, lambda: build_capability_registry(mode=OperatingMode.LOCAL_CORE)))
    client = TestClient(app)

    # Disallowed origin rejected
    assert client.post("/api/v1/companion/pairing/start", headers={"Origin": "https://evil.example"}, json={"client_version": "9.2.0"}).status_code == 403
    # Non-loopback Host header (DNS rebinding) rejected
    assert client.get("/api/v1/companion/health", headers={"Host": "evil.example"}).status_code == 403

    # Valid pairing start
    st = client.post("/api/v1/companion/pairing/start", headers={"Origin": "https://sympakin.vercel.app"}, json={"client_version": "9.2.0"})
    assert st.status_code == 200
    cid = st.json()["challenge_id"]
    code = pm.get_pending_code_for_local_ui(cid)
    assert code is not None

    # Wrong code rejected
    assert client.post(
        "/api/v1/companion/pairing/complete",
        headers={"Origin": "https://sympakin.vercel.app"},
        json={"challenge_id": cid, "pairing_code": "WRONG123", "client_version": "9.2.0"},
    ).status_code == 403

    # Origin mismatch rejected
    assert client.post(
        "/api/v1/companion/pairing/complete",
        headers={"Origin": "http://127.0.0.1:5173"},
        json={"challenge_id": cid, "pairing_code": code, "client_version": "9.2.0"},
    ).status_code == 403

    # Version mismatch consumes challenge and returns 409
    assert client.post(
        "/api/v1/companion/pairing/complete",
        headers={"Origin": "https://sympakin.vercel.app"},
        json={"challenge_id": cid, "pairing_code": code, "client_version": "7.0.0"},
    ).status_code == 409
    # Replay of consumed challenge -> 409
    assert client.post(
        "/api/v1/companion/pairing/complete",
        headers={"Origin": "https://sympakin.vercel.app"},
        json={"challenge_id": cid, "pairing_code": code, "client_version": "9.2.0"},
    ).status_code == 409

    # Fresh valid pairing -> capabilities -> revoke
    cid2 = client.post("/api/v1/companion/pairing/start", headers={"Origin": "https://sympakin.vercel.app"}, json={"client_version": "9.2.0"}).json()["challenge_id"]
    code2 = pm.get_pending_code_for_local_ui(cid2)
    comp = client.post(
        "/api/v1/companion/pairing/complete",
        headers={"Origin": "https://sympakin.vercel.app"},
        json={"challenge_id": cid2, "pairing_code": code2, "client_version": "9.2.0"},
    )
    assert comp.status_code == 200
    tok = comp.json()["companion_token"]

    # Unauthorized cross-origin capabilities rejected
    assert client.get("/api/v1/companion/capabilities", headers={"Origin": "https://sympakin.vercel.app"}).status_code == 401
    # Authorized succeeds
    assert client.get("/api/v1/companion/capabilities", headers={"Origin": "https://sympakin.vercel.app", "X-Companion-Token": tok}).status_code == 200
    # Revoke invalidates token
    assert client.post("/api/v1/companion/disconnect", headers={"X-Companion-Token": tok}).status_code == 200
    assert client.get("/api/v1/companion/capabilities", headers={"Origin": "https://sympakin.vercel.app", "X-Companion-Token": tok}).status_code == 401


def _make_pack(tmp_path: Path, files: dict[str, bytes], *, pack_id: str = "demo-pack", compat: list[str] | None = None):
    zp = tmp_path / f"{pack_id}.zip"
    entries = []
    with zipfile.ZipFile(zp, "w") as zf:
        for name, data in files.items():
            zf.writestr(name, data)
            entries.append({"path": name, "sha256": hashlib.sha256(data).hexdigest()})
    manifest = {
        "pack_id": pack_id,
        "version": "9.2.0",
        "compatible_app_versions": compat or ["9.2"],
        "features": ["demo"],
        "download_bytes": zp.stat().st_size,
        "installed_bytes": sum(len(v) for v in files.values()),
        "sha256": hashlib.sha256(zp.read_bytes()).hexdigest(),
        "license": "MIT",
        "redistribution_status": "eligible",
        "install_path": f"packs/{pack_id}",
        "files": entries,
    }
    return zp, manifest


def test_model_pack_validation_security_and_lifecycle(tmp_path: Path):
    root = tmp_path / "install"
    zp, manifest = _make_pack(tmp_path, {"weights.json": b'{"ok":true}'})
    res = install_model_pack(zp, manifest, root, app_version="9.2.1")
    assert res["installed"] is True
    assert (root / "packs/demo-pack/weights.json").is_file()

    # Active pack cannot be removed
    with pytest.raises(ModelPackError):
        remove_model_pack("demo-pack", "packs/demo-pack", root, active_packs={"demo-pack"})
    # Inactive pack removed cleanly
    assert remove_model_pack("demo-pack", "packs/demo-pack", root)["removed"] is True

    # Bad checksum rejected
    bad_m = {**manifest, "sha256": "0" * 64}
    with pytest.raises(ModelPackError, match="SHA-256"):
        install_model_pack(zp, bad_m, root)

    # Incompatible version rejected
    with pytest.raises(ModelPackError, match="incompatible"):
        validate_manifest({**manifest, "compatible_app_versions": ["8.0"]}, app_version="9.2.1")

    # Path traversal rejected
    trav_zp = tmp_path / "trav.zip"
    with zipfile.ZipFile(trav_zp, "w") as zf:
        zf.writestr("../escape.txt", b"bad")
    trav_m = {**manifest, "sha256": hashlib.sha256(trav_zp.read_bytes()).hexdigest(), "files": []}
    with pytest.raises(ModelPackError, match="traversal"):
        install_model_pack(trav_zp, trav_m, root)

    # Executable file rejected
    exe_zp = tmp_path / "exe.zip"
    with zipfile.ZipFile(exe_zp, "w") as zf:
        zf.writestr("evil.exe", b"MZ")
    exe_m = {**manifest, "sha256": hashlib.sha256(exe_zp.read_bytes()).hexdigest(), "files": []}
    with pytest.raises(ModelPackError, match="Executable"):
        install_model_pack(exe_zp, exe_m, root)

    # Default registry covers all 6 modular packs
    assert len(build_default_model_pack_registry()) == 6
    hw = detect_hardware_summary()
    assert select_execution_profile(hw, is_cloud=False).value in {"LOCAL_CORE_LOW", "LOCAL_CPU", "LOCAL_GPU_BALANCED", "LOCAL_GPU_HIGH", "CUSTOM"}

    # V9.2.1: Symlink inside archive blocked
    sym_zp = tmp_path / "sym.zip"
    with zipfile.ZipFile(sym_zp, "w") as zf:
        zi = zipfile.ZipInfo("link.txt")
        zi.external_attr = 0o120777 << 16
        zf.writestr(zi, b"/etc/passwd")
    sym_m = {**manifest, "sha256": hashlib.sha256(sym_zp.read_bytes()).hexdigest(), "files": []}
    with pytest.raises(ModelPackError, match="Symlink"):
        install_model_pack(sym_zp, sym_m, root)

    # V9.2.1: Duplicate archive member blocked
    dup_zp = tmp_path / "dup.zip"
    with zipfile.ZipFile(dup_zp, "w") as zf:
        zf.writestr("a.txt", b"1")
        zf.writestr("a.txt", b"2")
    dup_m = {**manifest, "sha256": hashlib.sha256(dup_zp.read_bytes()).hexdigest(), "files": []}
    with pytest.raises(ModelPackError, match="Duplicate"):
        install_model_pack(dup_zp, dup_m, root)

    # V9.2.1: Archive bomb (declared vs actual size cap) blocked
    bomb_zp = tmp_path / "bomb.zip"
    with zipfile.ZipFile(bomb_zp, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("big.bin", b"0" * (2 * 1024 * 1024))
    bomb_m = {**manifest, "installed_bytes": 100, "sha256": hashlib.sha256(bomb_zp.read_bytes()).hexdigest(), "files": []}
    with pytest.raises(ModelPackError, match="size cap"):
        install_model_pack(bomb_zp, bomb_m, root)


def test_v9_2_1_cloud_lite_streamed_body_limit_and_local_cross_origin_middleware(monkeypatch):
    # Cloud Lite rejects >16 KB body even without Content-Length header
    cloud_client = TestClient(create_cloud_lite_app())
    oversized = json.dumps({"initial_message": "x" * 20000}).encode("utf-8")
    r_over = cloud_client.post("/api/v1/conversation/start", content=oversized, headers={"Content-Type": "application/json"})
    assert r_over.status_code == 413

    # Local FastAPI enforces X-Companion-Token across ALL non-exempt cross-origin /api/v1/* endpoints
    from backend.app.main import create_app
    monkeypatch.setenv("SYMPAKIN_ALLOWED_PAIRING_ORIGINS", "https://sympakin.vercel.app")
    local_app = create_app()
    with TestClient(local_app) as lc:
        # Cross-origin without pairing token -> 401
        r_unauth = lc.post("/api/v1/conversation/start", headers={"Origin": "https://sympakin.vercel.app"}, json={"initial_message": "fever"})
        assert r_unauth.status_code == 401
        # DNS rebinding Host -> 403
        r_host = lc.post("/api/v1/conversation/start", headers={"Origin": "https://sympakin.vercel.app", "Host": "evil.example"}, json={"initial_message": "fever"})
        assert r_host.status_code == 403
        # Same-origin loopback (no Origin) still works seamlessly for OFFLINE_LOCAL
        r_local = lc.post("/api/v1/conversation/start", json={"initial_message": "I have fever."})
        assert r_local.status_code == 200
        sid, tok = r_local.json()["session_id"], r_local.json()["session_token"]
        lc.delete(f"/api/v1/conversation/{sid}", headers={"X-Session-Token": tok})

