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

from voice.alignment.aligner import align_kokoro_timings, align_piper_acoustic_dp
from voice.phonemes.phonemizer import phonemize_with_piper
from voice.tts.pronunciation import coalesce_sentences_for_tts, normalize_for_speech, segment_sentences

PIPER_VOICE_LICENSES: dict[str, str] = {
    "en_US-lessac-medium": "RESTRICTED_RESEARCH_ONLY_NONCOMMERCIAL (Lessac/Blizzard corpus)",
    "en_US-ryan-medium": "RESTRICTED_RESEARCH_ONLY_NONCOMMERCIAL (fine-tuned from Lessac)",
    "en_GB-alan-medium": "ALL_RIGHTS_RESERVED_NONCOMMERCIAL (Mycroft AI apope_low)",
}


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
    speech_timeline: dict[str, Any] | None = None
    first_playable_audio_ms: float = 0.0
    voice_license: str = "apache-2.0"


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

    def __init__(
        self,
        model_path: Path,
        voices_path: Path,
        default_voice: str = "am_michael",
        intra_threads: int = 6,
        inter_threads: int = 1,
    ) -> None:
        if not model_path.is_file() or not voices_path.is_file():
            raise FileNotFoundError(f"Kokoro TTS artifacts missing: {model_path} / {voices_path}")
        import onnxruntime as ort
        from kokoro_onnx import Kokoro

        self.model_path = model_path
        self.voices_path = voices_path
        self.default_voice = default_voice
        sess_opts = ort.SessionOptions()
        # V8.1 bounded thread budget across workers: avoids CPU oversubscription under concurrent WebGL/ASR
        sess_opts.intra_op_num_threads = max(1, int(intra_threads))
        sess_opts.inter_op_num_threads = max(1, int(inter_threads))
        sess_opts.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
        sess_opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
        sess_opts.add_session_config_entry("session.intra_op.allow_spinning", "0")
        sess = ort.InferenceSession(str(model_path), sess_options=sess_opts, providers=["CPUExecutionProvider"])
        self.kokoro = Kokoro.from_session(sess, str(voices_path))

    def warmup(self) -> float:
        t0 = time.perf_counter()
        if hasattr(self.kokoro, "create_timed"):
            self.kokoro.create_timed("Ready.", voice=self.default_voice, speed=1.0, lang="en-us")
        else:
            self.kokoro.create("Ready.", voice=self.default_voice, speed=1.0, lang="en-us")
        return round((time.perf_counter() - t0) * 1000.0, 2)

    def synthesize(
        self,
        text: str,
        voice_id: str | None = None,
        speed: float = 1.0,
        cancel_event: threading.Event | None = None,
        session_id: str | None = None,
    ) -> SynthesisResult:
        t0 = time.perf_counter()
        cleaned_raw = (text or "").strip()
        if not cleaned_raw:
            raise ValueError("Cannot synthesize empty text.")
        if len(cleaned_raw) > 1500:
            raise ValueError("TTS input text exceeds maximum 1500 character limit.")

        bounded_speed = max(0.75, min(1.35, float(speed)))
        chosen_voice = voice_id or self.default_voice
        kokoro_lang = "en-gb" if chosen_voice.startswith(("bm_", "bf_")) else "en-us"
        sentences = coalesce_sentences_for_tts(cleaned_raw)
        if not sentences:
            raise ValueError("No speakable content after normalization.")

        audio_chunks: list[np.ndarray] = []
        timings: list[SentenceTiming] = []
        shifted_phoneme_timings: list[Any] = []
        used_measured_timings = False
        sr = 24000
        cursor_sec = 0.0
        ttfa_ms = 0.0

        class _ShiftedTiming:
            __slots__ = ("phoneme", "start", "end")

            def __init__(self, phoneme: str, start: float, end: float) -> None:
                self.phoneme = phoneme
                self.start = start
                self.end = end

        for idx, sent in enumerate(sentences):
            if cancel_event is not None and cancel_event.is_set():
                raise SynthesisCancelledError("TTS synthesis cancelled.")
            raw_t: list[Any] = []
            if hasattr(self.kokoro, "create_timed"):
                try:
                    samples, sample_rate, raw_t = self.kokoro.create_timed(
                        sent,
                        voice=chosen_voice,
                        speed=bounded_speed,
                        lang=kokoro_lang,
                    )
                    if raw_t:
                        used_measured_timings = True
                except Exception:
                    samples, sample_rate = self.kokoro.create(
                        sent,
                        voice=chosen_voice,
                        speed=bounded_speed,
                        lang=kokoro_lang,
                    )
            else:
                samples, sample_rate = self.kokoro.create(
                    sent,
                    voice=chosen_voice,
                    speed=bounded_speed,
                    lang=kokoro_lang,
                )

            sr = int(sample_rate)
            if idx == 0:
                ttfa_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            chunk = np.asarray(samples, dtype=np.float32)
            dur = float(chunk.shape[0]) / float(sr)
            timings.append(SentenceTiming(index=idx, text=sent, start_sec=round(cursor_sec, 3), end_sec=round(cursor_sec + dur, 3)))
            if raw_t:
                for tm in raw_t:
                    shifted_phoneme_timings.append(
                        _ShiftedTiming(
                            str(getattr(tm, "phoneme", "")),
                            cursor_sec + float(getattr(tm, "start", 0.0)),
                            cursor_sec + float(getattr(tm, "end", 0.0)),
                        )
                    )
            audio_chunks.append(chunk)
            cursor_sec += dur
            if idx < len(sentences) - 1:
                pause_sec = 0.14
                pause = np.zeros(int(sr * pause_sec), dtype=np.float32)
                audio_chunks.append(pause)
                if raw_t:
                    shifted_phoneme_timings.append(_ShiftedTiming(" ", cursor_sec, cursor_sec + pause_sec))
                cursor_sec += pause_sec

        full_audio = np.concatenate(audio_chunks, axis=0) if audio_chunks else np.zeros(0, dtype=np.float32)
        total_dur = float(full_audio.shape[0]) / float(sr) if sr > 0 else 0.0
        wav_bytes = _encode_wav_int16(full_audio, sr)
        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        utt_id = f"utt_{uuid.uuid4().hex[:12]}"
        normalized_all = " ".join(sentences)

        if used_measured_timings and shifted_phoneme_timings:
            speech_tl = align_kokoro_timings(
                shifted_phoneme_timings,
                utterance_id=utt_id,
                session_id=session_id,
                normalized_text=normalized_all,
                voice_id=chosen_voice,
                sample_rate=sr,
                audio_duration_sec=total_dur,
                phonemizer_source="kokoro_misaki_espeak",
            )
        else:
            ph_toks, ph_src = phonemize_with_piper(None, normalized_all)
            speech_tl = align_piper_acoustic_dp(
                ph_toks,
                full_audio,
                sr,
                utterance_id=utt_id,
                session_id=session_id,
                normalized_text=normalized_all,
                voice_id=chosen_voice,
                phonemizer_source=ph_src,
            )

        return SynthesisResult(
            utterance_id=utt_id,
            wav_bytes=wav_bytes,
            sample_rate=sr,
            duration_seconds=round(total_dur, 3),
            latency_ms=latency_ms,
            time_to_first_audio_ms=ttfa_ms or latency_ms,
            first_playable_audio_ms=ttfa_ms or latency_ms,
            engine="kokoro_v1_0_onnx",
            voice_id=chosen_voice,
            speech_rate=bounded_speed,
            original_text=cleaned_raw,
            normalized_text=normalized_all,
            sentence_timings=tuple(timings),
            envelope_50ms=compute_amplitude_envelope(full_audio, sr),
            speech_timeline=speech_tl,
            voice_license="apache-2.0 (hexgrad/Kokoro-82M weights + voices-v1.0.bin)",
        )


