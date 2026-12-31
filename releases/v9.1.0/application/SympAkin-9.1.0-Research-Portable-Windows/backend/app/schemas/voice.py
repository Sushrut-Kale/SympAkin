"""Strict Pydantic schemas for V7.0-A Offline Voice Endpoints (zero arbitrary payload pass-through)."""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class VoiceTranscribeJsonRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    session_id: str = Field(..., min_length=4, max_length=128)
    audio_base64: str = Field(..., min_length=8, max_length=14_500_000)
    content_type: str = Field(default="audio/wav", min_length=5, max_length=64)
    language: str = Field(default="en", min_length=2, max_length=16)
    use_medical_prompt: bool = True
    allow_experimental: bool = False
    request_id: str | None = Field(default=None, max_length=64)


class VoiceSynthesizeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    session_id: str = Field(..., min_length=4, max_length=128)
    text: str = Field(..., min_length=1, max_length=1500)
    engine: str | None = Field(default=None, max_length=32)
    voice_id: str | None = Field(default=None, max_length=64)
    speed: float = Field(default=1.0, ge=0.75, le=1.35)
    request_id: str | None = Field(default=None, max_length=64)


class VoiceCancelRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    session_id: str = Field(..., min_length=4, max_length=128)
    request_id: str | None = Field(default=None, max_length=64)


class VoiceVadMetadata(BaseModel):
    engine: str
    has_speech: bool
    speech_ratio: float
    speech_duration_sec: float


class VoiceTranscribeResponse(BaseModel):
    request_id: str
    has_speech: bool
    transcript: str
    raw_transcript: str
    segments: list[dict[str, Any]]
    language: str
    confidence_signal: float
    low_confidence: bool
    confidence_note: str
    model_id: str
    device: str
    asr_identity: dict[str, Any] | None = None
    latency_ms: float
    audio_duration_sec: float
    real_time_factor: float
    vad: VoiceVadMetadata
    preprocessing_warnings: list[str]
    review_required: bool = True
    evidence_mutated: bool = False
    safety_preview: dict[str, Any] | None = None


class VoiceSynthesizeResponse(BaseModel):
    request_id: str
    utterance_id: str
    audio_base64: str
    content_type: str
    sample_rate: int
    duration_seconds: float
    latency_ms: float
    time_to_first_audio_ms: float
    first_playable_audio_ms: float | None = None
    engine: str
    voice_id: str
    voice_license: str | None = None
    speech_rate: float
    original_text: str
    normalized_text: str
    sentence_timings: list[dict[str, Any]]
    envelope_50ms: list[float]
    speech_timeline: dict[str, Any] | None = None
