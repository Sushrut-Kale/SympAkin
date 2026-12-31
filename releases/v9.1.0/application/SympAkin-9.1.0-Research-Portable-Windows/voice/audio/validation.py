from __future__ import annotations

import io
import os
import tempfile
import wave
from dataclasses import dataclass
from pathlib import Path

import numpy as np

ALLOWED_AUDIO_CONTENT_TYPES: frozenset[str] = frozenset({
    "audio/wav",
    "audio/wave",
    "audio/x-wav",
    "audio/vnd.wave",
    "audio/webm",
    "audio/webm;codecs=opus",
    "audio/ogg",
    "audio/ogg;codecs=opus",
    "audio/flac",
})


class AudioValidationError(ValueError):
    """Structured rejection error for invalid, oversized, or corrupted patient audio."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass(frozen=True)
class DecodedAudio:
    samples: np.ndarray  # float32 mono or original channels reshaped (-1, channels) -> normalized mono float32 in [-1, 1]
    sample_rate: int
    original_channels: int
    duration_seconds: float
    container_format: str


def validate_audio_signature(raw_bytes: bytes, content_type: str | None = None, max_bytes: int = 10 * 1024 * 1024) -> str:
    """Validate audio payload size, header magic bytes, and allowed MIME family without trusting filenames."""
    if not raw_bytes:
        raise AudioValidationError("EMPTY_AUDIO", "Audio payload is empty.")
    if len(raw_bytes) > max_bytes:
        raise AudioValidationError("AUDIO_TOO_LARGE", f"Audio payload exceeds maximum allowed {max_bytes} bytes.")

    ct_clean = (content_type or "").strip().lower()
    if ct_clean and ct_clean not in ALLOWED_AUDIO_CONTENT_TYPES and ct_clean != "application/octet-stream":
        base_ct = ct_clean.split(";")[0].strip()
        if base_ct not in ALLOWED_AUDIO_CONTENT_TYPES:
            raise AudioValidationError("UNSUPPORTED_CONTENT_TYPE", f"Unsupported audio MIME type: {ct_clean}")

    if len(raw_bytes) >= 12 and raw_bytes[:4] == b"RIFF" and raw_bytes[8:12] == b"WAVE":
        return "wav"
    if len(raw_bytes) >= 4 and raw_bytes[:4] == b"\x1a\x45\xdf\xa3":
        return "webm"
    if len(raw_bytes) >= 4 and raw_bytes[:4] == b"OggS":
        return "ogg"
    if len(raw_bytes) >= 4 and raw_bytes[:4] == b"fLaC":
        return "flac"

    raise AudioValidationError("INVALID_AUDIO_SIGNATURE", "Audio payload failed container header signature validation.")


def _decode_wav_stdlib(raw_bytes: bytes) -> DecodedAudio:
    try:
        with wave.open(io.BytesIO(raw_bytes), "rb") as wf:
            n_channels = wf.getnchannels()
            sampwidth = wf.getsampwidth()
            sr = wf.getframerate()
            n_frames = wf.getnframes()
            if n_channels < 1 or n_channels > 2 or sr < 8000 or sr > 192000:
                raise AudioValidationError("UNSUPPORTED_AUDIO_PARAMS", f"Unsupported WAV channels={n_channels}, sample_rate={sr}.")
            pcm_bytes = wf.readframes(n_frames)
    except AudioValidationError:
        raise
    except Exception as exc:
        raise AudioValidationError("CORRUPTED_WAV", f"Failed to parse WAV headers: {type(exc).__name__}") from exc

    if sampwidth == 2:
        arr = np.frombuffer(pcm_bytes, dtype=np.int16).astype(np.float32) / 32768.0
    elif sampwidth == 4:
        arr = np.frombuffer(pcm_bytes, dtype=np.int32).astype(np.float32) / 2147483648.0
    elif sampwidth == 1:
        arr = (np.frombuffer(pcm_bytes, dtype=np.uint8).astype(np.float32) - 128.0) / 128.0
    else:
        raise AudioValidationError("UNSUPPORTED_SAMPLE_WIDTH", f"Unsupported PCM sample width: {sampwidth} bytes.")

    if arr.size == 0:
        raise AudioValidationError("EMPTY_AUDIO_FRAMES", "WAV container contains zero audio samples.")
    if n_channels == 2:
        usable = (arr.size // 2) * 2
        arr = arr[:usable].reshape(-1, 2).mean(axis=1)

    dur = float(arr.shape[0]) / float(sr)
    return DecodedAudio(samples=arr, sample_rate=sr, original_channels=n_channels, duration_seconds=dur, container_format="wav")


def decode_validated_audio(
    raw_bytes: bytes,
    content_type: str | None = None,
    max_bytes: int = 10 * 1024 * 1024,
    min_seconds: float = 0.15,
    max_seconds: float = 60.0,
) -> DecodedAudio:
    """Strictly validate and decode WAV/PCM, FLAC, WebM, or Ogg audio into float32 mono PCM."""
    container = validate_audio_signature(raw_bytes, content_type=content_type, max_bytes=max_bytes)

    decoded: DecodedAudio | None = None
    if container == "wav":
        try:
            decoded = _decode_wav_stdlib(raw_bytes)
        except AudioValidationError:
            # Try soundfile for IEEE float32 WAV cleanly before failing
            try:
                import soundfile as sf

                arr, sr = sf.read(io.BytesIO(raw_bytes), dtype="float32", always_2d=True)
                ch = arr.shape[1]
                if ch > 2 or sr < 8000 or sr > 192000:
                    raise AudioValidationError("UNSUPPORTED_AUDIO_PARAMS", f"Unsupported channels={ch}, sample_rate={sr}.")
                mono = arr.mean(axis=1) if ch > 1 else arr[:, 0]
                decoded = DecodedAudio(
                    samples=mono.astype(np.float32),
                    sample_rate=int(sr),
                    original_channels=int(ch),
                    duration_seconds=float(mono.shape[0]) / float(sr),
                    container_format="wav",
                )
            except AudioValidationError:
                raise
            except Exception as exc:
                raise AudioValidationError("CORRUPTED_WAV", f"Malformed WAV data: {type(exc).__name__}") from exc
    else:
        # WebM/Ogg/FLAC via PyAV using secure temp file (always cleaned on exit or error)
        tmp_path: Path | None = None
        try:
            import av

            fd, tmp_str = tempfile.mkstemp(prefix="sympakin_aud_", suffix=f".{container}")
            os.close(fd)
            tmp_path = Path(tmp_str)
            tmp_path.write_bytes(raw_bytes)

            with av.open(str(tmp_path)) as container_ctx:
                audio_streams = [s for s in container_ctx.streams if s.type == "audio"]
                if not audio_streams:
                    raise AudioValidationError("NO_AUDIO_STREAM", "Container contains zero audio streams.")
                stream = audio_streams[0]
                sr = int(stream.rate or 16000)
                ch = int(stream.channels or 1)
                resampler = av.AudioResampler(format="flt", layout="mono", rate=sr)
                chunks: list[np.ndarray] = []
                total_samples = 0
                max_samples = int(max_seconds * sr) + sr
                for frame in container_ctx.decode(audio=0):
                    for r_frame in resampler.resample(frame):
                        arr = r_frame.to_ndarray().reshape(-1).astype(np.float32)
                        chunks.append(arr)
                        total_samples += arr.size
                        if total_samples > max_samples:
                            raise AudioValidationError("AUDIO_TOO_LONG", f"Audio duration exceeds {max_seconds}s limit.")
                if not chunks:
                    raise AudioValidationError("EMPTY_AUDIO_FRAMES", "No decodable audio frames.")
                mono = np.concatenate(chunks, axis=0)
                decoded = DecodedAudio(
                    samples=mono,
                    sample_rate=sr,
                    original_channels=ch,
                    duration_seconds=float(mono.shape[0]) / float(sr),
                    container_format=container,
                )
        except AudioValidationError:
            raise
        except Exception as exc:
            raise AudioValidationError("CORRUPTED_AUDIO", f"Audio decode failure: {type(exc).__name__}") from exc
        finally:
            if tmp_path is not None:
                try:
                    tmp_path.unlink(missing_ok=True)
                except Exception:
                    pass

    if decoded.duration_seconds < min_seconds:
        raise AudioValidationError("AUDIO_TOO_SHORT", f"Recording too short ({decoded.duration_seconds:.2f}s < {min_seconds:.2f}s).")
    if decoded.duration_seconds > max_seconds:
        raise AudioValidationError("AUDIO_TOO_LONG", f"Recording too long ({decoded.duration_seconds:.2f}s > {max_seconds:.2f}s).")
    if not np.all(np.isfinite(decoded.samples)):
        raise AudioValidationError("NON_FINITE_AUDIO", "Decoded audio contains NaN or Inf values.")

    return decoded
