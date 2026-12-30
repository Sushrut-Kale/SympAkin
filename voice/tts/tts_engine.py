from __future__ import annotations

import io
import threading
import time
import uuid
import wave
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

from voice.tts.pronunciation import normalize_for_speech, segment_sentences


@dataclass(frozen=True)
class SentenceTiming:
    index: int
    text: str
    start_sec: float
    end_sec: float


@dataclass(frozen=True)
class SynthesisResult:
    utterance_id: str
    wav_bytes: bytes
    sample_rate: int
    duration_seconds: float
    latency_ms: float
    time_to_first_audio_ms: float
    engine: str
    voice_id: str
    speech_rate: float
    original_text: str
    normalized_text: str
    sentence_timings: tuple[SentenceTiming, ...]
    envelope_50ms: tuple[float, ...]


class SynthesisCancelledError(RuntimeError):
    """Raised when an active TTS synthesis is cancelled."""


def _encode_wav_int16(samples: np.ndarray, sample_rate: int) -> bytes:
    x = np.clip(np.asarray(samples, dtype=np.float32), -1.0, 1.0)
    pcm = (x * 32767.0).astype(np.int16)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(int(sample_rate))
        wf.writeframes(pcm.tobytes())
    return buf.getvalue()


def compute_amplitude_envelope(samples: np.ndarray, sample_rate: int, step_ms: int = 50) -> tuple[float, ...]:
    """Compute normalized RMS amplitude envelope in 50 ms bins for preliminary jaw modulation."""
    x = np.asarray(samples, dtype=np.float32)
    step = max(1, int(round(sample_rate * step_ms / 1000.0)))
    env: list[float] = []
    for i in range(0, x.shape[0], step):
        seg = x[i : i + step]
        rms = float(np.sqrt(np.mean(np.square(seg, dtype=np.float64)) + 1e-12))
        env.append(round(min(1.0, rms * 3.8), 3))
    return tuple(env)


class KokoroTtsEngine:
    """Offline Apache-2.0 Kokoro-82M v1.0 ONNX TTS engine running cleanly on CPU."""

    def __init__(self, model_path: Path, voices_path: Path, default_voice: str = "am_michael") -> None:
        if not model_path.is_file() or not voices_path.is_file():
            raise FileNotFoundError(f"Kokoro TTS artifacts missing: {model_path} / {voices_path}")
        import onnxruntime as ort
        from kokoro_onnx import Kokoro

        self.model_path = model_path
        self.voices_path = voices_path
        self.default_voice = default_voice
        sess_opts = ort.SessionOptions()
        sess_opts.intra_op_num_threads = 6
        sess_opts.inter_op_num_threads = 1
        sess_opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
        sess_opts.add_session_config_entry("session.intra_op.allow_spinning", "0")
        sess = ort.InferenceSession(str(model_path), sess_options=sess_opts, providers=["CPUExecutionProvider"])
        self.kokoro = Kokoro.from_session(sess, str(voices_path))

    def warmup(self) -> float:
        t0 = time.perf_counter()
        self.kokoro.create("Ready.", voice=self.default_voice, speed=1.0, lang="en-us")
        return round((time.perf_counter() - t0) * 1000.0, 2)

    def synthesize(
        self,
        text: str,
        voice_id: str | None = None,
        speed: float = 1.0,
        cancel_event: threading.Event | None = None,
    ) -> SynthesisResult:
        t0 = time.perf_counter()
        cleaned_raw = (text or "").strip()
        if not cleaned_raw:
            raise ValueError("Cannot synthesize empty text.")
        if len(cleaned_raw) > 1500:
            raise ValueError("TTS input text exceeds maximum 1500 character limit.")

        bounded_speed = max(0.75, min(1.35, float(speed)))
        chosen_voice = voice_id or self.default_voice
        sentences = segment_sentences(cleaned_raw)
        if not sentences:
            raise ValueError("No speakable content after normalization.")

        audio_chunks: list[np.ndarray] = []
        timings: list[SentenceTiming] = []
        sr = 24000
        cursor_sec = 0.0
        ttfa_ms = 0.0

        for idx, sent in enumerate(sentences):
            if cancel_event is not None and cancel_event.is_set():
                raise SynthesisCancelledError("TTS synthesis cancelled.")
            samples, sample_rate = self.kokoro.create(
                sent,
                voice=chosen_voice,
                speed=bounded_speed,
                lang="en-us",
            )
            sr = int(sample_rate)
            if idx == 0:
                ttfa_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            chunk = np.asarray(samples, dtype=np.float32)
            dur = float(chunk.shape[0]) / float(sr)
            timings.append(SentenceTiming(index=idx, text=sent, start_sec=round(cursor_sec, 3), end_sec=round(cursor_sec + dur, 3)))
            audio_chunks.append(chunk)
            cursor_sec += dur
            if idx < len(sentences) - 1:
                pause = np.zeros(int(sr * 0.14), dtype=np.float32)
                audio_chunks.append(pause)
                cursor_sec += 0.14

        full_audio = np.concatenate(audio_chunks, axis=0) if audio_chunks else np.zeros(0, dtype=np.float32)
        wav_bytes = _encode_wav_int16(full_audio, sr)
        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)

        return SynthesisResult(
            utterance_id=f"utt_{uuid.uuid4().hex[:12]}",
            wav_bytes=wav_bytes,
            sample_rate=sr,
            duration_seconds=round(float(full_audio.shape[0]) / float(sr), 3),
            latency_ms=latency_ms,
            time_to_first_audio_ms=ttfa_ms or latency_ms,
            engine="kokoro_v1_0_onnx",
            voice_id=chosen_voice,
            speech_rate=bounded_speed,
            original_text=cleaned_raw,
            normalized_text=" ".join(sentences),
            sentence_timings=tuple(timings),
            envelope_50ms=compute_amplitude_envelope(full_audio, sr),
        )


