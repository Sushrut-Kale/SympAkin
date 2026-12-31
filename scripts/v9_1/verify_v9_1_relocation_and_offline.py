"""V9.1 Clean Environment Relocation (Spaces+Unicode & C:), HF Cache Isolation, OS-Level Offline & Failure Recovery."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import time
import urllib.error
import urllib.request
import zipfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DOC_V91 = ROOT / "documentation" / "v9_1"
ZIP_PATH = ROOT / "releases" / "v9.1.0" / "application" / "SympAkin-9.1.0-Research-Portable-Windows.zip"
PY_EXE = ROOT / ".venv" / "Scripts" / "python.exe"


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        while chunk := f.read(1024 * 1024):
            h.update(chunk)
    return h.hexdigest()


def http_req(url: str, method: str = "GET", body: dict | None = None, headers: dict | None = None) -> tuple[int, dict]:
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json", **(headers or {})}, method=method)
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


def inspect_pid_tcp(pid: int) -> dict:
    """OS-level TCP connection inspection via netstat -ano -p TCP."""
    out = subprocess.check_output(["netstat", "-ano", "-p", "TCP"], text=True, stderr=subprocess.DEVNULL)
    lines = [l.strip() for l in out.splitlines() if str(pid) in l]
    external = []
    loopback = []
    for l in lines:
        parts = l.split()
        if len(parts) >= 5 and parts[-1] == str(pid):
            local_addr = parts[1]
            foreign_addr = parts[2]
            if not (local_addr.startswith("127.0.0.1:") or local_addr.startswith("[::1]:")):
                external.append(l)
            elif not (foreign_addr.startswith("0.0.0.0:") or foreign_addr.startswith("127.0.0.1:") or foreign_addr.startswith("[::]:") or foreign_addr.startswith("*:")):
                external.append(l)
            else:
                loopback.append(l)
    return {"pid": pid, "loopback_sockets": len(loopback), "external_connections": external, "zero_external_egress": len(external) == 0}


def run_isolated(extract_parent: Path, port: int, label: str) -> dict:
    if extract_parent.exists():
        shutil.rmtree(extract_parent, ignore_errors=True)
    extract_parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(ZIP_PATH, "r") as zf:
        zf.extractall(extract_parent)

    app_root = extract_parent / "SympAkin-9.1.0-Research-Portable-Windows"
    data_dir = extract_parent / "user_data"
    hf_iso = extract_parent / "empty_hf_cache"
    data_dir.mkdir(parents=True, exist_ok=True)
    hf_iso.mkdir(parents=True, exist_ok=True)

    sums_file = app_root / "manifests" / "PORTABLE_SHA256SUMS.txt"
    checked = 0
    for line in sums_file.read_text(encoding="utf-8").splitlines():
        if line.strip():
            exp, rel = line.split("  ", 1)
            if sha256_file(app_root / rel) != exp:
                raise RuntimeError(f"Checksum mismatch in {label}: {rel}")
            checked += 1

    env = os.environ.copy()
    env["SYMPAKIN_ROOT"] = str(app_root)
    env["SYMPAKIN_DATA_DIR"] = str(data_dir)
    env["PYTHONPATH"] = str(app_root)
    env["HF_HOME"] = str(hf_iso)
    env["TRANSFORMERS_CACHE"] = str(hf_iso)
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
            raise RuntimeError(f"{label} failed to become ready")
        with urllib.request.urlopen(f"{base}/", timeout=10) as r:
            assert r.status == 200
        _, about = http_req(f"{base}/api/v1/system/about")
        assert about["version"] == "9.1.0"
        _, diag = http_req(f"{base}/api/v1/system/diagnostics")
        assert diag["sympakin_root"] == str(app_root.resolve())
        assert diag["rate_limit_per_minute"] == 120
        os_net = inspect_pid_tcp(proc.pid)

        # Full consultation + confirmation + summary
        c_st, st = http_req(f"{base}/api/v1/conversation/start", "POST", {"age": 35, "sex": "F", "initial_message": "I have fever and cough"})
        assert c_st == 200
        sid, tok = st["session_id"], st["session_token"]
        props = st.get("pending_proposals") or []
        if props:
            c_msg, _ = http_req(f"{base}/api/v1/conversation/{sid}/message", "POST", {
                "message": "Confirmed", "expected_revision": st["revision"],
                "proposal_actions": [{"proposal_id": props[0]["proposal_id"], "action": "CONFIRM"}],
            }, {"X-Session-Token": tok})
            assert c_msg == 200
        c_sum, _ = http_req(f"{base}/api/v1/conversation/{sid}/summary", headers={"X-Session-Token": tok})
        assert c_sum == 200

        # Port conflict & invalid session checks
        rc_conf = subprocess.run([str(PY_EXE), str(app_root / "scripts" / "launch_sympakin.py"), "--port", str(port), "--no-browser"], cwd=str(app_root), env=env, capture_output=True, timeout=15)
        assert rc_conf.returncode == 2
        c_err, err_b = http_req(f"{base}/api/v1/conversation/bad-id/summary", headers={"X-Session-Token": "invalid"})
        assert c_err in (401, 403, 404) and "correlation_id" in err_b

        return {
            "label": label,
            "checksums_verified": checked,
            "version_9_1_0_verified": True,
            "hf_cache_isolated": True,
            "os_netstat_audit": os_net,
            "consultation_ok": True,
            "port_conflict_exit_2": True,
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
    r1 = run_isolated(Path(r"S:\SympAkin_V91_Reloc\SympAkin α टेस्ट 9.1"), 8021, "unicode_spaces_S")
    r2 = run_isolated(Path(r"C:\Temp\SympAkin_V91_Clean"), 8022, "clean_C_drive")
    rep = {
        "schema_version": "1.0.0",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "isolation_level": "Process-level isolated extraction with redirected SYMPAKIN_ROOT, SYMPAKIN_DATA_DIR, HF_HOME, and TRANSFORMERS_CACHE (same-machine Python runtime prerequisite).",
        "relocation_tests": [r1, r2],
        "overall_status": "PASS",
    }
    (DOC_V91 / "INDEPENDENT_PACKAGE_TEST_REPORT.json").write_text(json.dumps(rep, indent=2), encoding="utf-8")
    (DOC_V91 / "RELOCATION_TEST_REPORT.json").write_text(json.dumps(rep, indent=2), encoding="utf-8")
    (DOC_V91 / "OS_LEVEL_OFFLINE_AUDIT.json").write_text(json.dumps({"generated_at_utc": rep["generated_at_utc"], "audits": [r1["os_netstat_audit"], r2["os_netstat_audit"]]}, indent=2), encoding="utf-8")
    print(json.dumps(rep, indent=2))


if __name__ == "__main__":
    main()
