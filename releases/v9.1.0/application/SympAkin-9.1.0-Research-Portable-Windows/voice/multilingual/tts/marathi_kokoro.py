"""Offline Marathi & Minglish TTS wrapper for shreyask/bol-tts-marathi-onnx (Apache-2.0).

Uses local eSpeak-NG (`mr` / `en-us`) via espeakng_loader/phonemizer, wraps BOS=0/EOS=0,
strips breathy Rasa BOS/EOS padding (`bos_frames * 600` / `eos_frames * 600`), and emits
honestly tagged `MODEL_DERIVED_DURATION` / `model_emitted_duration` timelines from `pred_dur`.
"""
from __future__ import annotations

import io
import json
import threading
import time
import uuid
import wave
from pathlib import Path
from typing import Any

import numpy as np

from voice.alignment.aligner import TIMELINE_VERSION, validate_timeline
from voice.multilingual.pronunciation.indic_pronunciation import (
    normalize_for_multilingual_speech,
    segment_multilingual_clauses,
)
from voice.multilingual.visemes.indic_visemes import indic_ipa_to_viseme
from voice.tts.tts_engine import SynthesisCancelledError, SynthesisResult, SentenceTiming, compute_amplitude_envelope
from voice.visemes.mapping import VISEME_SPECS, is_suprasegmental

HOP_SAMPLES = 600  # 600 samples at 24 kHz = 25 ms per duration frame
DEFAULT_SAMPLE_RATE = 24000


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


_ESPEAK_INITIALIZED = False
_ESPEAK_LOCK = threading.Lock()


def _phonemize_marathi(text: str) -> str:
    """Offline eSpeak-NG phonemization for Marathi + embedded English via espeakng_loader."""
    global _ESPEAK_INITIALIZED
    import espeakng_loader
    from phonemizer.backend.espeak.wrapper import EspeakWrapper
    from phonemizer import phonemize

    with _ESPEAK_LOCK:
        if not _ESPEAK_INITIALIZED:
            EspeakWrapper.set_library(espeakng_loader.get_library_path())
            EspeakWrapper.set_data_path(espeakng_loader.get_data_path())
            _ESPEAK_INITIALIZED = True
    ph = phonemize(
        text,
        language="mr",
        backend="espeak",
        strip=True,
        preserve_punctuation=True,
        with_stress=True,
    )
    return str(ph or "").strip()