class PiperTtsEngine:
    """Offline MIT-licensed Piper neural ONNX TTS engine running cleanly on CPU."""

    def __init__(self, model_path: Path) -> None:
        if not model_path.is_file():
            raise FileNotFoundError(f"Piper ONNX model missing: {model_path}")
        import onnxruntime as ort
        from piper_tts.voice import PiperVoice

        self.model_path = model_path
        self.voice_id = model_path.stem
        self.voice = PiperVoice.load(str(model_path))
        sess_opts = ort.SessionOptions()
        sess_opts.intra_op_num_threads = 4
        sess_opts.inter_op_num_threads = 1
        sess_opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
        sess_opts.add_session_config_entry("session.intra_op.allow_spinning", "0")
        self.voice.session = ort.InferenceSession(str(model_path), sess_options=sess_opts, providers=["CPUExecutionProvider"])

    def warmup(self) -> float:
        t0 = time.perf_counter()
        self.synthesize("Ready.")
        return round((time.perf_counter() - t0) * 1000.0, 2)

    def synthesize(
        self,
        text: str,
        voice_id: str | None = None,
        speed: float = 1.0,
        cancel_event: threading.Event | None = None,
    ) -> SynthesisResult:
        from piper_tts.config import SynthesisConfig

        t0 = time.perf_counter()
        cleaned_raw = (text or "").strip()
        if not cleaned_raw:
            raise ValueError("Cannot synthesize empty text.")
        if len(cleaned_raw) > 1500:
            raise ValueError("TTS input text exceeds maximum 1500 character limit.")
        if cancel_event is not None and cancel_event.is_set():
            raise SynthesisCancelledError("TTS synthesis cancelled.")

        bounded_speed = max(0.75, min(1.35, float(speed)))
        sentences = segment_sentences(cleaned_raw)
        normalized = " ".join(sentences) if sentences else normalize_for_speech(cleaned_raw)
        syn_cfg = SynthesisConfig(length_scale=round(1.0 / bounded_speed, 3), sentence_silence=0.16)

        buf = io.BytesIO()
        with wave.open(buf, "wb") as wf:
            self.voice.synthesize_wav(normalized, wf, syn_config=syn_cfg)
        wav_bytes = buf.getvalue()

        with wave.open(io.BytesIO(wav_bytes), "rb") as rf:
            sr = rf.getframerate()
            n_frames = rf.getnframes()
            pcm = np.frombuffer(rf.readframes(n_frames), dtype=np.int16).astype(np.float32) / 32768.0

        dur = float(pcm.shape[0]) / float(sr) if sr > 0 else 0.0
        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        # Approximate proportional sentence timing spans over output duration
        total_chars = max(1, sum(len(s) for s in sentences))
        timings: list[SentenceTiming] = []
        cursor = 0.0
        for idx, s in enumerate(sentences):
            frac = len(s) / total_chars
            span = dur * frac
            timings.append(SentenceTiming(index=idx, text=s, start_sec=round(cursor, 3), end_sec=round(cursor + span, 3)))
            cursor += span

        return SynthesisResult(
            utterance_id=f"utt_{uuid.uuid4().hex[:12]}",
            wav_bytes=wav_bytes,
            sample_rate=int(sr),
            duration_seconds=round(dur, 3),
            latency_ms=latency_ms,
            time_to_first_audio_ms=latency_ms,
            engine="piper_onnx",
            voice_id=voice_id or self.voice_id,
            speech_rate=bounded_speed,
            original_text=cleaned_raw,
            normalized_text=normalized,
            sentence_timings=tuple(timings),
            envelope_50ms=compute_amplitude_envelope(pcm, int(sr)),
        )
