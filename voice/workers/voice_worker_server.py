"""Loopback-only token-authenticated offline Voice Worker (ASR + VAD + TTS in .venv_voice)."""
from __future__ import annotations

import argparse
import base64
import hmac
import json
import os
import secrets
import sys
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

ROOT = Path(os.environ.get("SYMPAKIN_ROOT", Path(__file__).resolve().parents[2])).resolve()
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"

from voice.audio.preprocessing import preprocess_audio
from voice.audio.validation import AudioValidationError, decode_validated_audio
from voice.configs.settings import VoiceSettings, load_voice_settings
from voice.stt.vocabulary import SYMPTOM_BIAS_PROMPT
from voice.stt.whisper_engine import LocalWhisperEngine, TranscriptionCancelledError
from voice.tts.tts_engine import KokoroTtsEngine, PiperTtsEngine, SynthesisCancelledError
from voice.vad.vad_engine import SileroOnnxVad, WebRtcVadDetector

MAX_WORKER_BODY_BYTES = 16 * 1024 * 1024  # accommodates base64 of <=10MB audio payload


class VoiceWorkerRuntime:
    """Manages local ASR, VAD, and TTS models with bounded concurrency & cooperative cancellation."""

    def __init__(self, settings: VoiceSettings, device: str | None = None, max_concurrency: int = 2) -> None:
        self.settings = settings
        self.start_time = time.monotonic()
        self.semaphore = threading.BoundedSemaphore(max_concurrency)
        self.max_concurrency = max_concurrency
        self.active_requests = 0
        self._state_lock = threading.Lock()
        self._asr_lock = threading.Lock()
        self._tts_lock = threading.Lock()
        self._cancels: dict[str, threading.Event] = {}

        self.state = "MODEL_LOADING"
        self.error_detail: str | None = None
        self.asr_engine: LocalWhisperEngine | None = None
        self.asr_multilingual_engine: LocalWhisperEngine | None = None
        self.kokoro_engine: KokoroTtsEngine | None = None
        self.piper_engine: PiperTtsEngine | None = None
        self.marathi_tts_engine: Any = None
        self._last_marathi_tts_ts: float = 0.0
        self.vad_silero: SileroOnnxVad | None = None
        self.vad_webrtc: WebRtcVadDetector | None = None
        self.device_override = device

        self._load_models()

    def _ensure_multilingual_asr(self) -> LocalWhisperEngine | None:
        # V8.1: whisper-large-v3-turbo is natively multilingual; only fall back to whisper-small if needed
        if self.asr_engine is not None and "turbo" in self.asr_engine.model_label.lower():
            return self.asr_engine
        if self.asr_multilingual_engine is not None:
            return self.asr_multilingual_engine
        multi_dir = self.settings.asr_model_dir.parent / "whisper-small"
        if not multi_dir.is_dir():
            multi_dir = ROOT / "artifacts" / "voice_v7_0_a" / "models" / "asr" / "whisper-small"
        if multi_dir.is_dir():
            eng = LocalWhisperEngine(multi_dir, device=self.device_override, model_label="whisper-small-multilingual")
            eng.warmup()
            self.asr_multilingual_engine = eng
        return self.asr_multilingual_engine

    def _ensure_marathi_tts(self) -> Any:
        self._last_marathi_tts_ts = time.monotonic()
        if self.marathi_tts_engine is not None:
            return self.marathi_tts_engine
        bol_dir = ROOT / "artifacts" / "multilingual_v7_1" / "models" / "tts" / "bol_tts_marathi_onnx"
        onnx_name = "model_q8.onnx" if self.settings.marathi_tts_use_quantized else "model.onnx"
        if (bol_dir / "onnx" / onnx_name).is_file():
            from voice.multilingual.tts.marathi_kokoro import MarathiBolTtsEngine
            eng = MarathiBolTtsEngine(
                bol_dir,
                use_quantized=self.settings.marathi_tts_use_quantized,
                default_voice="mm_vivek",
                intra_threads=self.settings.onnx_intra_threads,
                inter_threads=self.settings.onnx_inter_threads,
            )
            eng.warmup()
            self.marathi_tts_engine = eng
        return self.marathi_tts_engine

    def maybe_evict_idle_models(self) -> bool:
        """Evict optional lazily-loaded models when idle past marathi_idle_evict_seconds."""
        evict_s = self.settings.marathi_idle_evict_seconds
        if evict_s <= 0 or self.marathi_tts_engine is None or self._last_marathi_tts_ts <= 0:
            return False
        if (time.monotonic() - self._last_marathi_tts_ts) >= evict_s:
            with self._tts_lock:
                self.marathi_tts_engine = None
            return True
        return False

    def _load_models(self) -> None:
        errs: list[str] = []
        try:
            self.vad_silero = SileroOnnxVad(self.settings.vad_onnx_path)
        except Exception as exc:
            errs.append(f"vad_silero:{type(exc).__name__}")
        try:
            self.vad_webrtc = WebRtcVadDetector(aggressiveness=2)
        except Exception as exc:
            errs.append(f"vad_webrtc:{type(exc).__name__}")

        try:
            asr_dir = self.settings.asr_model_dir
            if not asr_dir.is_dir() and self.settings.asr_fallback_dir.is_dir():
                asr_dir = self.settings.asr_fallback_dir
            self.asr_engine = LocalWhisperEngine(asr_dir, device=self.device_override)
            self.asr_engine.warmup()
        except Exception as exc:
            errs.append(f"asr:{type(exc).__name__}:{exc}")

        try:
            kokoro_default = (
                self.settings.default_tts_voice
                if self.settings.default_tts_voice.startswith(("am_", "bm_", "af_", "bf_"))
                else "am_michael"
            )
            self.kokoro_engine = KokoroTtsEngine(
                self.settings.tts_kokoro_model,
                self.settings.tts_kokoro_voices,
                default_voice=kokoro_default,
                intra_threads=self.settings.onnx_intra_threads,
                inter_threads=self.settings.onnx_inter_threads,
            )
            self.kokoro_engine.warmup()
        except Exception as exc:
            errs.append(f"kokoro:{type(exc).__name__}:{exc}")

        # Pre-warm Marathi Bol Q8 TTS cleanly at startup so first user utterance never pays cold load penalty
        try:
            self._ensure_marathi_tts()
        except Exception as exc:
            errs.append(f"marathi_tts:{type(exc).__name__}")

        try:
            if self.settings.tts_piper_model.is_file():
                self.piper_engine = PiperTtsEngine(self.settings.tts_piper_model)
                self.piper_engine.warmup()
        except Exception as exc:
            errs.append(f"piper:{type(exc).__name__}")

        if self.asr_engine is not None and (self.kokoro_engine is not None or self.piper_engine is not None):
            self.state = "VOICE_READY"
            self.error_detail = "; ".join(errs) if errs else None
        elif self.asr_engine is not None or self.kokoro_engine is not None or self.piper_engine is not None:
            self.state = "VOICE_PARTIAL"
            self.error_detail = "; ".join(errs)
        else:
            self.state = "MODEL_UNAVAILABLE"
            self.error_detail = "; ".join(errs)

    def register_cancel(self, req_id: str | None) -> tuple[str, threading.Event]:
        rid = (req_id or f"vreq_{uuid.uuid4().hex[:10]}")[:64]
        ev = threading.Event()
        with self._state_lock:
            self._cancels[rid] = ev
        return rid, ev

    def finish_cancel(self, req_id: str) -> None:
        with self._state_lock:
            self._cancels.pop(req_id, None)

    def trigger_cancel(self, req_id: str | None = None) -> dict[str, Any]:
        cancelled = 0
        with self._state_lock:
            if req_id:
                ev = self._cancels.get(req_id)
                if ev is not None:
                    ev.set()
                    cancelled = 1
            else:
                for ev in self._cancels.values():
                    ev.set()
                    cancelled += 1
        return {"cancelled_count": cancelled, "request_id": req_id}

    def _asr_identity(self, eng: LocalWhisperEngine | None, req_lang: str = "en", det_lang: str | None = None) -> dict[str, Any]:
        if eng is None:
            return {
                "requested_language": req_lang,
                "detected_language": det_lang or req_lang,
                "selected_model_id": None,
                "model_revision": None,
                "artifact_hash": None,
                "device": None,
                "precision": None,
                "qualification_status": "UNAVAILABLE",
                "fallback_status": "TYPED_FALLBACK_REQUIRED",
                "worker_ready": False,
            }
        lg = (det_lang or req_lang or "en").lower()[:2]
        qual = "QUALIFIED_RESEARCH" if lg == "en" and "turbo" in eng.model_label.lower() else "RESTRICTED_EXPERIMENTAL_TYPED_FALLBACK"
        fb = "TYPED_FALLBACK_AVAILABLE" if lg == "en" else "EXPERIMENTAL_DISABLED_BY_DEFAULT_TYPED_FALLBACK"
        return {
            "requested_language": req_lang,
            "detected_language": det_lang or req_lang,
            "selected_model_id": eng.model_label,
            "model_revision": getattr(eng, "model_revision", "local"),
            "artifact_hash": getattr(eng, "artifact_hash", "unknown"),
            "device": eng.device_str,
            "precision": getattr(eng, "precision", "float32"),
            "qualification_status": qual,
            "fallback_status": fb,
            "worker_ready": self.state in ("VOICE_READY", "VOICE_PARTIAL"),
        }

    def health(self) -> dict[str, Any]:
        ident = self._asr_identity(self.asr_engine, req_lang="en", det_lang="en")
        return {
            "status": self.state,
            "candidate_id": self.settings.candidate_id,
            "offline_only": self.settings.offline_only,
            "uptime_seconds": round(time.monotonic() - self.start_time, 2),
            "active_requests": self.active_requests,
            "max_concurrency": self.max_concurrency,
            "asr_ready": self.asr_engine is not None,
            "asr_model": self.asr_engine.model_label if self.asr_engine else None,
            "asr_device": self.asr_engine.device_str if self.asr_engine else None,
            "asr_identity": ident,
            "tts_ready": (self.kokoro_engine is not None) or (self.piper_engine is not None),
            "tts_kokoro_ready": self.kokoro_engine is not None,
            "tts_piper_ready": self.piper_engine is not None,
            "tts_marathi_ready": self.marathi_tts_engine is not None,
            "tts_marathi_quantized_q8": self.settings.marathi_tts_use_quantized,
            "onnx_intra_threads": self.settings.onnx_intra_threads,
            "onnx_inter_threads": self.settings.onnx_inter_threads,
            "vad_ready": self.vad_silero is not None,
            "error": self.error_detail,
        }

    def capabilities(self) -> dict[str, Any]:
        multi_asr_avail = (self.asr_engine is not None and "turbo" in self.asr_engine.model_label.lower()) or (self.settings.asr_model_dir.parent / "whisper-small").is_dir()
        mr_onnx = "model_q8.onnx" if self.settings.marathi_tts_use_quantized else "model.onnx"
        mr_tts_avail = (ROOT / "artifacts" / "multilingual_v7_1" / "models" / "tts" / "bol_tts_marathi_onnx" / "onnx" / mr_onnx).is_file()
        return {
            "candidate_id": self.settings.candidate_id,
            "offline_only": True,
            "asr_models": [self.asr_engine.model_label] if self.asr_engine else [],
            "asr_identity": self._asr_identity(self.asr_engine, req_lang="en", det_lang="en"),
            "asr_supported_languages": ["en"],
            "asr_experimental_languages": ["hi", "mr"] if multi_asr_avail else [],
            "experimental_indic_asr_enabled": self.settings.experimental_indic_asr_enabled,
            "multilingual_interface_prepared": ["hi", "mr"],
            "multilingual_qualified": False,
            "marathi_tts_quantized_q8": self.settings.marathi_tts_use_quantized,
            "tts_engines": [
                name
                for name, ready in (
                    ("kokoro", self.kokoro_engine is not None),
                    ("piper", self.piper_engine is not None),
                    ("bol_tts_marathi", mr_tts_avail),
                )
                if ready
            ],
            "tts_voices": (
                ["am_michael", "bm_george", "af_heart", "bf_emma", "am_adam", "hm_omega", "hm_psi", "hf_alpha", "hf_beta"]
                if self.kokoro_engine else ["en_US-ryan-medium"]
            ) + (["mm_vivek", "mf_asha", "mf_mukta", "mm_dnyanesh"] if mr_tts_avail else []),
            "voice_licenses": {
                "am_michael": "Apache-2.0 (Kokoro-82M)",
                "bm_george": "Apache-2.0 (Kokoro-82M)",
                "af_heart": "Apache-2.0 (Kokoro-82M)",
                "bf_emma": "Apache-2.0 (Kokoro-82M)",
                "hm_omega": "Apache-2.0 (Kokoro-82M Hindi)",
                "hm_psi": "Apache-2.0 (Kokoro-82M Hindi)",
                "hf_alpha": "Apache-2.0 (Kokoro-82M Hindi)",
                "hf_beta": "Apache-2.0 (Kokoro-82M Hindi)",
                "mm_vivek": "Apache-2.0 (bol-tts-marathi-onnx; Rasa/IndicVoices-R/IndicTTS_Marathi)",
                "mf_asha": "Apache-2.0 (bol-tts-marathi-onnx; Rasa/IndicVoices-R/IndicTTS_Marathi)",
                "en_US-ryan-medium": "Research-Only / Non-Commercial (Lessac lineage)",
                "en_GB-alan-medium": "Non-Commercial / Restricted (Mycroft Mimic3 apope_low)",
            },
            "timeline_version": "1.0.0",
            "alignment_modes": {
                "kokoro": "MODEL_DERIVED_DURATION (legacy status MEASURED_EXACT; onnx duration tensor)",
                "bol_tts_marathi": "MODEL_DERIVED_DURATION (onnx pred_dur tensor, BOS/EOS stripped)",
                "piper": "ALIGNED_APPROXIMATE (eSpeak-NG IPA + acoustic RMS DP)",
            },
            "speech_rate_range": [self.settings.min_speech_rate, self.settings.max_speech_rate],
            "max_audio_bytes": self.settings.max_audio_bytes,
            "max_audio_seconds": self.settings.max_audio_seconds,
            "allowed_content_types": ["audio/wav", "audio/webm", "audio/ogg", "audio/flac"],
        }

    def transcribe(self, data: dict[str, Any]) -> dict[str, Any]:
        if self.asr_engine is None:
            raise RuntimeError(self.error_detail or "ASR engine unavailable")

        req_id, cancel_ev = self.register_cancel(data.get("request_id"))
        try:
            b64 = data.get("audio_base64")
            if not isinstance(b64, str) or not b64:
                raise AudioValidationError("MISSING_AUDIO", "audio_base64 field is required.")
            try:
                raw_bytes = base64.b64decode(b64, validate=True)
            except Exception as exc:
                raise AudioValidationError("INVALID_BASE64", "Invalid base64 audio encoding.") from exc

            content_type = str(data.get("content_type") or "audio/wav")
            language = str(data.get("language") or "en")[:8]
            allow_experimental = bool(data.get("allow_experimental", False))
            use_prompt = bool(data.get("use_medical_prompt", True))

            use_lang = language.lower()
            if use_lang in ("hi", "mr", "hi-en", "mr-en", "mixed") and not (allow_experimental or self.settings.experimental_indic_asr_enabled):
                raise AudioValidationError(
                    "VOICE_LANGUAGE_RESTRICTED",
                    "Hindi and Marathi voice recognition exceed the 20% WER threshold and are disabled by default; please use typed input or enable experimental mode explicitly.",
                )

            decoded = decode_validated_audio(
                raw_bytes,
                content_type=content_type,
                max_bytes=self.settings.max_audio_bytes,
                min_seconds=self.settings.min_audio_seconds,
                max_seconds=self.settings.max_audio_seconds,
            )
            prep = preprocess_audio(decoded.samples, decoded.sample_rate, target_sample_rate=self.settings.target_sample_rate)

            vad_res = None
            if self.vad_silero is not None:
                vad_res = self.vad_silero.detect(prep.samples_16k, 16000)
            elif self.vad_webrtc is not None:
                vad_res = self.vad_webrtc.detect(prep.samples_16k, 16000)

            if vad_res is not None and not vad_res.has_speech:
                return {
                    "request_id": req_id,
                    "has_speech": False,
                    "transcript": "",
                    "raw_transcript": "",
                    "segments": [],
                    "language": language,
                    "confidence_signal": 0.0,
                    "low_confidence": True,
                    "confidence_note": "No speech detected by local VAD; please record again.",
                    "model_id": self.asr_engine.model_label,
                    "device": self.asr_engine.device_str,
                    "latency_ms": 0.0,
                    "audio_duration_sec": round(decoded.duration_seconds, 3),
                    "real_time_factor": 0.0,
                    "vad": {
                        "engine": vad_res.engine,
                        "has_speech": False,
                        "speech_ratio": vad_res.speech_ratio,
                        "speech_duration_sec": vad_res.speech_duration_sec,
                    },
                    "preprocessing_warnings": list(prep.warnings),
                }

            prompt = SYMPTOM_BIAS_PROMPT if (use_prompt and language.lower().startswith("en")) else None
            use_lang = language.lower()
            active_asr = self.asr_engine
            # Section 13: 'auto' NEVER silently activates unqualified Hindi/Marathi voice unless explicitly allowed
            if use_lang == "auto" and not (allow_experimental or self.settings.experimental_indic_asr_enabled):
                asr_lang_arg: str | None = "en"
            elif use_lang in ("hi", "mr", "auto", "hi-en", "mr-en", "mixed"):
                multi = self._ensure_multilingual_asr()
                if multi is not None:
                    active_asr = multi
                asr_lang_arg = None if use_lang in ("auto", "hi-en", "mr-en", "mixed") else use_lang[:2]
            else:
                asr_lang_arg = use_lang[:2] or "en"
            with self._asr_lock:
                try:
                    asr_res = active_asr.transcribe_array(
                        prep.samples_16k,
                        sample_rate=16000,
                        language=asr_lang_arg or "en",
                        bias_prompt=prompt,
                        cancel_event=cancel_ev,
                    )
                except RuntimeError as exc:
                    if "out of memory" in str(exc).lower() and self.asr_engine.device_str.startswith("cuda"):
                        # Fail gracefully to CPU float32 inference on CUDA OOM
                        cpu_eng = LocalWhisperEngine(self.asr_engine.model_dir, device="cpu", model_label=self.asr_engine.model_label)
                        asr_res = cpu_eng.transcribe_array(
                            prep.samples_16k,
                            sample_rate=16000,
                            language=language,
                            bias_prompt=prompt,
                            cancel_event=cancel_ev,
                        )
                    else:
                        raise

            return {
                "request_id": req_id,
                "has_speech": asr_res.has_speech,
                "transcript": asr_res.text,
                "raw_transcript": asr_res.raw_text,
                "segments": [{"start_sec": s.start_sec, "end_sec": s.end_sec, "text": s.text} for s in asr_res.segments],
                "language": asr_res.language,
                "confidence_signal": asr_res.confidence_signal,
                "low_confidence": asr_res.low_confidence,
                "confidence_note": asr_res.confidence_note,
                "model_id": asr_res.model_id,
                "device": asr_res.device,
                "asr_identity": self._asr_identity(active_asr, req_lang=language, det_lang=asr_res.language),
                "latency_ms": asr_res.latency_ms,
                "audio_duration_sec": round(decoded.duration_seconds, 3),
                "real_time_factor": asr_res.real_time_factor,
                "vad": {
                    "engine": vad_res.engine if vad_res else "energy",
                    "has_speech": vad_res.has_speech if vad_res else asr_res.has_speech,
                    "speech_ratio": vad_res.speech_ratio if vad_res else 1.0,
                    "speech_duration_sec": vad_res.speech_duration_sec if vad_res else asr_res.audio_duration_sec,
                },
                "preprocessing_warnings": list(prep.warnings),
            }
        finally:
            self.finish_cancel(req_id)

    def synthesize(self, data: dict[str, Any]) -> dict[str, Any]:
        req_id, cancel_ev = self.register_cancel(data.get("request_id"))
        try:
            text = str(data.get("text") or "").strip()
            voice_id = data.get("voice_id")
            raw_engine = data.get("engine")
            req_lang = str(data.get("language") or "").strip().lower()
            speed = float(data.get("speed") or self.settings.default_speech_rate)
            # Explicit language-first routing so Marathi/Hindi never silently fall back to English Kokoro
            use_marathi = req_lang.startswith("mr") or (isinstance(voice_id, str) and voice_id.startswith(("mm_", "mf_")))
            use_hindi = (not use_marathi) and (req_lang.startswith("hi") or (isinstance(voice_id, str) and voice_id.startswith(("hm_", "hf_"))))
            declared_lang = "mr" if use_marathi else ("hi" if use_hindi else "en")
            if use_marathi:
                mr_eng = self._ensure_marathi_tts()
                if mr_eng is None:
                    raise RuntimeError("Marathi Bol TTS model not found locally.")
                mr_voice = voice_id if isinstance(voice_id, str) and voice_id.startswith(("mm_", "mf_")) else "mm_vivek"
                with self._tts_lock:
                    res = mr_eng.synthesize(text=text, voice_id=mr_voice, speed=speed, cancel_event=cancel_ev, session_id=data.get("session_id"))
            elif use_hindi:
                if self.kokoro_engine is None:
                    raise RuntimeError("Hindi Kokoro TTS model not available locally.")
                hi_voice = voice_id if isinstance(voice_id, str) and voice_id.startswith(("hm_", "hf_")) else "hm_omega"
                from voice.multilingual.tts.hindi_piper_or_kokoro import synthesize_hindi_with_kokoro
                with self._tts_lock:
                    res = synthesize_hindi_with_kokoro(self.kokoro_engine, text=text, voice_id=hi_voice, speed=speed, cancel_event=cancel_ev, session_id=data.get("session_id"))
            else:
                if raw_engine:
                    engine_pref = str(raw_engine).lower()
                elif isinstance(voice_id, str) and voice_id.startswith(("am_", "bm_", "af_", "bf_")):
                    engine_pref = "kokoro"
                elif isinstance(voice_id, str) and voice_id.startswith(("en_", "en-")):
                    engine_pref = "piper"
                else:
                    engine_pref = str(self.settings.default_tts_engine).lower()

                engine_obj: KokoroTtsEngine | PiperTtsEngine | None = None
                if engine_pref == "piper" and self.piper_engine is not None:
                    engine_obj = self.piper_engine
                elif self.kokoro_engine is not None:
                    engine_obj = self.kokoro_engine
                elif self.piper_engine is not None:
                    engine_obj = self.piper_engine

                if engine_obj is None:
                    raise RuntimeError(self.error_detail or "TTS engine unavailable")

                with self._tts_lock:
                    res = engine_obj.synthesize(
                        text=text,
                        voice_id=voice_id,
                        speed=speed,
                        cancel_event=cancel_ev,
                        session_id=data.get("session_id"),
                    )

            return {
                "request_id": req_id,
                "utterance_id": res.utterance_id,
                "audio_base64": base64.b64encode(res.wav_bytes).decode("ascii"),
                "content_type": "audio/wav",
                "sample_rate": res.sample_rate,
                "duration_seconds": res.duration_seconds,
                "latency_ms": res.latency_ms,
                "time_to_first_audio_ms": res.time_to_first_audio_ms,
                "first_playable_audio_ms": res.first_playable_audio_ms,
                "engine": res.engine,
                "language": declared_lang,
                "voice_id": res.voice_id,
                "voice_license": res.voice_license,
                "speech_rate": res.speech_rate,
                "original_text": res.original_text,
                "normalized_text": res.normalized_text,
                "sentence_timings": [
                    {"index": st.index, "text": st.text, "start_sec": st.start_sec, "end_sec": st.end_sec}
                    for st in res.sentence_timings
                ],
                "envelope_50ms": list(res.envelope_50ms),
                "speech_timeline": res.speech_timeline,
            }
        finally:
            self.finish_cancel(req_id)


