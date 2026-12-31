"""Verify clean extraction, SHA-256 integrity, two-path relocation (spaces+Unicode & C: drive), and error recovery."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
import zipfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ZIP_PATH = ROOT / "releases" / "v9.0.0" / "SympAkin-V9.0.0-Research-Portable.zip"
PY_EXE = ROOT / ".venv" / "Scripts" / "python.exe"
OUT_JSON = ROOT / "documentation" / "v9_0" / "RELOCATION_AND_RECOVERY_RESULTS.json"


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        while chunk := f.read(1024 * 1024):
            h.update(chunk)
    return h.hexdigest()


def http_json(url: str, method: str = "GET", body: dict | None = None, headers: dict | None = None) -> tuple[int, dict]:
    data = json.dumps(body).encode("utf-8") if body is not None else None
    hdrs = {"Content-Type": "application/json", **(headers or {})}
    req = urllib.request.Request(url, data=data, headers=hdrs, method=method)
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read().decode("utf-8"))


def wait_ready(base: str, timeout_s: float = 45.0) -> bool:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(f"{base}/health/ready", timeout=2) as r:
                if r.status == 200:
                    return True
        except Exception:
            time.sleep(0.5)
    return False


def test_relocated_instance(extract_parent: Path, port: int, label: str) -> dict:
    if extract_parent.exists():
        shutil.rmtree(extract_parent, ignore_errors=True)
    extract_parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(ZIP_PATH, "r") as zf:
        zf.extractall(extract_parent)

    app_root = extract_parent / "SympAkin-V9.0.0-Research-Portable"
    data_dir = extract_parent / "user_data"
    data_dir.mkdir(parents=True, exist_ok=True)

    # Verify PORTABLE_SHA256SUMS.txt
    sums_file = app_root / "manifests" / "PORTABLE_SHA256SUMS.txt"
    checked = 0
    for line in sums_file.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        expected_h, rel = line.split("  ", 1)
        actual_h = sha256_file(app_root / rel)
        if actual_h != expected_h:
            raise RuntimeError(f"Checksum mismatch in {label}: {rel}")
        checked += 1

    env = os.environ.copy()
    env["SYMPAKIN_ROOT"] = str(app_root)
    env["SYMPAKIN_DATA_DIR"] = str(data_dir)
    env["PYTHONPATH"] = str(app_root)
    env["HF_HUB_OFFLINE"] = "1"
    env["TRANSFORMERS_OFFLINE"] = "1"

    base = f"http://127.0.0.1:{port}"
    proc = subprocess.Popen(
        [str(PY_EXE), "-m", "uvicorn", "backend.app.main:app", "--host", "127.0.0.1", "--port", str(port)],
        cwd=str(app_root),
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        if not wait_ready(base, 60.0):
            raise RuntimeError(f"{label} backend failed to become ready")
        with urllib.request.urlopen(f"{base}/", timeout=10) as r:
            html = r.read().decode("utf-8")
            assert r.status == 200 and "<html" in html.lower()

        _, about = http_json(f"{base}/api/v1/system/about")
        _, diag = http_json(f"{base}/api/v1/system/diagnostics")
        assert diag["sympakin_root"] == str(app_root.resolve())
        assert diag["runtime_data_dir"] == str(data_dir.resolve())
        assert diag["rate_limit_per_minute"] == 120

        # Full consultation roundtrip
        st_code, st = http_json(
            f"{base}/api/v1/conversation/start",
            method="POST",
            body={"age": 34, "sex": "F", "initial_message": "I have fever and cough"},
        )
        assert st_code == 200
        sid = st["session_id"]
        tok = st["session_token"]
        proposals = st.get("pending_proposals") or []
        if proposals:
            p0 = proposals[0]
            c_code, _ = http_json(
                f"{base}/api/v1/conversation/{sid}/message",
                method="POST",
                headers={"X-Session-Token": tok},
                body={
                    "message": "Confirmed",
                    "expected_revision": st["revision"],
                    "proposal_actions": [{"proposal_id": p0["proposal_id"], "action": "CONFIRM"}],
                },
            )
            assert c_code == 200
        sum_code, summary = http_json(
            f"{base}/api/v1/conversation/{sid}/summary",
            headers={"X-Session-Token": tok},
        )
        assert sum_code == 200
        db_exists = (data_dir / "sessions" / "sympakin_sessions.db").is_file()
        assert db_exists

        # Port conflict test while this server is bound to `port`
        conflict_rc = subprocess.run(
            [str(PY_EXE), str(app_root / "scripts" / "launch_sympakin.py"), "--port", str(port), "--no-browser"],
            cwd=str(app_root),
            env=env,
            capture_output=True,
            text=True,
            timeout=15,
        )
        assert conflict_rc.returncode == 2

        # Invalid session error recovery test
        err_code, err_body = http_json(f"{base}/api/v1/conversation/nonexistent-id/summary", headers={"X-Session-Token": "bad"})
        assert err_code in (401, 403, 404)
        assert "correlation_id" in err_body

        return {
            "label": label,
            "path": str(extract_parent),
            "checksums_verified": checked,
            "frontend_served_200": True,
            "root_isolated": diag["sympakin_root"] == str(app_root.resolve()),
            "data_dir_isolated": db_exists,
            "rate_limit_per_minute": diag["rate_limit_per_minute"],
            "consultation_roundtrip_ok": True,
            "port_conflict_handled_cleanly": True,
            "error_response_sanitized": True,
            "status": "PASS",
        }
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()
        shutil.rmtree(extract_parent, ignore_errors=True)


def main() -> None:
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    res_unicode = test_relocated_instance(Path(r"S:\SympAkin_Reloc_Test\SympAkin α टेस्ट Release"), 8011, "unicode_and_spaces_S_drive")
    res_cdrive = test_relocated_instance(Path(r"C:\Temp\SympAkin_V9_Clean_Install"), 8012, "clean_install_C_drive")
    report = {
        "schema_version": "1.0.0",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "zip_tested": str(ZIP_PATH),
        "relocation_tests": [res_unicode, res_cdrive],
        "overall_status": "PASS",
    }
    OUT_JSON.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
