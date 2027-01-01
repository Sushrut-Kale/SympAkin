"""Centralized capability registry and privacy-safe hardware profile selector."""

from __future__ import annotations

import os
import platform
import shutil
import subprocess
from enum import Enum
from pathlib import Path
from typing import Any


class OperatingMode(str, Enum):
    CLOUD_LITE = "CLOUD_LITE"
    LOCAL_CORE = "LOCAL_CORE"
    LOCAL_FULL = "LOCAL_FULL"
    OFFLINE_LOCAL = "OFFLINE_LOCAL"


class CapabilityStatus(str, Enum):
    AVAILABLE = "available"
    UNAVAILABLE = "unavailable"
    LOADING = "loading"
    RESTRICTED = "restricted"
    REQUIRES_INSTALLATION = "requires_installation"
    HARDWARE_UNSUPPORTED = "hardware_unsupported"
    LICENSE_RESTRICTED = "license_restricted"
    TEMPORARILY_FAILED = "temporarily_failed"


class ExecutionProfile(str, Enum):
    CLOUD_LITE = "CLOUD_LITE"
    LOCAL_CORE_LOW = "LOCAL_CORE_LOW"
    LOCAL_CPU = "LOCAL_CPU"
    LOCAL_GPU_BALANCED = "LOCAL_GPU_BALANCED"
    LOCAL_GPU_HIGH = "LOCAL_GPU_HIGH"
    CUSTOM = "CUSTOM"


def detect_hardware_summary(target_path: Path | None = None) -> dict[str, Any]:
    """Detect local hardware without collecting serial numbers or personal identifiers."""
    ram_total_gb: float | None = None
    ram_avail_gb: float | None = None
    try:
        import psutil  # optional on minimal Cloud Lite
        vm = psutil.virtual_memory()
        ram_total_gb = round(vm.total / (1024**3), 2)
        ram_avail_gb = round(vm.available / (1024**3), 2)
        phys_cores = psutil.cpu_count(logical=False)
        log_cores = psutil.cpu_count(logical=True)
    except Exception:
        phys_cores = os.cpu_count()
        log_cores = os.cpu_count()

    disk_free_gb: float | None = None
    try:
        du = shutil.disk_usage(str(target_path or Path.cwd()))
        disk_free_gb = round(du.free / (1024**3), 2)
    except OSError:
        pass

    gpu_name: str | None = None
    gpu_vram_mib: int | None = None
    cuda_available = False
    if shutil.which("nvidia-smi"):
        try:
            out = subprocess.check_output(
                ["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"],
                text=True,
                timeout=3,
                stderr=subprocess.DEVNULL,
            ).strip()
            if out:
                first = out.splitlines()[0].split(",")
                gpu_name = first[0].strip()
                if len(first) > 1 and first[1].strip().isdigit():
                    gpu_vram_mib = int(first[1].strip())
                    cuda_available = True
        except Exception:
            pass

    return {
        "os": platform.system(),
        "arch": platform.machine(),
        "python_version": platform.python_version(),
        "cpu_physical_cores": phys_cores,
        "cpu_logical_cores": log_cores,
        "ram_total_gb": ram_total_gb,
        "ram_available_gb": ram_avail_gb,
        "disk_free_gb": disk_free_gb,
        "gpu_name": gpu_name,
        "gpu_vram_mib": gpu_vram_mib,
        "cuda_available": cuda_available,
    }


def select_execution_profile(hw: dict[str, Any], *, is_cloud: bool = False) -> ExecutionProfile:
    if is_cloud:
        return ExecutionProfile.CLOUD_LITE
    override = os.environ.get("SYMPAKIN_EXECUTION_PROFILE", "").upper()
    if override in ExecutionProfile.__members__:
        return ExecutionProfile[override]
    ram_total = hw.get("ram_total_gb") or 0
    ram_avail = hw.get("ram_available_gb") or ram_total
    vram = hw.get("gpu_vram_mib") or 0
    if ram_total and (ram_total < 8 or ram_avail < 2.0):
        return ExecutionProfile.LOCAL_CORE_LOW
    if hw.get("cuda_available") and vram >= 7500 and ram_total >= 14:
        return ExecutionProfile.LOCAL_GPU_HIGH
    if hw.get("cuda_available") and vram >= 3500:
        return ExecutionProfile.LOCAL_GPU_BALANCED
    return ExecutionProfile.LOCAL_CPU