def make_handler(runtime: VoiceWorkerRuntime, auth_token: str, server_ref: list[ThreadingHTTPServer]) -> type[BaseHTTPRequestHandler]:
    class _Handler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:
            # Audio & patient text must NEVER appear in logs
            return

        def _send_json(self, code: int, payload: dict[str, Any]) -> None:
            raw = json.dumps(payload).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def _check_auth(self) -> bool:
            tok = self.headers.get("X-Worker-Token") or ""
            if not hmac.compare_digest(tok, auth_token):
                self._send_json(401, {"error_code": "UNAUTHORIZED_VOICE_WORKER"})
                return False
            return True

        def do_GET(self) -> None:
            if not self._check_auth():
                return
            if self.path == "/health":
                self._send_json(200, runtime.health())
                return
            if self.path == "/capabilities":
                self._send_json(200, runtime.capabilities())
                return
            self._send_json(404, {"error_code": "NOT_FOUND"})

        def do_POST(self) -> None:
            if not self._check_auth():
                return
            try:
                cl = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                self._send_json(400, {"error_code": "INVALID_CONTENT_LENGTH"})
                return
            if cl <= 0 or cl > MAX_WORKER_BODY_BYTES:
                self._send_json(413, {"error_code": "PAYLOAD_TOO_LARGE"})
                return

            try:
                data = json.loads(self.rfile.read(cl).decode("utf-8"))
            except Exception:
                self._send_json(400, {"error_code": "INVALID_JSON"})
                return

            if self.path == "/shutdown":
                self._send_json(200, {"status": "SHUTTING_DOWN"})
                threading.Thread(target=server_ref[0].shutdown, daemon=True).start()
                return

            if self.path == "/cancel":
                self._send_json(200, runtime.trigger_cancel(data.get("request_id")))
                return

            if not runtime.semaphore.acquire(blocking=False):
                self._send_json(429, {"error_code": "VOICE_QUEUE_FULL", "message": "Voice worker queue at bounded capacity."})
                return

            with runtime._state_lock:
                runtime.active_requests += 1
            try:
                if self.path == "/transcribe":
                    self._send_json(200, runtime.transcribe(data))
                elif self.path == "/synthesize":
                    self._send_json(200, runtime.synthesize(data))
                else:
                    self._send_json(404, {"error_code": "UNKNOWN_ENDPOINT"})
            except AudioValidationError as exc:
                self._send_json(422, {"error_code": exc.code, "message": exc.message})
            except (TranscriptionCancelledError, SynthesisCancelledError) as exc:
                self._send_json(409, {"error_code": "VOICE_CANCELLED", "message": str(exc)})
            except ValueError as exc:
                self._send_json(422, {"error_code": "VOICE_VALIDATION_ERROR", "message": str(exc)})
            except Exception as exc:
                self._send_json(500, {"error_code": "VOICE_INFERENCE_ERROR", "message": type(exc).__name__})
            finally:
                with runtime._state_lock:
                    runtime.active_requests = max(0, runtime.active_requests - 1)
                runtime.semaphore.release()

    return _Handler


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=0)
    parser.add_argument("--device", default=None)
    parser.add_argument("--ready-file", default=None)
    args = parser.parse_args()

    settings = load_voice_settings()
    token = os.environ.get("SYMPAKIN_VOICE_WORKER_TOKEN") or secrets.token_urlsafe(32)
    runtime = VoiceWorkerRuntime(settings=settings, device=args.device)
    srv_ref: list[ThreadingHTTPServer] = []
    handler = make_handler(runtime, token, srv_ref)
    server = ThreadingHTTPServer(("127.0.0.1", args.port), handler)
    srv_ref.append(server)
    actual_port = server.server_address[1]

    if args.ready_file:
        Path(args.ready_file).write_text(
            json.dumps({"port": actual_port, "health": runtime.health()}),
            encoding="utf-8",
        )
    print(f"[Voice-Worker] Listening on 127.0.0.1:{actual_port} state={runtime.state}", flush=True)
    try:
        server.serve_forever()
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
