"""Backend-side Lifecycle & Loopback Client for SympAkin Voice Worker (.venv -> .venv_voice)."""
from __future__ import annotations

import json
import os
import secrets
import subprocess
import tempfile
import threading
import time
from pathlib import Path
from typing import Any

import httpx

from voice.configs.settings import VoiceSettings, load_voice_settings


class VoiceWorkerUnavailableError(RuntimeError):
    """Raised when the local voice worker is missing, unresponsive, or failed startup."""


class VoiceWorkerClient:
    """Thread-safe loopback client managing single-instance lifecycle & crash recovery for VoiceWorker."""

    def __init__(
        self,
        settings: VoiceSettings | None = None,
        base_url: str | None = None,
        token: str | None = None,
        auto_spawn: bool = False,
        timeout_s: float = 45.0,
        device: str | None = None,
    ) -> None:
        self.settings = settings or load_voice_settings()
        self.base_url = base_url
        self.token = token or secrets.token_urlsafe(24)
        self.timeout_s = timeout_s
        self._device = device
        self._proc: subprocess.Popen[bytes] | None = None
        self._ready_file: Path | None = None
        self._client: httpx.Client | None = None
        self._lock = threading.RLock()
        self.restart_count = 0
        self._restart_timestamps: list[float] = []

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

    def start_worker(self, startup_timeout_s: float = 180.0) -> dict[str, Any]:
        with self._lock:
            if self._proc is not None and self._proc.poll() is None and self._client is not None:
                return self.health()

            if not self.settings.worker_python.is_file():
                raise VoiceWorkerUnavailableError(f"Voice worker python missing: {self.settings.worker_python}")

            fd, rf_str = tempfile.mkstemp(prefix="sympakin_voice_worker_", suffix=".json")
            os.close(fd)
            Path(rf_str).unlink(missing_ok=True)
            self._ready_file = Path(rf_str)

            env = os.environ.copy()
            env["SYMPAKIN_VOICE_WORKER_TOKEN"] = self.token
            env["HF_HUB_OFFLINE"] = "1"
            env["TRANSFORMERS_OFFLINE"] = "1"
            cmd = [
                str(self.settings.worker_python),
                str(self.settings.worker_script),
                "--port",
                "0",
                "--ready-file",
                str(self._ready_file),
            ]
            if self._device:
                cmd.extend(["--device", self._device])

            self._proc = subprocess.Popen(
                cmd,
                cwd=str(Path(os.environ.get("SYMPAKIN_ROOT", Path(__file__).resolve().parents[2])).resolve()),
                env=env,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            deadline = time.monotonic() + startup_timeout_s
            while time.monotonic() < deadline:
                if self._proc.poll() is not None:
                    raise VoiceWorkerUnavailableError(f"Voice worker exited prematurely with code {self._proc.returncode}")
                if self._ready_file.exists():
                    info = json.loads(self._ready_file.read_text(encoding="utf-8"))
                    self.base_url = f"http://127.0.0.1:{info['port']}"
                    self._init_http_client()
                    return info["health"]
                time.sleep(0.15)
            self._terminate_proc_tree()
            raise VoiceWorkerUnavailableError("Voice worker startup timed out.")

    def ensure_running(self) -> None:
        """Recover transparently if a spawned worker process crashed cleanly, with bounded restart cooldown."""
        with self._lock:
            if self.base_url and self._proc is None:
                return
            if self._proc is not None and self._proc.poll() is not None:
                now = time.monotonic()
                self._restart_timestamps = [t for t in self._restart_timestamps if now - t < 120.0]
                if len(self._restart_timestamps) >= 3:
                    raise VoiceWorkerUnavailableError("Voice worker restart rate limit exceeded (3 restarts in 120s); typed fallback active.")
                self._restart_timestamps.append(now)
                self.restart_count += 1
                self.start_worker()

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
        finally:
            self._proc = None

    def health(self) -> dict[str, Any]:
        if self._client is None:
            raise VoiceWorkerUnavailableError("Voice worker not started.")
        try:
            r = self._client.get("/health", timeout=5.0)
            r.raise_for_status()
            data = r.json()
            data["restart_count"] = self.restart_count
            return data
        except Exception as exc:
            raise VoiceWorkerUnavailableError(f"Voice health check failed: {type(exc).__name__}") from exc

    def capabilities(self) -> dict[str, Any]:
        if self._client is None:
            raise VoiceWorkerUnavailableError("Voice worker not started.")
        try:
            r = self._client.get("/capabilities", timeout=5.0)
            r.raise_for_status()
            return r.json()
        except Exception as exc:
            raise VoiceWorkerUnavailableError(f"Voice capabilities failed: {type(exc).__name__}") from exc

    def transcribe(
        self,
        audio_base64: str,
        content_type: str = "audio/wav",
        language: str = "en",
        use_medical_prompt: bool = True,
        allow_experimental: bool = False,
        request_id: str | None = None,
    ) -> dict[str, Any]:
        self.ensure_running()
        if self._client is None:
            raise VoiceWorkerUnavailableError("Voice worker not available.")
        try:
            r = self._client.post(
                "/transcribe",
                json={
                    "audio_base64": audio_base64,
                    "content_type": content_type,
                    "language": language,
                    "use_medical_prompt": use_medical_prompt,
                    "allow_experimental": allow_experimental,
                    "request_id": request_id,
                },
                timeout=self.settings.asr_timeout_seconds,
            )
            return self._unwrap_response(r)
        except httpx.TimeoutException as exc:
            self.cancel(request_id)
            raise VoiceWorkerUnavailableError(f"ASR request timed out: {type(exc).__name__}") from exc
        except httpx.ConnectError as exc:
            raise VoiceWorkerUnavailableError(f"ASR request failed: {type(exc).__name__}") from exc

    def synthesize(
        self,
        text: str,
        engine: str | None = None,
        voice_id: str | None = None,
        speed: float = 1.0,
        request_id: str | None = None,
    ) -> dict[str, Any]:
        self.ensure_running()
        if self._client is None:
            raise VoiceWorkerUnavailableError("Voice worker not available.")
        try:
            r = self._client.post(
                "/synthesize",
                json={
                    "text": text,
                    "engine": engine,
                    "voice_id": voice_id or self.settings.default_tts_voice,
                    "speed": speed,
                    "request_id": request_id,
                },
                timeout=self.settings.tts_timeout_seconds,
            )
            return self._unwrap_response(r)
        except httpx.TimeoutException as exc:
            self.cancel(request_id)
            raise VoiceWorkerUnavailableError(f"TTS request timed out: {type(exc).__name__}") from exc
        except httpx.ConnectError as exc:
            raise VoiceWorkerUnavailableError(f"TTS request failed: {type(exc).__name__}") from exc

    def cancel(self, request_id: str | None = None) -> dict[str, Any]:
        if self._client is None:
            return {"cancelled_count": 0, "request_id": request_id}
        try:
            r = self._client.post("/cancel", json={"request_id": request_id}, timeout=3.0)
            r.raise_for_status()
            return r.json()
        except Exception:
            return {"cancelled_count": 0, "request_id": request_id}

    @staticmethod
    def _unwrap_response(r: httpx.Response) -> dict[str, Any]:
        if r.status_code == 200:
            return r.json()
        try:
            body = r.json()
        except Exception:
            body = {"error_code": f"HTTP_{r.status_code}", "message": r.text[:200]}
        err = VoiceWorkerUnavailableError(body.get("message") or body.get("error_code") or "Voice worker error")
        err.http_status = r.status_code  # type: ignore[attr-defined]
        err.error_code = body.get("error_code", "VOICE_ERROR")  # type: ignore[attr-defined]
        raise err

    def shutdown(self) -> None:
        with self._lock:
            if self._client is not None:
                try:
                    self._client.post("/shutdown", json={}, timeout=2.0)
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
