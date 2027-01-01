"""V9.0 portability, production serving, hardware profile, and privacy-safe diagnostics tests."""

from __future__ import annotations

import os
from pathlib import Path

from fastapi.testclient import TestClient

from backend.app.config.paths import get_runtime_data_dir, get_sympakin_root
from backend.app.config.settings import load_settings
from backend.app.main import create_app


def test_v9_0_portable_path_resolution_unicode_and_spaces(tmp_path, monkeypatch):
    reloc = tmp_path / "SympAkin α टेस्ट Release"
    reloc.mkdir(parents=True, exist_ok=True)
    data_d = tmp_path / "User Data α"
    monkeypatch.setenv("SYMPAKIN_ROOT", str(reloc))
    monkeypatch.setenv("SYMPAKIN_DATA_DIR", str(data_d))
    assert get_sympakin_root() == reloc.resolve()
    assert get_runtime_data_dir() == data_d.resolve()
    assert data_d.is_dir()


def test_v9_0_default_rate_limit_120_preserved(monkeypatch):
    monkeypatch.delenv("SYMPAKIN_RATE_LIMIT_PER_MIN", raising=False)
    s = load_settings()
    assert s.rate_limit_per_minute == 120


def test_v9_0_system_endpoints_and_privacy_safe_diagnostics(tmp_path, monkeypatch):
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True, exist_ok=True)
    (dist / "index.html").write_text("<html><body>SympAkin V9.0</body></html>", encoding="utf-8")
    (dist / "assets" / "app.js").write_text("console.log('ok');", encoding="utf-8")
    monkeypatch.setenv("SYMPAKIN_FRONTEND_DIST", str(dist))

    with TestClient(create_app()) as client:
        r_root = client.get("/")
        assert r_root.status_code == 200
        assert "SympAkin V9.0" in r_root.text

        r_api_404 = client.get("/api/v1/does_not_exist")
        assert r_api_404.status_code == 404

        r_hw = client.get("/api/v1/system/hardware-profile")
        assert r_hw.status_code == 200
        hw = r_hw.json()
        assert hw["offline_only"] is True
        assert hw["recommended_profile"] in hw["available_profiles"]

        r_about = client.get("/api/v1/system/about")
        assert r_about.status_code == 200
        ab = r_about.json()
        from backend.app import RELEASE_ID, VERSION
        assert ab["release_id"] == RELEASE_ID
        assert ab["version"] == VERSION
        assert ab["external_ai_apis"] is False

        r_diag = client.get("/api/v1/system/diagnostics")
        assert r_diag.status_code == 200
        dg = r_diag.json()
        assert dg["privacy_guarantee"] == "NO_PATIENT_TEXT_NO_TRANSCRIPTS_NO_TOKENS_NO_PII"
        raw_text = r_diag.text.lower()
        assert "x-admin-key" not in raw_text
        assert "session_token" not in raw_text
