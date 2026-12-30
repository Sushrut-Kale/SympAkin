from __future__ import annotations

from dataclasses import dataclass
from math import gcd

import numpy as np
from scipy.signal import butter, resample_poly, sosfilt


@dataclass(frozen=True)
class PreprocessedAudio:
    samples_16k: np.ndarray  # float32 mono 16 kHz in [-1, 1]
    sample_rate: int
    dc_offset_removed: float
    clipped_fraction: float
    rms_dbfs_before: float
    rms_dbfs_after: float
    gain_applied_db: float
    warnings: tuple[str, ...]


def _compute_rms_dbfs(x: np.ndarray) -> float:
    rms = float(np.sqrt(np.mean(np.square(x, dtype=np.float64)) + 1e-12))
    return float(20.0 * np.log10(max(rms, 1e-6)))


def preprocess_audio(
    samples: np.ndarray,
    sample_rate: int,
    target_sample_rate: int = 16000,
    enable_highpass: bool = True,
) -> PreprocessedAudio:
    """
    Conservative speech-preserving audio preprocessing:
    1. Measure raw clipping ratio.
    2. Remove DC offset.
    3. Optional gentle 70 Hz Butterworth high-pass filter (removes mic rumble/hum without touching vocal formants).
    4. Polyphase resample cleanly to 16 kHz mono.
    5. Conservative RMS gain normalization (target -20 dBFS, bounded <= +12 dB so quiet silence is never blown up).
    """
    x = np.asarray(samples, dtype=np.float32).copy()
    warnings: list[str] = []

    clipped_fraction = float(np.mean(np.abs(x) >= 0.99)) if x.size else 0.0
    if clipped_fraction > 0.005:
        warnings.append("CLIPPING_DETECTED")

    dc_offset = float(np.mean(x)) if x.size else 0.0
    x = x - dc_offset

    if sample_rate != target_sample_rate and x.size > 0:
        g = gcd(int(sample_rate), int(target_sample_rate))
        up = int(target_sample_rate) // g
        down = int(sample_rate) // g
        x = resample_poly(x, up, down).astype(np.float32)

    if enable_highpass and x.size > 64:
        sos = butter(2, 70.0, btype="highpass", fs=target_sample_rate, output="sos")
        x = sosfilt(sos, x).astype(np.float32)

    rms_before = _compute_rms_dbfs(x)
    gain_db = 0.0
    if rms_before < -50.0:
        warnings.append("VERY_LOW_SIGNAL_LEVEL")
    elif -50.0 <= rms_before < -20.0:
        gain_db = min(12.0, -20.0 - rms_before)
        lin = float(10.0 ** (gain_db / 20.0))
        x = x * lin

    peak = float(np.max(np.abs(x))) if x.size else 0.0
    if peak > 0.95:
        x = x * (0.95 / peak)

    rms_after = _compute_rms_dbfs(x)
    return PreprocessedAudio(
        samples_16k=np.clip(x, -1.0, 1.0).astype(np.float32),
        sample_rate=target_sample_rate,
        dc_offset_removed=round(dc_offset, 6),
        clipped_fraction=round(clipped_fraction, 6),
        rms_dbfs_before=round(rms_before, 2),
        rms_dbfs_after=round(rms_after, 2),
        gain_applied_db=round(gain_db, 2),
        warnings=tuple(warnings),
    )
