from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(r"S:\SympAkin")
VOICE_ARTIFACTS_DIR = ROOT / "artifacts" / "voice_v7_0_a"
VOICE_MODELS_DIR = VOICE_ARTIFACTS_DIR / "models"


@dataclass(frozen=True)
class VoiceSettings:
    candidate_id: str = "SYMPAKIN_OFFLINE_VOICE_V7_0_A_DEV"
    asr_model_dir: Path = VOICE_MODELS_DIR / "asr" / "whisper-small.en"
    asr_fallback_dir: Path = VOICE_MODELS_DIR / "asr" / "whisper-base.en"
    tts_kokoro_model: Path = VOICE_MODELS_DIR / "tts" / "kokoro_v1_0" / "kokoro-v1.0.onnx"
    tts_kokoro_voices: Path = VOICE_MODELS_DIR / "tts" / "kokoro_v1_0" / "voices-v1.0.bin"
    tts_piper_model: Path = VOICE_MODELS_DIR / "tts" / "piper" / "en_US-ryan-medium.onnx"
    vad_onnx_path: Path = VOICE_MODELS_DIR / "vad" / "silero_vad.onnx"
    default_tts_engine: str = "piper"
    default_tts_voice: str = "en_US-ryan-medium"
    default_speech_rate: float = 1.0
    min_speech_rate: float = 0.75
    max_speech_rate: float = 1.35
    target_sample_rate: int = 16000
    max_audio_bytes: int = 10 * 1024 * 1024  # 10 MB strict ceiling
    max_audio_seconds: float = 60.0
    min_audio_seconds: float = 0.15
    max_tts_chars: int = 1500
    asr_timeout_seconds: float = 25.0
    tts_timeout_seconds: float = 45.0
    worker_python: Path = ROOT / ".venv_voice" / "Scripts" / "python.exe"
    worker_script: Path = ROOT / "voice" / "workers" / "voice_worker_server.py"
    offline_only: bool = True


def load_voice_settings() -> VoiceSettings:
    asr_override = os.environ.get("SYMPAKIN_VOICE_ASR_DIR")
    kokoro_override = os.environ.get("SYMPAKIN_VOICE_KOKORO_MODEL")
    piper_override = os.environ.get("SYMPAKIN_VOICE_PIPER_MODEL")
    return VoiceSettings(
        asr_model_dir=Path(asr_override) if asr_override else VoiceSettings.asr_model_dir,
        tts_kokoro_model=Path(kokoro_override) if kokoro_override else VoiceSettings.tts_kokoro_model,
        tts_piper_model=Path(piper_override) if piper_override else VoiceSettings.tts_piper_model,
        default_tts_engine=os.environ.get("SYMPAKIN_VOICE_TTS_ENGINE", "piper"),
        default_tts_voice=os.environ.get("SYMPAKIN_VOICE_TTS_VOICE", "en_US-ryan-medium"),
        asr_timeout_seconds=float(os.environ.get("SYMPAKIN_VOICE_ASR_TIMEOUT_S", "25.0")),
        tts_timeout_seconds=float(os.environ.get("SYMPAKIN_VOICE_TTS_TIMEOUT_S", "45.0")),
    )
