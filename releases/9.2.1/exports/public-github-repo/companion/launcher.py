"""Local Companion first-run diagnostics, pack detector, and loopback engine launcher."""

from __future__ import annotations

import argparse
import json
import os
import platform
import shutil
import socket
import subprocess
import sys
import time
import urllib.request
import webbrowser
from pathlib import Path
from typing import Any

from backend.app.system.capabilities import (
    OperatingMode,
    build_capability_registry,
    detect_hardware_summary,
)
from companion.model_packs import build_default_model_pack_registry


def inspect_environment(root: Path) -> dict[str, Any]:
    hw = detect_hardware_summary(root)
    data_dir = Path(os.environ.get("SYMPAKIN_DATA_DIR") or (Path(os.environ.get("LOCALAPPDATA", str(root))) / "SympAkin"))
    writable_ok = False
    try:
        data_dir.mkdir(parents=True, exist_ok=True)
        probe = data_dir / ".write_probe"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink(missing_ok=True)
        writable_ok = True
    except OSError:
        pass

    missing_deps: list[str] = []
    for mod in ("fastapi", "uvicorn", "pydantic", "numpy", "yaml", "psutil"):
        try:
            __import__(mod)
        except Exception:
            missing_deps.append(mod)

    packs = []
    for p in build_default_model_pack_registry():
        install_p = (root / p["install_path"]).resolve() if p["install_path"] != "." else root
        installed = install_p.exists() and (p["pack_id"] != "sympakin-core" or (root / "frontend/dist/index.html").is_file() or (root / "frontend/src").is_dir())
        if p["pack_id"] == "sympakin-asr-en":
            installed = (install_p / "model.safetensors").is_file()
        elif p["pack_id"] == "sympakin-tts-pack":
            installed = (install_p / "kokoro" / "kokoro-v1.0.onnx").is_file()
        elif p["pack_id"] == "sympakin-research-extensions":
            installed = (root / "medical_data_repository" / "05_integrated").is_dir()
        packs.append({"pack_id": p["pack_id"], "title": p["title"], "installed": installed, "required": p["required"], "redistribution_status": p["redistribution_status"]})

    mode = OperatingMode.LOCAL_FULL if any(x["pack_id"] in ("sympakin-asr-en", "sympakin-tts-pack") and x["installed"] for x in packs) else OperatingMode.LOCAL_CORE
    caps = build_capability_registry(mode=mode, root=root, hardware=hw, offline_capable=True)
    return {
        "python_ok": sys.version_info >= (3, 11),
        "python_version": platform.python_version(),
        "missing_core_dependencies": missing_deps,
        "data_dir": str(data_dir),
        "data_dir_writable": writable_ok,
        "hardware": hw,
        "packs": packs,
        "capabilities": caps,
        "offline_ready": len(missing_deps) == 0 and writable_ok,
    }


def _port_busy(port: int, host: str = "127.0.0.1") -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.3)
        return s.connect_ex((host, port)) == 0


def _pick_port(preferred: int, auto_port: bool) -> int:
    if not _port_busy(preferred):
        return preferred
    if not auto_port:
        raise RuntimeError(f"Loopback port 127.0.0.1:{preferred} is already in use. Close the existing process or pass --auto-port.")
    for p in range(preferred + 1, preferred + 25):
        if not _port_busy(p):
            return p
    raise RuntimeError("No free loopback port available.")


def main() -> int:
    parser = argparse.ArgumentParser(description="SympAkin Local Companion CLI")
    sub = parser.add_subparsers(dest="command")
    sub.add_parser("check", help="Run first-run hardware, dependency, and model-pack diagnostics")
    start_p = sub.add_parser("start", help="Start the local loopback engine")
    start_p.add_argument("--port", type=int, default=8000)
    start_p.add_argument("--auto-port", action="store_true")
    start_p.add_argument("--no-browser", action="store_true")
    start_p.add_argument("--open-hosted", default="", help="Optional allowlisted hosted frontend URL")
    args = parser.parse_args()

    root = Path(os.environ.get("SYMPAKIN_ROOT", Path(__file__).resolve().parents[1])).resolve()
    if args.command == "check":
        print(json.dumps(inspect_environment(root), indent=2))
        return 0

    port = getattr(args, "port", 8000)
    auto_port = getattr(args, "auto_port", True)
    no_browser = getattr(args, "no_browser", False)
    open_hosted = getattr(args, "open_hosted", "")

    diag = inspect_environment(root)
    if not diag["offline_ready"]:
        print(f"[SympAkin Companion] Setup incomplete. Missing deps: {diag['missing_core_dependencies']}; writable={diag['data_dir_writable']}")
        return 1

    chosen_port = _pick_port(port, auto_port)
    if open_hosted:
        cur = os.environ.get("SYMPAKIN_ALLOWED_PAIRING_ORIGINS", "")
        if open_hosted.startswith("https://"):
            os.environ["SYMPAKIN_ALLOWED_PAIRING_ORIGINS"] = ",".join(filter(None, [cur, open_hosted.rstrip("/")]))
            os.environ["SYMPAKIN_ALLOWED_ORIGINS"] = ",".join(filter(None, [os.environ.get("SYMPAKIN_ALLOWED_ORIGINS", ""), open_hosted.rstrip("/")]))

    os.environ["SYMPAKIN_ROOT"] = str(root)
    os.environ.setdefault("HF_HUB_OFFLINE", "1")
    os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
    py_exe = root / ".venv" / "Scripts" / "python.exe"
    if not py_exe.is_file():
        py_exe = Path(sys.executable)

    print(f"[SympAkin Companion] Starting local engine strictly on http://127.0.0.1:{chosen_port}/ (offline-capable)")
    proc = subprocess.Popen(
        [str(py_exe), "-m", "uvicorn", "backend.app.main:app", "--no-access-log", "--host", "127.0.0.1", "--port", str(chosen_port)],
        cwd=str(root),
        env=os.environ.copy(),
    )
    try:
        deadline = time.monotonic() + 60
        ready = False
        while time.monotonic() < deadline:
            if proc.poll() is not None:
                break
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{chosen_port}/health/ready", timeout=1.5) as r:
                    if r.status == 200 and json.load(r).get("status") == "ready":
                        ready = True
                        break
            except Exception:
                time.sleep(0.4)
        if not ready:
            print("[SympAkin Companion] Engine failed readiness check.")
            proc.terminate()
            return 1
        print(f"[SympAkin Companion] Ready at http://127.0.0.1:{chosen_port}/")
        if not no_browser:
            webbrowser.open(open_hosted if open_hosted.startswith("https://") else f"http://127.0.0.1:{chosen_port}/")
        return proc.wait()
    except KeyboardInterrupt:
        print("\n[SympAkin Companion] Shutting down cleanly...")
        proc.terminate()
        proc.wait(timeout=10)
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
