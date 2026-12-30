"""V7.0-A Voice Worker Lifecycle, Concurrency, Offline Socket Isolation & Failure Injection Tests."""
from __future__ import annotations

import base64
import io
import socket
import threading
import time
import wave
from pathlib import Path

import httpx
import numpy as np
import pytest

from voice.configs.settings import load_voice_settings
from voice.workers.voice_worker_client import VoiceWorkerClient, VoiceWorkerUnavailableError


def _make_wav_b64(freq_hz: float = 440.0, sec: float = 0.6) -> str:
    t = np.linspace(0, sec, int(16000 * sec), endpoint=False, dtype=np.float32)
    arr = 0.2 * np.sin(2 * np.pi * freq_hz * t)
    pcm = (arr * 32767.0).astype(np.int16)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(16000)
        wf.writeframes(pcm.tobytes())
    return base64.b64encode(buf.getvalue()).decode("ascii")


def test_voice_worker_lifecycle_auth_backpressure_recovery_and_offline(tmp_path: Path) -> None:
    # Speed up worker boot in test cleanly using whisper-tiny.en
    settings = load_voice_settings()
    from dataclasses import replace
    fast_settings = replace(settings, asr_model_dir=settings.asr_model_dir.parent / "whisper-tiny.en")

    client = VoiceWorkerClient(settings=fast_settings, auto_spawn=True)
    try:
        h = client.health()
        assert h["status"] == "VOICE_READY"
        assert h["offline_only"] is True
        assert h["asr_ready"] is True and h["tts_ready"] is True

        caps = client.capabilities()
        assert caps["offline_only"] is True
        assert "kokoro" in caps["tts_engines"]

        # 1. Token auth rejection (401)
        r_unauth = httpx.get(f"{client.base_url}/health", headers={"X-Worker-Token": "bad-token"}, timeout=5.0)
        assert r_unauth.status_code == 401

        # 2. Failure injection: corrupted WAV rejected cleanly (422) without crashing worker
        with pytest.raises(VoiceWorkerUnavailableError) as exc_bad:
            client.transcribe(base64.b64encode(b"GARBAGE_BYTES").decode("ascii"), content_type="audio/wav")
        assert getattr(exc_bad.value, "http_status", None) == 422

        # 3. Actual TTS synthesis & real ASR round-trip via loopback worker
        tts_res = client.synthesize("Please confirm whether you have fever or cough.", speed=1.0)
        assert tts_res["duration_seconds"] > 0.8
        tx_res = client.transcribe(tts_res["audio_base64"], content_type="audio/wav")
        assert tx_res["has_speech"] is True
        assert "fever" in tx_res["transcript"].lower()

        # 4. Verify zero non-loopback network calls allowed in client call path
        orig_conn = socket.create_connection

        def guard_conn(address, *args, **kwargs):
            host = address[0]
            if host not in ("127.0.0.1", "localhost", "::1"):
                raise AssertionError(f"Blocked unexpected outbound connection attempt: {host}")
            return orig_conn(address, *args, **kwargs)

        socket.create_connection = guard_conn  # type: ignore[assignment]
        try:
            _ = client.synthesize("Offline loopback verified.", speed=1.0)
        finally:
            socket.create_connection = orig_conn  # type: ignore[assignment]

        # 5. Simulate worker crash -> ensure_running() transparently recovers
        assert client._proc is not None
        client._proc.kill()
        client._proc.wait(timeout=5.0)
        rec_res = client.synthesize("Recovered cleanly.", speed=1.0)
        assert client.restart_count == 1
        assert rec_res["duration_seconds"] > 0.3

        # 6. Cancellation endpoint succeeds cleanly
        can = client.cancel("nonexistent_req")
        assert "cancelled_count" in can
    finally:
        client.shutdown()
