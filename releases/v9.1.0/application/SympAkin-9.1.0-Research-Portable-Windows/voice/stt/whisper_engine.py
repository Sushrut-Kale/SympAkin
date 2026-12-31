from __future__ import annotations

import os
import re
import sys
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

# Enforce strict offline & WDAC-safe HuggingFace execution before importing transformers
os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"
os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
os.environ["DO_NOT_TRACK"] = "1"
os.environ["TOKENIZERS_PARALLELISM"] = "false"
os.environ["USE_HUB_KERNELS"] = "NO"

try:
    import importlib
    importlib.import_module("regex")
except ImportError as _exc:
    if "_regex" in str(_exc) or "Application Control" in str(_exc):
        sys.modules["regex"] = re


def _disable_hub_kernels() -> None:
    from transformers.utils import import_utils
    import_utils.is_kernels_available = lambda *args, **kwargs: False
    try:
        import transformers.modeling_utils as mu
        mu.is_kernels_available = lambda *args, **kwargs: False
        from transformers.integrations import hub_kernels as hk
        hk.is_kernels_available = lambda *args, **kwargs: False
        hk.kernelize = lambda model, *args, **kwargs: model
    except Exception:
        pass


@dataclass(frozen=True)
class TranscriptSegment:
    start_sec: float
    end_sec: float
    text: str


@dataclass(frozen=True)
class TranscriptionResult:
    text: str
    raw_text: str
    segments: tuple[TranscriptSegment, ...]
    language: str
    confidence_signal: float
    low_confidence: bool
    confidence_note: str
    model_id: str
    device: str
    latency_ms: float
    audio_duration_sec: float
    real_time_factor: float
    has_speech: bool


class TranscriptionCancelledError(RuntimeError):
    """Raised when an active ASR transcription is cancelled."""


