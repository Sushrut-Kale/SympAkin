"""One-click relocatable launcher & supervisor for SympAkin Research Runtime."""

from __future__ import annotations

import argparse
import json
import os
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
import webbrowser
from pathlib import Path


def port_in_use(host: str, port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.5)
        return s.connect_ex((host, port)) == 0


def find_free_port(host: str, start: int = 8000, limit: int = 20) -> int:
    for p in range(start, start + limit):
        if not port_in_use(host, p):
            return p
    raise RuntimeError(f"No free loopback port found in {start}..{start + limit - 1}")


def stop_owned_backend(proc: subprocess.Popen) -> None:
    """Stop this launcher's backend and any local workers it started."""
    if proc.poll() is not None:
        return
    import psutil

    try:
        parent = psutil.Process(proc.pid)
        processes = [parent, *parent.children(recursive=True)]
    except psutil.NoSuchProcess:
        return
    for process in reversed(processes):
        try:
            process.terminate()
        except psutil.NoSuchProcess:
            pass
    _, alive = psutil.wait_procs(processes, timeout=5)
    for process in alive:
        try:
            process.kill()
        except psutil.NoSuchProcess:
            pass
    proc.wait(timeout=10)


def wait_for_health(url: str, timeout_s: float = 45.0, process: subprocess.Popen | None = None) -> bool:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        if process is not None and process.poll() is not None:
            return False
        try:
            with urllib.request.urlopen(url, timeout=2.0) as resp:
                if resp.status == 200 and json.load(resp).get("status") == "ready":
                    return True
        except Exception:
            time.sleep(0.5)
    return False


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="backslashreplace")
    ap = argparse.ArgumentParser(description="Launch SympAkin Offline Research Runtime")
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--no-browser", action="store_true")
    ap.add_argument("--auto-port", action="store_true")
    args = ap.parse_args()

    root = Path(os.environ.get("SYMPAKIN_ROOT", Path(__file__).resolve().parents[1])).resolve()
    os.environ["SYMPAKIN_ROOT"] = str(root)
    os.environ.setdefault("HF_HUB_OFFLINE", "1")
    os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
    if not os.environ.get("SYMPAKIN_DATA_DIR"):
        local_app = os.environ.get("LOCALAPPDATA")
        data_dir = (Path(local_app) / "SympAkin") if local_app else (root / "runtime_data")
        data_dir.mkdir(parents=True, exist_ok=True)
        os.environ["SYMPAKIN_DATA_DIR"] = str(data_dir)

    host = "127.0.0.1"
    port = args.port
    if port_in_use(host, port):
        if args.auto_port:
            port = find_free_port(host, port + 1)
            print(f"[SympAkin] Port {args.port} busy; using free loopback port {port}.")
        else:
            print(f"[SympAkin] ERROR: Loopback port {host}:{port} is already in use. Close the existing process or pass --auto-port.")
            return 2

    py_exe = root / ".venv" / "Scripts" / "python.exe"
    if not py_exe.is_file():
        py_exe = Path(sys.executable)

    voice_py = root / ".venv_voice" / "Scripts" / "python.exe"
    if voice_py.is_file():
        os.environ.setdefault("SYMPAKIN_VOICE_PYTHON", str(voice_py))
        os.environ.setdefault("SYMPAKIN_VOICE_AUTO_SPAWN", "1")

    cmd = [
        str(py_exe),
        "-m",
        "uvicorn",
        "backend.app.main:app",
        "--no-access-log",
        "--host",
        host,
        "--port",
        str(port),
    ]
    print(f"[SympAkin] Starting offline server at http://{host}:{port}/ (root={root})")
    proc = subprocess.Popen(cmd, cwd=str(root), env=os.environ.copy())
    try:
        # A research speech worker has its own 180-second cold start allowance.
        worker_enabled = any(os.environ.get(key) == "1" for key in
                             ("SYMPAKIN_VOICE_AUTO_SPAWN", "SYMPAKIN_NLP_AUTO_SPAWN"))
        if wait_for_health(f"http://{host}:{port}/health/ready", timeout_s=300.0 if worker_enabled else 60.0, process=proc):
            print(f"[SympAkin] Ready at http://{host}:{port}/")
            if not args.no_browser:
                webbrowser.open(f"http://{host}:{port}/")
        else:
            print("[SympAkin] Startup failed. Check Python dependencies, model files and the session data directory.")
            stop_owned_backend(proc)
            return proc.returncode or 1
        return proc.wait()
    except KeyboardInterrupt:
        print("\n[SympAkin] Shutting down...")
        stop_owned_backend(proc)
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
