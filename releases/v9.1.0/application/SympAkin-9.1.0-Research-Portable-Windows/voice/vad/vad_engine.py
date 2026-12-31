from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np


@dataclass(frozen=True)
class SpeechSegment:
    start_sec: float
    end_sec: float


@dataclass(frozen=True)
class VadResult:
    engine: str
    has_speech: bool
    speech_ratio: float
    speech_duration_sec: float
    total_duration_sec: float
    segments: tuple[SpeechSegment, ...]


class SileroOnnxVad:
    """Offline Silero VAD v5/v6 wrapper using pure ONNX Runtime (zero cloud/remote calls)."""

    def __init__(self, onnx_path: Path, threshold: float = 0.35, min_silence_ms: int = 450) -> None:
        if not onnx_path.is_file():
            raise FileNotFoundError(f"Silero ONNX model missing: {onnx_path}")
        import onnxruntime as ort

        self.onnx_path = onnx_path
        self.threshold = threshold
        self.min_silence_ms = min_silence_ms
        opts = ort.SessionOptions()
        opts.inter_op_num_threads = 1
        opts.intra_op_num_threads = 1
        self.session = ort.InferenceSession(str(onnx_path), sess_options=opts, providers=["CPUExecutionProvider"])

    def detect(self, samples_16k: np.ndarray, sample_rate: int = 16000) -> VadResult:
        if sample_rate != 16000:
            raise ValueError("SileroOnnxVad expects 16000 Hz audio.")
        x = np.asarray(samples_16k, dtype=np.float32)
        total_sec = float(x.shape[0]) / 16000.0
        win = 512
        context_size = 64
        state = np.zeros((2, 1, 128), dtype=np.float32)
        context = np.zeros((1, context_size), dtype=np.float32)
        sr_arr = np.array(16000, dtype=np.int64)

        probs: list[float] = []
        for idx in range(0, x.shape[0], win):
            chunk = x[idx : idx + win]
            if chunk.shape[0] < win:
                chunk = np.pad(chunk, (0, win - chunk.shape[0]))
            inp = np.concatenate([context, chunk.reshape(1, win)], axis=1)
            out, state = self.session.run(None, {"input": inp, "state": state, "sr": sr_arr})
            probs.append(float(out[0][0]))
            context = inp[:, -context_size:]

        return _segments_from_frame_flags(
            engine="silero_vad_onnx",
            flags=[p >= self.threshold for p in probs],
            frame_sec=win / 16000.0,
            total_sec=total_sec,
            min_silence_sec=self.min_silence_ms / 1000.0,
        )


class WebRtcVadDetector:
    """Offline WebRTC GMM VAD wrapper (aggressiveness=2)."""

    def __init__(self, aggressiveness: int = 2, min_silence_ms: int = 450) -> None:
        import webrtcvad

        self.vad = webrtcvad.Vad(aggressiveness)
        self.min_silence_ms = min_silence_ms

    def detect(self, samples_16k: np.ndarray, sample_rate: int = 16000) -> VadResult:
        if sample_rate != 16000:
            raise ValueError("WebRtcVadDetector expects 16000 Hz audio.")
        x = np.clip(np.asarray(samples_16k, dtype=np.float32), -1.0, 1.0)
        pcm = (x * 32767.0).astype(np.int16)
        frame_samples = 480  # 30 ms at 16 kHz
        flags: list[bool] = []
        for idx in range(0, pcm.shape[0], frame_samples):
            frame = pcm[idx : idx + frame_samples]
            if frame.shape[0] < frame_samples:
                frame = np.pad(frame, (0, frame_samples - frame.shape[0]))
            flags.append(bool(self.vad.is_speech(frame.tobytes(), 16000)))

        return _segments_from_frame_flags(
            engine="webrtcvad",
            flags=flags,
            frame_sec=frame_samples / 16000.0,
            total_sec=float(x.shape[0]) / 16000.0,
            min_silence_sec=self.min_silence_ms / 1000.0,
        )


def _segments_from_frame_flags(
    engine: str,
    flags: list[bool],
    frame_sec: float,
    total_sec: float,
    min_silence_sec: float,
) -> VadResult:
    min_gap_frames = max(1, int(round(min_silence_sec / frame_sec)))
    smoothed = list(flags)
    # Bridge brief natural pauses shorter than min_silence_sec so mid-sentence hesitations don't split/truncate
    i = 0
    while i < len(smoothed):
        if smoothed[i]:
            j = i + 1
            while j < len(smoothed) and not smoothed[j]:
                j += 1
            if j < len(smoothed) and (j - i - 1) <= min_gap_frames:
                for k in range(i + 1, j):
                    smoothed[k] = True
            i = j
        else:
            i += 1

    segments: list[SpeechSegment] = []
    in_seg = False
    seg_start = 0.0
    for idx, active in enumerate(smoothed):
        t = idx * frame_sec
        if active and not in_seg:
            in_seg = True
            seg_start = max(0.0, t - 0.1)
        elif not active and in_seg:
            in_seg = False
            segments.append(SpeechSegment(start_sec=round(seg_start, 3), end_sec=round(min(total_sec, t + 0.1), 3)))
    if in_seg:
        segments.append(SpeechSegment(start_sec=round(seg_start, 3), end_sec=round(total_sec, 3)))

    speech_dur = sum(max(0.0, s.end_sec - s.start_sec) for s in segments)
    ratio = (speech_dur / total_sec) if total_sec > 0 else 0.0
    return VadResult(
        engine=engine,
        has_speech=bool(segments) and speech_dur >= 0.1,
        speech_ratio=round(min(1.0, ratio), 4),
        speech_duration_sec=round(min(total_sec, speech_dur), 3),
        total_duration_sec=round(total_sec, 3),
        segments=tuple(segments),
    )