class LocalWhisperEngine:
    """
    Strictly offline Safetensors Whisper / Distil-Whisper inference engine.
    Supports CUDA float16 on RTX 5050 with automatic CPU float32 fallback.
    """

    def __init__(
        self,
        model_dir: Path,
        device: str | None = None,
        model_label: str | None = None,
    ) -> None:
        if not model_dir.is_dir():
            raise FileNotFoundError(f"Local ASR model directory not found: {model_dir}")
        import torch
        from transformers import AutoModelForSpeechSeq2Seq, AutoProcessor
        _disable_hub_kernels()

        self.model_dir = model_dir
        raw_name = model_dir.name
        if model_label:
            self.model_label = model_label
        elif raw_name == "whisper-large-v3-turbo":
            self.model_label = "openai/whisper-large-v3-turbo"
        else:
            self.model_label = raw_name
        self.device_str = device or ("cuda" if torch.cuda.is_available() else "cpu")
        self.torch_dtype = torch.float16 if self.device_str.startswith("cuda") else torch.float32
        self.precision = "float16" if self.device_str.startswith("cuda") else "float32"
        self.model_revision = self._read_model_revision(model_dir)
        self.artifact_hash = self._compute_weight_sha256(model_dir)

        self.processor = AutoProcessor.from_pretrained(
            str(model_dir),
            local_files_only=True,
            trust_remote_code=False,
        )
        self.model = AutoModelForSpeechSeq2Seq.from_pretrained(
            str(model_dir),
            dtype=self.torch_dtype,
            low_cpu_mem_usage=True,
            local_files_only=True,
            trust_remote_code=False,
        ).to(self.device_str)
        self.model.eval()

    @staticmethod
    def _read_model_revision(model_dir: Path) -> str:
        # Read local snapshot metadata or config hash without any network calls
        refs_main = model_dir / "refs" / "main"
        if refs_main.is_file():
            return refs_main.read_text(encoding="utf-8", errors="replace").strip()[:40]
        cfg = model_dir / "config.json"
        if cfg.is_file():
            import hashlib
            return f"local-cfg-{hashlib.sha256(cfg.read_bytes()).hexdigest()[:12]}"
        return "local-unversioned"

    @staticmethod
    def _compute_weight_sha256(model_dir: Path) -> str:
        import hashlib
        for fname in ("model.safetensors", "pytorch_model.bin"):
            wp = model_dir / fname
            if wp.is_file():
                h = hashlib.sha256()
                with wp.open("rb") as fh:
                    for chunk in iter(lambda: fh.read(4 * 1024 * 1024), b""):
                        h.update(chunk)
                return h.hexdigest()
        return "unknown"

    def warmup(self) -> float:
        t0 = time.perf_counter()
        silence = np.zeros(16000, dtype=np.float32)
        self.transcribe_array(silence, sample_rate=16000, skip_vad_guard=True)
        return round((time.perf_counter() - t0) * 1000.0, 2)

    def transcribe_array(
        self,
        samples_16k: np.ndarray,
        sample_rate: int = 16000,
        language: str = "en",
        bias_prompt: str | None = None,
        cancel_event: threading.Event | None = None,
        skip_vad_guard: bool = False,
        include_timestamps: bool | None = None,
    ) -> TranscriptionResult:
        import torch

        if cancel_event is not None and cancel_event.is_set():
            raise TranscriptionCancelledError("Transcription cancelled before inference.")

        x = np.asarray(samples_16k, dtype=np.float32)
        dur = float(x.shape[0]) / float(sample_rate) if sample_rate > 0 else 0.0

        # Avoid hallucinating spurious text on near-zero energy signals
        rms = float(np.sqrt(np.mean(np.square(x, dtype=np.float64)) + 1e-12)) if x.size else 0.0
        if not skip_vad_guard and (x.size == 0 or rms < 1e-4):
            return TranscriptionResult(
                text="",
                raw_text="",
                segments=(),
                language=language,
                confidence_signal=0.0,
                low_confidence=True,
                confidence_note="Silent or near-zero energy audio; raw ASR confidence is not medical certainty.",
                model_id=self.model_label,
                device=self.device_str,
                latency_ms=0.0,
                audio_duration_sec=round(dur, 3),
                real_time_factor=0.0,
                has_speech=False,
            )

        t0 = time.perf_counter()
        inputs = self.processor(x, sampling_rate=sample_rate, return_tensors="pt")
        input_features = inputs.input_features.to(self.device_str, dtype=self.torch_dtype)
        attn_mask = inputs.get("attention_mask")
        if attn_mask is not None:
            attn_mask = attn_mask.to(self.device_str)

        # Short utterances (<=28s) run fast single-pass GPU greedy decoding without generate_with_fallback overhead;
        # longer clips (>28s) enable timestamped long-form decoding.
        use_timestamps = bool(dur > 28.0) if include_timestamps is None else include_timestamps
        gen_kwargs: dict[str, Any] = {
            "max_new_tokens": 128 if not use_timestamps else 256,
            "num_beams": 1,
            "do_sample": False,
        }
        if use_timestamps:
            gen_kwargs["return_dict_in_generate"] = True
            gen_kwargs["output_scores"] = True
            gen_kwargs["return_timestamps"] = True

        # Multilingual models accept explicit language tag; *.en models reject language kwarg
        if not self.model_label.endswith(".en"):
            gen_kwargs["language"] = language
            gen_kwargs["task"] = "transcribe"

        if bias_prompt and hasattr(self.processor, "get_prompt_ids"):
            try:
                p_ids = self.processor.get_prompt_ids(bias_prompt, return_tensors="pt").to(self.device_str)
                # Keep prompt length bounded cleanly
                if p_ids.numel() <= 64:
                    gen_kwargs["prompt_ids"] = p_ids.squeeze(0)
            except Exception:
                pass

        if cancel_event is not None and cancel_event.is_set():
            raise TranscriptionCancelledError("Transcription cancelled before decode.")

        with torch.inference_mode():
            if attn_mask is not None:
                out = self.model.generate(input_features, attention_mask=attn_mask, **gen_kwargs)
            else:
                out = self.model.generate(input_features, **gen_kwargs)

        if cancel_event is not None and cancel_event.is_set():
            raise TranscriptionCancelledError("Transcription cancelled during decode.")

        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        if isinstance(out, torch.Tensor):
            seq = out
            out_scores = None
            out_segments = None
        else:
            seq = out["sequences"] if isinstance(out, dict) else out.sequences
            out_scores = out.get("scores") if isinstance(out, dict) else getattr(out, "scores", None)
            out_segments = out.get("segments") if isinstance(out, dict) else getattr(out, "segments", None)

        # Estimate acoustic confidence signal (explicitly NOT clinical certainty)
        conf = 0.86 if rms >= 0.01 else (0.72 if rms >= 0.004 else 0.50)
        if out_scores:
            try:
                trans_scores = self.model.compute_transition_scores(seq, out_scores, normalize_logits=True)
                vals = trans_scores[0]
                finite = vals[torch.isfinite(vals)]
                if finite.numel() > 0:
                    conf = float(torch.exp(finite.mean()).clamp(0.0, 1.0).item())
            except Exception:
                pass

        decoded = self.processor.batch_decode(seq, skip_special_tokens=True, decode_with_timestamps=False)
        raw_text = (decoded[0] if decoded else "").strip()

        # Extract timestamp chunks when available cleanly
        segments: list[TranscriptSegment] = []
        if out_segments and isinstance(out_segments, list) and len(out_segments) > 0:
            first_item = out_segments[0]
            if isinstance(first_item, list):
                for seg in first_item:
                    if isinstance(seg, dict):
                        st = float(seg.get("start") or 0.0)
                        en = float(seg.get("end") or dur)
                        toks = seg.get("tokens")
                        txt = self.processor.tokenizer.decode(toks, skip_special_tokens=True).strip() if toks is not None else ""
                        if txt:
                            segments.append(TranscriptSegment(start_sec=round(st, 3), end_sec=round(en, 3), text=txt))
        if not segments and use_timestamps:
            try:
                ts_decoded = self.processor.batch_decode(seq, skip_special_tokens=True, output_offsets=True)
                if ts_decoded and isinstance(ts_decoded[0], dict) and ts_decoded[0].get("offsets"):
                    for off in ts_decoded[0]["offsets"]:
                        ts = off.get("timestamp", (0.0, dur))
                        st = float(ts[0] if ts[0] is not None else 0.0)
                        en = float(ts[1] if len(ts) > 1 and ts[1] is not None else dur)
                        txt = str(off.get("text") or "").strip()
                        if txt:
                            segments.append(TranscriptSegment(start_sec=round(st, 3), end_sec=round(en, 3), text=txt))
            except Exception:
                pass
        if not segments and raw_text:
            segments.append(TranscriptSegment(start_sec=0.0, end_sec=round(dur, 3), text=raw_text))

        rtf = (latency_ms / 1000.0) / max(dur, 0.05)
        return TranscriptionResult(
            text=raw_text,
            raw_text=raw_text,
            segments=tuple(segments),
            language=language,
            confidence_signal=round(conf, 4),
            low_confidence=bool(conf < 0.62 or not raw_text),
            confidence_note="Raw ASR acoustic confidence only — not medical certainty; patient review required.",
            model_id=self.model_label,
            device=self.device_str,
            latency_ms=latency_ms,
            audio_duration_sec=round(dur, 3),
            real_time_factor=round(rtf, 4),
            has_speech=bool(raw_text),
        )
