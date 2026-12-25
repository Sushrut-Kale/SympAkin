"""Client & Lifecycle Manager for Persistent Loopback NLP Worker (Used cleanly from .venv)."""
from __future__ import annotations

import os
import secrets
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from typing import Any

import httpx
import numpy as np

ROOT = Path("S:/SympAkin")
DEFAULT_WORKER_PYTHON = ROOT / ".venv_nlp" / "Scripts" / "python.exe"
WORKER_SCRIPT = ROOT / "nlp" / "worker" / "nlp_worker_server.py"


class WorkerUnavailableError(RuntimeError):
    """Raised when local transformer worker is unreachable, timed out, or failed health."""


class LocalNLPWorkerClient:
    """Thread-safe persistent HTTP keepalive client (+ optional managed subprocess worker)."""

    def __init__(
        self,
        base_url: str | None = None,
        token: str | None = None,
        license_profile: str = "research_only",
        timeout_s: float = 5.0,
        auto_spawn: bool = False,
        device: str | None = None,
    ) -> None:
        self.license_profile = license_profile
        self.timeout_s = timeout_s
        self.token = token or secrets.token_urlsafe(24)
        self.base_url = base_url
        self._proc: subprocess.Popen[bytes] | None = None
        self._lock = threading.RLock()
        self._client: httpx.Client | None = None
        self._ready_file: Path | None = None
        self._device = device
        self._restarts = 0
        if auto_spawn and self.base_url is None:
            self.start_worker()
        elif self.base_url is not None:
            self._init_http_client()

    def _init_http_client(self) -> None:
        if self._client is not None:
            self._client.close()
        self._client = httpx.Client(
            base_url=self.base_url,
            timeout=self.timeout_s,
            headers={"X-Worker-Token": self.token},
        )

    def start_worker(self, startup_timeout_s: float = 240.0) -> dict[str, Any]:
        with self._lock:
            if not DEFAULT_WORKER_PYTHON.is_file():
                raise WorkerUnavailableError(f"Worker python missing: {DEFAULT_WORKER_PYTHON}")
            fd, rf_str = tempfile.mkstemp(prefix="sympakin_worker_", suffix=".json")
            os.close(fd)
            Path(rf_str).unlink(missing_ok=True)
            self._ready_file = Path(rf_str)

            env = os.environ.copy()
            env["SYMPAKIN_WORKER_TOKEN"] = self.token
            env["HF_HUB_OFFLINE"] = "1"
            env["TRANSFORMERS_OFFLINE"] = "1"
            env["USE_HUB_KERNELS"] = "NO"
            cmd = [
                str(DEFAULT_WORKER_PYTHON),
                str(WORKER_SCRIPT),
                "--port",
                "0",
                "--license-profile",
                self.license_profile,
                "--ready-file",
                str(self._ready_file),
            ]
            if self._device:
                cmd.extend(["--device", self._device])

            self._proc = subprocess.Popen(
                cmd,
                cwd=str(ROOT),
                env=env,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            deadline = time.monotonic() + startup_timeout_s
            while time.monotonic() < deadline:
                if self._proc.poll() is not None:
                    raise WorkerUnavailableError(f"NLP worker exited prematurely with code {self._proc.returncode}")
                if self._ready_file.exists():
                    import json
                    info = json.loads(self._ready_file.read_text(encoding="utf-8"))
                    self.base_url = f"http://127.0.0.1:{info['port']}"
                    self._init_http_client()
                    return info["health"]
                time.sleep(0.15)
            if self._proc is not None and self._proc.poll() is None:
                self._terminate_proc_tree()
            raise WorkerUnavailableError("NLP worker startup timed out.")

    def _terminate_proc_tree(self) -> None:
        if self._proc is None:
            return
        try:
            import psutil
            parent = psutil.Process(self._proc.pid)
            children = parent.children(recursive=True)
            for ch in children:
                try:
                    ch.terminate()
                except Exception:
                    pass
            try:
                parent.terminate()
            except Exception:
                pass
            _, alive = psutil.wait_procs(children + [parent], timeout=3.0)
            for p in alive:
                try:
                    p.kill()
                except Exception:
                    pass
        except Exception:
            try:
                self._proc.terminate()
            except Exception:
                pass

    def health(self) -> dict[str, Any]:
        if self._client is None:
            raise WorkerUnavailableError("Worker client not initialized.")
        try:
            r = self._client.get("/health")
            r.raise_for_status()
            return r.json()
        except Exception as exc:
            raise WorkerUnavailableError(f"Health check failed: {type(exc).__name__}") from exc

    def _post(self, path: str, payload: dict[str, Any]) -> dict[str, Any]:
        if self._client is None:
            raise WorkerUnavailableError("Worker client not configured.")
        try:
            r = self._client.post(path, json=payload)
            if r.status_code == 403:
                raise PermissionError(r.json().get("message", "License profile forbidden"))
            r.raise_for_status()
            return r.json()
        except PermissionError:
            raise
        except Exception as exc:
            raise WorkerUnavailableError(f"Worker request failed ({path}): {type(exc).__name__}") from exc

    def extract_ner(self, text: str) -> list[dict[str, Any]]:
        return self._post("/infer/ner", {"text": text}).get("entities", [])

    def encode_texts(self, texts: list[str]) -> np.ndarray:
        res = self._post("/infer/encode", {"texts": texts})
        return np.asarray(res["embeddings"], dtype=np.float32)

    def classify_assertions(self, items: list[dict[str, Any]]) -> list[dict[str, Any]]:
        return self._post("/infer/assertion", {"items": items}).get("assertions", [])

    def classify_answer(self, doctor_question: str, patient_response: str) -> dict[str, Any]:
        return self._post("/infer/answer", {"doctor_question": doctor_question, "patient_response": patient_response})

    def shutdown(self) -> None:
        with self._lock:
            if self._client is not None:
                try:
                    self._client.post("/shutdown", json={})
                except Exception:
                    pass
                self._client.close()
                self._client = None
            if self._proc is not None:
                try:
                    self._proc.wait(timeout=3.0)
                except subprocess.TimeoutExpired:
                    self._terminate_proc_tree()
                self._proc = None
            if self._ready_file is not None:
                self._ready_file.unlink(missing_ok=True)
                self._ready_file = None
