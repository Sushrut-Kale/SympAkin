from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(os.environ.get("SYMPAKIN_ROOT", Path(__file__).resolve().parents[2])).resolve()
VOICE_ARTIFACTS_DIR = ROOT / "artifacts" / "voice_v7_0_a"
VOICE_MODELS_DIR = VOICE_ARTIFACTS_DIR / "models"
V8_0_ASR_TURBO_DIR = ROOT / "artifacts" / "system_v8_0" / "models" / "asr" / "whisper-large-v3-turbo"


def _default_asr_dir() -> Path:
    if V8_0_ASR_TURBO_DIR.is_dir():
        return V8_0_ASR_TURBO_DIR
    return VOICE_MODELS_DIR / "asr" / "whisper-small.en"


@dataclass(frozen=True)
class VoiceSettings:
    candidate_id: str = "SYMPAKIN_FULL_SYSTEM_V8_1_RC1"
    asr_model_dir: Path = _default_asr_dir()
    asr_fallback_dir: Path = VOICE_MODELS_DIR / "asr" / "whisper-base.en"
    tts_kokoro_model: Path = VOICE_MODELS_DIR / "tts" / "kokoro_v1_0" / "kokoro-v1.0.onnx"
    tts_kokoro_voices: Path = VOICE_MODELS_DIR / "tts" / "kokoro_v1_0" / "voices-v1.0.bin"
    tts_piper_model: Path = VOICE_MODELS_DIR / "tts" / "piper" / "en_US-ryan-medium.onnx"
    vad_onnx_path: Path = VOICE_MODELS_DIR / "vad" / "silero_vad.onnx"
    default_tts_engine: str = "kokoro"
    default_tts_voice: str = "am_michael"
    default_speech_rate: float = 1.0
    min_speech_rate: float = 0.75
    max_speech_rate: float = 1.35
    target_sample_rate: int = 16000
    max_audio_bytes: int = 10 * 1024 * 1024  # 10 MB strict ceiling
    max_audio_seconds: float = 60.0
    min_audio_seconds: float = 0.15
    max_tts_chars: int = 1500
    asr_timeout_seconds: float = 35.0
    tts_timeout_seconds: float = 45.0
    marathi_tts_use_quantized: bool = True
    onnx_intra_threads: int = 6
    onnx_inter_threads: int = 1
    marathi_idle_evict_seconds: float = 300.0
    experimental_indic_asr_enabled: bool = False
    worker_python: Path = ROOT / ".venv_voice" / "Scripts" / "python.exe"
    worker_script: Path = ROOT / "voice" / "workers" / "voice_worker_server.py"
    offline_only: bool = True


def load_voice_settings() -> VoiceSettings:
    asr_override = os.environ.get("SYMPAKIN_VOICE_ASR_DIR")
    kokoro_override = os.environ.get("SYMPAKIN_VOICE_KOKORO_MODEL")
    piper_override = os.environ.get("SYMPAKIN_VOICE_PIPER_MODEL")
    q8_env = os.environ.get("SYMPAKIN_MARATHI_TTS_Q8")
    use_q8 = VoiceSettings.marathi_tts_use_quantized if q8_env is None else (q8_env.strip().lower() not in ("0", "false", "no"))
    exp_env = os.environ.get("SYMPAKIN_EXPERIMENTAL_INDIC_ASR", "0")
    exp_indic = exp_env.strip().lower() in ("1", "true", "yes")
    return VoiceSettings(
        asr_model_dir=Path(asr_override) if asr_override else _default_asr_dir(),
        tts_kokoro_model=Path(kokoro_override) if kokoro_override else VoiceSettings.tts_kokoro_model,
        tts_piper_model=Path(piper_override) if piper_override else VoiceSettings.tts_piper_model,
        default_tts_engine=os.environ.get("SYMPAKIN_VOICE_TTS_ENGINE", "kokoro"),
        default_tts_voice=os.environ.get("SYMPAKIN_VOICE_TTS_VOICE", "am_michael"),
        asr_timeout_seconds=float(os.environ.get("SYMPAKIN_VOICE_ASR_TIMEOUT_S", "35.0")),
        tts_timeout_seconds=float(os.environ.get("SYMPAKIN_VOICE_TTS_TIMEOUT_S", "45.0")),
        marathi_tts_use_quantized=use_q8,
        onnx_intra_threads=max(1, min(12, int(os.environ.get("SYMPAKIN_ONNX_INTRA_THREADS", "6")))),
        onnx_inter_threads=max(1, min(4, int(os.environ.get("SYMPAKIN_ONNX_INTER_THREADS", "1")))),
        marathi_idle_evict_seconds=float(os.environ.get("SYMPAKIN_MARATHI_IDLE_EVICT_S", "300.0")),
        experimental_indic_asr_enabled=exp_indic,
        worker_python=Path(os.environ["SYMPAKIN_VOICE_PYTHON"]).resolve() if os.environ.get("SYMPAKIN_VOICE_PYTHON") else VoiceSettings.worker_python,
    )