class PiperTtsEngine:
    """Offline Piper neural ONNX TTS engine (runtime wrapper MIT; voice model licenses tracked in PIPER_VOICE_LICENSES)."""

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
        session_id: str | None = None,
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

        ph_toks, ph_src = phonemize_with_piper(self.voice, normalized)
        buf = io.BytesIO()
        with wave.open(buf, "wb") as wf:
            self.voice.synthesize_wav(normalized, wf, syn_config=syn_cfg)
        wav_bytes = buf.getvalue()

        with wave.open(io.BytesIO(wav_bytes), "rb") as rf:
            sr = rf.getframerate()
            n_frames = rf.getnframes()
            pcm = np.frombuffer(rf.readframes(n_frames), dtype=np.int16).astype(np.float32) / 32768.0

        dur = float(pcm.shape[0]) / float(sr) if sr > 0 else 0.0
        utt_id = f"utt_{uuid.uuid4().hex[:12]}"
        chosen_vid = voice_id or self.voice_id
        speech_tl = align_piper_acoustic_dp(
            ph_toks,
            pcm,
            int(sr),
            utterance_id=utt_id,
            session_id=session_id,
            normalized_text=normalized,
            voice_id=chosen_vid,
            phonemizer_source=ph_src,
        )
        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        total_chars = max(1, sum(len(s) for s in sentences))
        timings: list[SentenceTiming] = []
        cursor = 0.0
        for idx, s in enumerate(sentences):
            frac = len(s) / total_chars
            span = dur * frac
            timings.append(SentenceTiming(index=idx, text=s, start_sec=round(cursor, 3), end_sec=round(cursor + span, 3)))
            cursor += span

        return SynthesisResult(
            utterance_id=utt_id,
            wav_bytes=wav_bytes,
            sample_rate=int(sr),
            duration_seconds=round(dur, 3),
            latency_ms=latency_ms,
            time_to_first_audio_ms=latency_ms,
            first_playable_audio_ms=latency_ms,
            engine="piper_onnx",
            voice_id=chosen_vid,
            speech_rate=bounded_speed,
            original_text=cleaned_raw,
            normalized_text=normalized,
            sentence_timings=tuple(timings),
            envelope_50ms=compute_amplitude_envelope(pcm, int(sr)),
            speech_timeline=speech_tl,
            voice_license=PIPER_VOICE_LICENSES.get(self.voice_id, "CHECK_MODEL_CARD"),
        )
