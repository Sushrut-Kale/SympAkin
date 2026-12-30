"""V7.0-A Backend Voice API, Security, Ownership, Isolation & Privacy Tests (Run in .venv)."""
from __future__ import annotations

import base64
import io
import wave
from dataclasses import replace
from pathlib import Path
from typing import Any

import numpy as np
from fastapi.testclient import TestClient

from backend.app.config.settings import load_settings
from backend.app.main import create_app


class _FakeVoiceWorkerClient:
    """Deterministic local loopback mock validating backend API security & confirmation boundaries."""

    def __init__(self) -> None:
        self.cancelled_ids: list[str | None] = []
        self.last_transcribed: dict[str, Any] | None = None

    def health(self) -> dict[str, Any]:
        return {
            "status": "VOICE_READY",
            "offline_only": True,
            "asr_ready": True,
            "tts_ready": True,
            "vad_ready": True,
            "asr_model": "whisper-small.en",
            "asr_device": "cuda",
        }

    def capabilities(self) -> dict[str, Any]:
        return {
            "candidate_id": "SYMPAKIN_OFFLINE_VOICE_V7_0_A_DEV",
            "offline_only": True,
            "asr_models": ["whisper-small.en"],
            "tts_engines": ["kokoro", "piper"],
            "tts_voices": ["am_michael"],
            "speech_rate_range": [0.75, 1.35],
            "max_audio_bytes": 10 * 1024 * 1024,
            "max_audio_seconds": 60.0,
        }

    def transcribe(self, audio_base64: str, content_type: str = "audio/wav", language: str = "en", use_medical_prompt: bool = True, request_id: str | None = None) -> dict[str, Any]:
        raw = base64.b64decode(audio_base64)
        self.last_transcribed = {"len": len(raw), "content_type": content_type}
        # Simulate urgent transcript when header metadata length matches test marker
        txt = "crushing chest pain and unable to breathe" if len(raw) % 2 == 1 else "I have fever and dry cough for two days"
        return {
            "request_id": request_id or "vreq_test",
            "has_speech": True,
            "transcript": txt,
            "raw_transcript": txt,
            "segments": [{"start_sec": 0.0, "end_sec": 1.8, "text": txt}],
            "language": language,
            "confidence_signal": 0.88,
            "low_confidence": False,
            "confidence_note": "Raw acoustic signal only — not calibrated medical confidence.",
            "model_id": "whisper-small.en",
            "device": "cuda",
            "latency_ms": 112.0,
            "audio_duration_sec": 1.8,
            "real_time_factor": 0.062,
            "vad": {"engine": "silero_vad_onnx", "has_speech": True, "speech_ratio": 0.85, "speech_duration_sec": 1.53},
            "preprocessing_warnings": [],
        }

    def synthesize(self, text: str, engine: str | None = None, voice_id: str | None = None, speed: float = 1.0, request_id: str | None = None) -> dict[str, Any]:
        buf = io.BytesIO()
        with wave.open(buf, "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(24000)
            wf.writeframes(np.zeros(4800, dtype=np.int16).tobytes())
        return {
            "request_id": request_id or "vreq_tts",
            "utterance_id": "utt_mock123",
            "audio_base64": base64.b64encode(buf.getvalue()).decode("ascii"),
            "content_type": "audio/wav",
            "sample_rate": 24000,
            "duration_seconds": 0.2,
            "latency_ms": 42.0,
            "time_to_first_audio_ms": 42.0,
            "engine": engine or "kokoro_v1_0_onnx",
            "voice_id": voice_id or "am_michael",
            "speech_rate": speed,
            "original_text": text,
            "normalized_text": text,
            "sentence_timings": [{"index": 0, "text": text, "start_sec": 0.0, "end_sec": 0.2}],
            "envelope_50ms": [0.2, 0.5, 0.4, 0.1],
        }

    def cancel(self, request_id: str | None = None) -> dict[str, Any]:
        self.cancelled_ids.append(request_id)
        return {"cancelled_count": 1, "request_id": request_id}

    def shutdown(self) -> None:
        return


def _make_client(tmp_path: Path, attach_fake_voice: bool = True) -> TestClient:
    cfg = replace(
        load_settings(),
        session_db_path=tmp_path / "voice_api_test.sqlite3",
        admin_key=None,
        nlp_auto_spawn_worker=False,
        voice_auto_spawn_worker=False,
    )
    app = create_app(cfg)
    client = TestClient(app)
    client.__enter__()
    if attach_fake_voice:
        app.state.assessment_service.voice_client = _FakeVoiceWorkerClient()  # type: ignore[assignment]
    return client


def _dummy_wav_b64(even: bool = True) -> str:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(16000)
        wf.writeframes(np.zeros(4000, dtype=np.int16).tobytes())
    raw = buf.getvalue()
    if not even:
        raw += b"\x00"  # odd byte length triggers urgent phrase in mock
    return base64.b64encode(raw).decode("ascii")


def test_voice_status_capabilities_and_graceful_unavailable_fallback(tmp_path: Path) -> None:
    client = _make_client(tmp_path, attach_fake_voice=False)
    try:
        st = client.get("/api/v1/voice/status").json()
        assert st["available"] is False
        assert st["text_fallback_ready"] is True

        # Starting typed consultation works cleanly even when voice worker is off
        sess = client.post("/api/v1/conversation/start", json={"age": 35, "sex": "F", "initial_message": None})
        assert sess.status_code == 200
        sb = sess.json()
        r_tx = client.post(
            "/api/v1/voice/transcribe",
            headers={"X-Session-Token": sb["session_token"]},
            json={"session_id": sb["session_id"], "audio_base64": _dummy_wav_b64(), "content_type": "audio/wav"},
        )
        assert r_tx.status_code == 503
        assert r_tx.json()["error_code"] == "VOICE_UNAVAILABLE"
    finally:
        client.__exit__(None, None, None)


def test_voice_session_ownership_stage_a_isolation_and_safety_preview(tmp_path: Path) -> None:
    client = _make_client(tmp_path, attach_fake_voice=True)
    try:
        st = client.post("/api/v1/conversation/start", json={"age": 40, "sex": "M", "initial_message": None}).json()
        sid, hdr = st["session_id"], {"X-Session-Token": st["session_token"]}

        # Wrong token rejected cleanly (403)
        bad_tok = client.post(
            "/api/v1/voice/transcribe",
            headers={"X-Session-Token": "wrong_token"},
            json={"session_id": sid, "audio_base64": _dummy_wav_b64()},
        )
        assert bad_tok.status_code == 403

        # Valid transcribe NEVER mutates medical evidence (evidence_mutated=False, observed_evidence_count=0)
        ok_tx = client.post(
            "/api/v1/voice/transcribe",
            headers=hdr,
            json={"session_id": sid, "audio_base64": _dummy_wav_b64(even=True), "content_type": "audio/wav"},
        )
        assert ok_tx.status_code == 200
        tb = ok_tx.json()
        assert tb["review_required"] is True
        assert tb["evidence_mutated"] is False
        assert tb["safety_preview"] is None

        state_after_asr = client.get(f"/api/v1/assessment/{sid}/state", headers=hdr).json()
        assert state_after_asr["observed_evidence_count"] == 0

        # Urgent unconfirmed transcript surfaces read-only preliminary safety alert WITHOUT mutating ledger
        urg_tx = client.post(
            "/api/v1/voice/transcribe",
            headers=hdr,
            json={"session_id": sid, "audio_base64": _dummy_wav_b64(even=False), "content_type": "audio/wav"},
        ).json()
        assert urg_tx["safety_preview"]["escalation_required"] is True
        assert client.get(f"/api/v1/assessment/{sid}/state", headers=hdr).json()["observed_evidence_count"] == 0

        # Synthesize & cancel enforce ownership and Pydantic strict extra='forbid'
        syn = client.post(
            "/api/v1/voice/synthesize",
            headers=hdr,
            json={"session_id": sid, "text": "Do you have fever?", "speed": 1.0},
        )
        assert syn.status_code == 200
        assert syn.json()["utterance_id"] == "utt_mock123"

        bad_extra = client.post(
            "/api/v1/voice/synthesize",
            headers=hdr,
            json={"session_id": sid, "text": "Hello", "extra_hack": True},
        )
        assert bad_extra.status_code == 422

        can = client.post("/api/v1/voice/cancel", headers=hdr, json={"session_id": sid, "request_id": "vreq_test"})
        assert can.status_code == 200 and can.json()["cancelled_count"] == 1
    finally:
        client.__exit__(None, None, None)