class MarathiBolTtsEngine:
    """Offline Apache-2.0 Kokoro-82M Marathi/Minglish ONNX TTS engine (supports FP32 & Q8 models)."""

    def __init__(
        self,
        model_dir: Path,
        use_quantized: bool = True,
        default_voice: str = "mm_vivek",
        intra_threads: int = 6,
        inter_threads: int = 1,
    ) -> None:
        import onnxruntime as ort
        import torch

        self.model_dir = Path(model_dir)
        self.cfg_path = self.model_dir / "config.json"
        self.onnx_path = self.model_dir / ("onnx/model_q8.onnx" if use_quantized else "onnx/model.onnx")
        if not self.onnx_path.is_file() or not self.cfg_path.is_file():
            raise FileNotFoundError(f"Marathi Bol TTS artifacts missing under {self.model_dir}")

        cfg = json.loads(self.cfg_path.read_text(encoding="utf-8"))
        self.vocab: dict[str, int] = dict(cfg.get("vocab", {}))
        self.default_voice = default_voice
        self.use_quantized = use_quantized
        self._voices: dict[str, np.ndarray] = {}
        voices_dir = self.model_dir / "voices"
        for pt in sorted(voices_dir.glob("*.pt")):
            t = torch.load(str(pt), map_location="cpu", weights_only=True)
            self._voices[pt.stem] = t.detach().cpu().numpy().astype(np.float32)

        so = ort.SessionOptions()
        so.intra_op_num_threads = max(1, int(intra_threads))
        so.inter_op_num_threads = max(1, int(inter_threads))
        so.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
        so.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
        so.add_session_config_entry("session.intra_op.allow_spinning", "0")
        self.sess = ort.InferenceSession(str(self.onnx_path), sess_options=so, providers=["CPUExecutionProvider"])
        self._input_names: frozenset[str] = frozenset(i.name for i in self.sess.get_inputs())
        self.style_input_key = "ref_s" if "ref_s" in self._input_names else "style"
        self.supports_speed_input = "speed" in self._input_names
        self.available_voices = tuple(sorted(self._voices.keys()))

    def warmup(self) -> float:
        t0 = time.perf_counter()
        self.synthesize("नमस्कार.", voice_id=self.default_voice)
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
        orig = (text or "").strip()
        if not orig:
            raise ValueError("Cannot synthesize empty Marathi text.")
        if len(orig) > 1500:
            raise ValueError("TTS input text exceeds maximum 1500 character limit.")

        chosen_voice = voice_id if (voice_id and voice_id in self._voices) else self.default_voice
        if chosen_voice not in self._voices:
            chosen_voice = self.available_voices[0]
        voice_pack = self._voices[chosen_voice]
        bounded_speed = max(0.75, min(1.35, float(speed)))

        norm_full = normalize_for_multilingual_speech(orig, "mr")
        clauses = segment_multilingual_clauses(norm_full, max_chunk_chars=160)
        if not clauses:
            raise ValueError("No speakable Marathi content after normalization.")

        audio_chunks: list[np.ndarray] = []
        sent_timings: list[SentenceTiming] = []
        phonemes_tl: list[dict[str, Any]] = []
        cursor_sec = 0.0
        ttfa_ms = 0.0

        for idx, cl in enumerate(clauses):
            if cancel_event is not None and cancel_event.is_set():
                raise SynthesisCancelledError("Marathi TTS synthesis cancelled.")
            ph_str = _phonemize_marathi(cl)
            # Filter strictly to vocab tokens; cap to voicepack length - 2
            content_toks = [ch for ch in ph_str if ch in self.vocab]
            max_len = min(len(content_toks), voice_pack.shape[0] - 1, 480)
            content_toks = content_toks[:max_len]
            if not content_toks:
                continue
            content_ids = [self.vocab[ch] for ch in content_toks]
            input_ids = np.array([[0, *content_ids, 0]], dtype=np.int64)
            style = voice_pack[len(content_ids)].astype(np.float32)
            if style.ndim == 1:
                style = style[None, :]
            spd = np.array([bounded_speed], dtype=np.float32)

            feed: dict[str, Any] = {"input_ids": input_ids, self.style_input_key: style}
            if self.supports_speed_input:
                feed["speed"] = spd
            out_audio, pred_dur = self.sess.run(None, feed)
            wav = np.asarray(out_audio).reshape(-1).astype(np.float32)
            durs = np.asarray(pred_dur).reshape(-1).astype(np.int64)

            # Strip Rasa BOS/EOS breathy padding per official model card
            bos_f = int(durs[0]) if durs.size > 0 else 0
            eos_f = int(durs[-1]) if durs.size > 1 else 0
            start_samp = min(max(0, bos_f * HOP_SAMPLES), max(0, wav.shape[0] - 1))
            end_samp = max(start_samp + 1, wav.shape[0] - max(0, eos_f * HOP_SAMPLES))
            trimmed = wav[start_samp:end_samp]
            dur_s = float(trimmed.shape[0]) / float(DEFAULT_SAMPLE_RATE)

            if idx == 0:
                ttfa_ms = round((time.perf_counter() - t0) * 1000.0, 2)

            # Map model-derived per-phoneme frame durations onto timeline relative to trimmed start
            content_durs = durs[1 : 1 + len(content_toks)] if durs.size >= len(content_toks) + 2 else np.ones(len(content_toks), dtype=np.int64)
            total_f = max(1.0, float(np.sum(content_durs)))
            local_cur = 0.0
            for tok, df in zip(content_toks, content_durs):
                span = dur_s * (float(max(1, int(df))) / total_f)
                if is_suprasegmental(tok):
                    if phonemes_tl:
                        phonemes_tl[-1]["end_sec"] = round(min(cursor_sec + dur_s, phonemes_tl[-1]["end_sec"] + span), 4)
                else:
                    vid = indic_ipa_to_viseme(tok)
                    phonemes_tl.append({
                        "phoneme": tok,
                        "viseme_id": vid,
                        "start_sec": round(cursor_sec + local_cur, 4),
                        "end_sec": round(cursor_sec + local_cur + span, 4),
                    })
                local_cur += span

            sent_timings.append(SentenceTiming(idx, cl, round(cursor_sec, 3), round(cursor_sec + dur_s, 3)))
            audio_chunks.append(trimmed)
            cursor_sec += dur_s
            if idx < len(clauses) - 1:
                p_sec = 0.14
                audio_chunks.append(np.zeros(int(DEFAULT_SAMPLE_RATE * p_sec), dtype=np.float32))
                phonemes_tl.append({"phoneme": " ", "viseme_id": "viseme_sil", "start_sec": round(cursor_sec, 4), "end_sec": round(cursor_sec + p_sec, 4)})
                cursor_sec += p_sec

        full = np.concatenate(audio_chunks, axis=0) if audio_chunks else np.zeros(0, dtype=np.float32)
        total_dur = float(full.shape[0]) / float(DEFAULT_SAMPLE_RATE)
        wav_bytes = _encode_wav_int16(full, DEFAULT_SAMPLE_RATE)
        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        utt_id = f"utt_{uuid.uuid4().hex[:12]}"

        # Collapse adjacent identical visemes
        visemes: list[dict[str, Any]] = []
        for ph in phonemes_tl:
            vid = ph["viseme_id"]
            st, en = float(ph["start_sec"]), float(ph["end_sec"])
            if visemes and visemes[-1]["viseme_id"] == vid and st - visemes[-1]["end_sec"] <= 0.008:
                visemes[-1]["end_sec"] = round(max(visemes[-1]["end_sec"], en), 4)
                visemes[-1]["phonemes"].append(ph["phoneme"])
            else:
                visemes.append({
                    "viseme_id": vid,
                    "start_sec": round(st, 4),
                    "end_sec": round(max(en, st + 0.01), 4),
                    "jaw_hint": VISEME_SPECS[vid].jaw_hint,
                    "is_bilabial": VISEME_SPECS[vid].is_bilabial,
                    "phonemes": [ph["phoneme"]],
                })

        tl: dict[str, Any] = {
            "timeline_version": TIMELINE_VERSION,
            "utterance_id": utt_id,
            "session_id": session_id,
            "audio_id": utt_id,
            "normalized_text": " ".join(clauses),
            "voice_id": chosen_voice,
            "language": "mr",
            "sample_rate": DEFAULT_SAMPLE_RATE,
            "audio_duration_sec": round(total_dur, 4),
            "alignment_method": "model_emitted_duration",
            "alignment_quality_status": "MODEL_DERIVED_DURATION",
            "alignment_quality_basis": "Kokoro-82M Marathi ONNX pred_dur tensor (BOS/EOS stripped); not independently verified acoustic boundary.",
            "phonemizer": "espeak_ng_mr",
            "phonemes": phonemes_tl,
            "visemes": visemes,
            "diagnostics": {
                "quantized_q8": self.use_quantized,
                "bos_eos_stripped": True,
                "style_input_key": self.style_input_key,
                "supports_speed_input": self.supports_speed_input,
                "speed_ignored_if_unsupported": not self.supports_speed_input and abs(bounded_speed - 1.0) > 1e-3,
            },
        }
        ok, errs = validate_timeline(tl)
        tl["valid"] = ok
        if errs:
            tl["validation_errors"] = errs

        return SynthesisResult(
            utterance_id=utt_id,
            wav_bytes=wav_bytes,
            sample_rate=DEFAULT_SAMPLE_RATE,
            duration_seconds=round(total_dur, 3),
            latency_ms=latency_ms,
            time_to_first_audio_ms=ttfa_ms or latency_ms,
            first_playable_audio_ms=ttfa_ms or latency_ms,
            engine="bol_tts_marathi_q8" if self.use_quantized else "bol_tts_marathi_fp32",
            voice_id=chosen_voice,
            speech_rate=bounded_speed,
            original_text=orig,
            normalized_text=" ".join(clauses),
            sentence_timings=tuple(sent_timings),
            envelope_50ms=compute_amplitude_envelope(full, DEFAULT_SAMPLE_RATE),
            speech_timeline=tl,
            voice_license="apache-2.0 (shreyask/bol-tts-marathi-onnx; training corpora: Rasa, IndicVoices-R, IndicTTS_Marathi)",
        )