def _cap(
    status: CapabilityStatus,
    explanation: str,
    *,
    required_pack: str | None = None,
    engine: str | None = None,
) -> dict[str, Any]:
    return {
        "status": status.value,
        "available": status == CapabilityStatus.AVAILABLE,
        "explanation": explanation,
        "required_pack": required_pack,
        "engine": engine,
    }


def build_capability_registry(
    *,
    mode: OperatingMode,
    root: Path | None = None,
    hardware: dict[str, Any] | None = None,
    voice_status: dict[str, Any] | None = None,
    nlp_worker_ready: bool = False,
    association_available: bool = False,
    offline_capable: bool = True,
) -> dict[str, Any]:
    """Build the canonical 20-capability registry reflecting actual runtime state."""
    is_cloud = mode == OperatingMode.CLOUD_LITE
    hw = hardware if hardware is not None else (
        {"os": platform.system(), "arch": platform.machine(), "cuda_available": False, "gpu_vram_mib": None, "ram_total_gb": None}
        if is_cloud
        else detect_hardware_summary(root)
    )
    profile = select_execution_profile(hw, is_cloud=is_cloud)

    base_root = root or Path.cwd()
    asr_en_installed = (not is_cloud) and (base_root / "artifacts" / "system_v8_0" / "models" / "asr" / "whisper-large-v3-turbo" / "model.safetensors").is_file()
    kokoro_installed = (not is_cloud) and (base_root / "artifacts" / "voice_v7_0_a" / "models" / "tts" / "kokoro" / "kokoro-v1.0.onnx").is_file()
    bol_mr_installed = (not is_cloud) and (base_root / "artifacts" / "multilingual_v7_1" / "models" / "tts" / "bol_tts_marathi_onnx" / "onnx" / "model_q8.onnx").is_file()
    mt_installed = (not is_cloud) and (base_root / "artifacts" / "multilingual_v7_1" / "models" / "translation" / "rotary-indictrans2-en-indic-dist-200M").is_dir()
    anatomy_dir = base_root / "frontend" / "public" / "assets" / "anatomy"
    has_anatomy = is_cloud or anatomy_dir.is_dir() or (base_root / "frontend" / "dist").is_dir()

    vs = voice_status or {}
    asr_ready = bool(vs.get("asr_ready"))
    tts_ready = bool(vs.get("tts_ready"))
    mr_tts_ready = bool(vs.get("tts_marathi_ready"))

    caps: dict[str, dict[str, Any]] = {
        "core_reasoning": _cap(
            CapabilityStatus.AVAILABLE,
            "Synthetic demonstration Bayesian model active (Cloud Lite)." if is_cloud else "Frozen Bayesian model active (49 synthetic pathologies).",
            engine="cloud_lite_demo_bayes" if is_cloud else "ddxplus_bayesian_eig_v3",
        ),
        "adaptive_questioning": _cap(
            CapabilityStatus.AVAILABLE,
            "Expected information gain (EIG) adaptive questioning active.",
            engine="eig_entropy_reduction",
        ),
        "basic_nlp": _cap(
            CapabilityStatus.AVAILABLE,
            "Bounded deterministic symptom extraction with negation and confirmation-first staging.",
            engine="cloud_lite_rules" if is_cloud else "curated_deterministic_nlp",
        ),
        "advanced_nlp": (
            _cap(CapabilityStatus.UNAVAILABLE, "Unavailable in Cloud Lite; install the Local Engine and Advanced NLP Pack.", required_pack="sympakin-nlp-advanced")
            if is_cloud else
            _cap(CapabilityStatus.AVAILABLE, "Local transformer/hybrid NLP worker ready.", engine="hybrid_biomedbert_worker")
            if nlp_worker_ready else
            _cap(CapabilityStatus.REQUIRES_INSTALLATION, "Optional local NLP transformer worker not running; curated rules remain active.", required_pack="sympakin-nlp-advanced")
        ),
        "association_reasoning": (
            _cap(CapabilityStatus.LICENSE_RESTRICTED, "Research knowledge tables are excluded from public Cloud Lite due to size and redistribution terms.", required_pack="sympakin-research-extensions")
            if is_cloud else
            _cap(CapabilityStatus.AVAILABLE, "Integrated research association graph available with separate score semantics.", engine="association_graph")
            if association_available else
            _cap(CapabilityStatus.REQUIRES_INSTALLATION, "Optional research knowledge tables are not installed in this edition.", required_pack="sympakin-research-extensions")
        ),
        "english_asr": (
            _cap(CapabilityStatus.UNAVAILABLE, "Local speech recognition is disabled in Cloud Lite; use typed input or connect the Local Engine.", required_pack="sympakin-asr-en")
            if is_cloud else
            _cap(CapabilityStatus.AVAILABLE, "Local Whisper Large V3 Turbo English ASR worker ready.", engine="openai/whisper-large-v3-turbo")
            if asr_ready else
            _cap(CapabilityStatus.REQUIRES_INSTALLATION if not asr_en_installed else CapabilityStatus.TEMPORARILY_FAILED,
                 "Install the English ASR Pack (~1.51 GB) to enable offline transcription." if not asr_en_installed else "English ASR weights present locally; start the voice worker to activate.",
                 required_pack="sympakin-asr-en")
        ),
        "hindi_asr": _cap(CapabilityStatus.RESTRICTED, "Hindi ASR exceeds the 20% WER research gate and remains disabled by default. Use typed Hindi input."),
        "marathi_asr": _cap(CapabilityStatus.RESTRICTED, "Marathi ASR exceeds the 20% WER research gate and remains disabled by default. Use typed Marathi input."),
        "english_tts": (
            _cap(CapabilityStatus.UNAVAILABLE, "Speech synthesis is disabled in Cloud Lite; connect the Local Engine with the Voice Synthesis Pack.", required_pack="sympakin-tts-pack")
            if is_cloud else
            _cap(CapabilityStatus.AVAILABLE, "Offline English Kokoro TTS ready (model-derived timing).", engine="kokoro_v1_0_onnx")
            if tts_ready else
            _cap(CapabilityStatus.REQUIRES_INSTALLATION if not kokoro_installed else CapabilityStatus.TEMPORARILY_FAILED,
                 "Install the Voice Synthesis Pack to enable offline English doctor speech." if not kokoro_installed else "Kokoro voice weights present locally; start the voice worker to activate.",
                 required_pack="sympakin-tts-pack")
        ),
        "hindi_tts": (
            _cap(CapabilityStatus.UNAVAILABLE, "Hindi TTS is disabled in Cloud Lite.", required_pack="sympakin-tts-pack")
            if is_cloud else
            _cap(CapabilityStatus.AVAILABLE, "Offline Hindi Kokoro TTS ready (model-derived timing).", engine="kokoro_v1_0_onnx")
            if tts_ready else
            _cap(CapabilityStatus.REQUIRES_INSTALLATION if not kokoro_installed else CapabilityStatus.TEMPORARILY_FAILED,
                 "Install the Voice Synthesis Pack to enable offline Hindi speech.",
                 required_pack="sympakin-tts-pack")
        ),
        "marathi_tts": (
            _cap(CapabilityStatus.UNAVAILABLE, "Marathi TTS is disabled in Cloud Lite.", required_pack="sympakin-tts-pack")
            if is_cloud else
            _cap(CapabilityStatus.AVAILABLE, "Offline Marathi Bol Q8 ONNX TTS ready (model-derived timing).", engine="bol_tts_marathi_onnx_q8")
            if mr_tts_ready else
            _cap(CapabilityStatus.REQUIRES_INSTALLATION if not bol_mr_installed else CapabilityStatus.TEMPORARILY_FAILED,
                 "Install the Voice Synthesis Pack (Bol Marathi Q8 ONNX) to enable offline Marathi speech." if not bol_mr_installed else "Bol Marathi Q8 weights present locally; start the voice worker to activate.",
                 required_pack="sympakin-tts-pack")
        ),
        "multilingual_text": (
            _cap(CapabilityStatus.AVAILABLE, "Browser UI supports English, Hindi, and Marathi; Cloud Lite NLP covers the approved English synthetic demo subset.", engine="ui_i18n_en_hi_mr")
            if is_cloud else
            _cap(CapabilityStatus.AVAILABLE, "English, Hindi, and Marathi typed consultation supported locally (with optional MT pack)." if mt_installed else "English, Hindi, and Marathi UI and curated multilingual terminology active.",
                 engine="indictrans2_optional" if mt_installed else "curated_multilingual_lexicon")
        ),
        "anatomy_surface": _cap(CapabilityStatus.AVAILABLE if has_anatomy else CapabilityStatus.UNAVAILABLE, "Interactive 3D surface anatomy with 2D fallback."),
        "anatomy_skeletal": _cap(CapabilityStatus.AVAILABLE if has_anatomy else CapabilityStatus.UNAVAILABLE, "Interactive skeletal layer overlay (BodyParts3D CC-BY-SA-2.1-JP)."),
        "anatomy_muscular": _cap(CapabilityStatus.AVAILABLE if has_anatomy else CapabilityStatus.UNAVAILABLE, "Interactive muscular layer overlay (BodyParts3D CC-BY-SA-2.1-JP)."),
        "anatomy_organs": _cap(CapabilityStatus.AVAILABLE if has_anatomy else CapabilityStatus.UNAVAILABLE, "Interactive organ layer overlay (reference only; not diagnostic)."),
        "doctor_animation": _cap(CapabilityStatus.AVAILABLE, "Browser-rendered 3D rigged virtual doctor (17 clips, 60 body morphs, 2D fallback available)."),
        "offline_operation": (
            _cap(CapabilityStatus.UNAVAILABLE, "Cloud Lite requires internet access to reach the hosted demonstration service.")
            if is_cloud else
            _cap(CapabilityStatus.AVAILABLE if offline_capable else CapabilityStatus.UNAVAILABLE, "Runs completely offline on loopback (127.0.0.1) with bundled frontend and local storage.")
        ),
        "gpu_acceleration": (
            _cap(CapabilityStatus.HARDWARE_UNSUPPORTED, "Cloud Lite runs CPU-only within free-tier container limits.")
            if is_cloud else
            _cap(CapabilityStatus.AVAILABLE, f"CUDA GPU detected ({hw.get('gpu_name')}, {hw.get('gpu_vram_mib')} MiB VRAM).")
            if hw.get("cuda_available") else
            _cap(CapabilityStatus.HARDWARE_UNSUPPORTED, "No CUDA GPU detected; CPU fallback execution active.")
        ),
        "research_extensions": (
            _cap(CapabilityStatus.LICENSE_RESTRICTED, "Full research workspace and restricted/non-commercial datasets are excluded from public Cloud Lite.")
            if is_cloud else
            _cap(CapabilityStatus.AVAILABLE if association_available else CapabilityStatus.REQUIRES_INSTALLATION,
                 "Optional local research extensions installed." if association_available else "Optional local research extensions not installed in this core edition.",
                 required_pack="sympakin-research-extensions")
        ),
    }

    return {
        "operating_mode": mode.value,
        "execution_profile": profile.value,
        "hardware": None if is_cloud else hw,
        "capability_count": len(caps),
        "available_count": sum(1 for c in caps.values() if c["available"]),
        "capabilities": caps,
        "clinical_validation": False,
        "research_notice": "Research and educational prototype only — not a clinically validated diagnostic device.",
    }
