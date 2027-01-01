"""Modular model-pack manifest schema, integrity validator, safe extractor, and installer."""

from __future__ import annotations

import hashlib
import json
import shutil
import zipfile
from pathlib import Path, PurePosixPath
from typing import Any

DISALLOWED_EXTENSIONS = {".exe", ".bat", ".cmd", ".ps1", ".vbs", ".js", ".dll", ".sh", ".msi", ".scr"}
MAX_ARCHIVE_FILES = 2000
MAX_DEFAULT_EXTRACT_BYTES = 4 * 1024 * 1024 * 1024  # 4 GiB hard ceiling
REQUIRED_MANIFEST_KEYS = {
    "pack_id",
    "version",
    "compatible_app_versions",
    "features",
    "download_bytes",
    "installed_bytes",
    "sha256",
    "license",
    "redistribution_status",
    "install_path",
    "files",
}


class ModelPackError(ValueError):
    """Raised when a model pack fails manifest, compatibility, safety, or integrity checks."""


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def validate_manifest(manifest: dict[str, Any], *, app_version: str = "9.2.1") -> None:
    missing = REQUIRED_MANIFEST_KEYS - set(manifest.keys())
    if missing:
        raise ModelPackError(f"Manifest missing required fields: {sorted(missing)}")
    compat = manifest["compatible_app_versions"]
    if not isinstance(compat, list) or not any(app_version.startswith(str(prefix)) for prefix in compat):
        raise ModelPackError(f"Pack {manifest['pack_id']} is incompatible with app version {app_version}.")
    install_p = PurePosixPath(str(manifest["install_path"]))
    if install_p.is_absolute() or ".." in install_p.parts:
        raise ModelPackError("Manifest install_path must be a safe relative path.")
    if not isinstance(manifest["files"], list):
        raise ModelPackError("Manifest files must be a list.")
    for entry in manifest["files"]:
        rel = PurePosixPath(str(entry.get("path", "")))
        if not rel.parts or rel.is_absolute() or ".." in rel.parts:
            raise ModelPackError(f"Unsafe path in manifest: {rel}")
        if rel.suffix.lower() in DISALLOWED_EXTENSIONS:
            raise ModelPackError(f"Disallowed executable content in pack manifest: {rel}")


def install_model_pack(
    archive_path: Path,
    manifest: dict[str, Any],
    install_root: Path,
    *,
    app_version: str = "9.2.1",
    min_free_bytes: int | None = None,
    max_extract_bytes: int | None = None,
) -> dict[str, Any]:
    """Validate checksum, disk space, and archive safety before atomically extracting a model pack."""
    validate_manifest(manifest, app_version=app_version)
    if not archive_path.is_file():
        raise ModelPackError(f"Pack archive not found: {archive_path}")

    actual_sha = _sha256_file(archive_path)
    if actual_sha.lower() != str(manifest["sha256"]).lower():
        raise ModelPackError("Archive SHA-256 mismatch; installation aborted.")

    required_free = min_free_bytes if min_free_bytes is not None else int(manifest["installed_bytes"])
    install_root.mkdir(parents=True, exist_ok=True)
    if shutil.disk_usage(str(install_root)).free < required_free:
        raise ModelPackError("Insufficient free disk space for model pack installation.")

    target_dir = (install_root / PurePosixPath(manifest["install_path"])).resolve()
    root_resolved = install_root.resolve()
    if not str(target_dir).startswith(str(root_resolved)):
        raise ModelPackError("Target path escapes install root.")

    staging = install_root / f".staging_{manifest['pack_id']}"
    if staging.exists():
        shutil.rmtree(staging)
    staging.mkdir(parents=True)

    try:
        with zipfile.ZipFile(archive_path, "r") as zf:
            members = zf.infolist()
            if len(members) > MAX_ARCHIVE_FILES:
                raise ModelPackError(f"Archive exceeds max member limit ({MAX_ARCHIVE_FILES}).")
            size_limit = max_extract_bytes if max_extract_bytes is not None else min(MAX_DEFAULT_EXTRACT_BYTES, max(int(manifest["installed_bytes"]) * 2, 1024 * 1024))
            expected_by_path = {e["path"]: e["sha256"].lower() for e in manifest["files"]}
            seen: set[str] = set()
            seen_members: set[str] = set()
            extracted_total = 0
            for info in members:
                # Reject symlinks embedded in ZIP archives
                unix_mode = (info.external_attr >> 16) & 0o170000
                if unix_mode == 0o120000:
                    raise ModelPackError(f"Symlink blocked in archive: {info.filename}")
                if info.is_dir():
                    continue
                rel = PurePosixPath(info.filename.replace("\\", "/"))
                if rel.is_absolute() or ".." in rel.parts:
                    raise ModelPackError(f"Path traversal blocked in archive: {info.filename}")
                norm = rel.as_posix()
                if norm in seen_members:
                    raise ModelPackError(f"Duplicate archive member blocked: {norm}")
                seen_members.add(norm)
                if rel.suffix.lower() in DISALLOWED_EXTENSIONS:
                    raise ModelPackError(f"Executable file blocked in archive: {info.filename}")
                if extracted_total + info.file_size > size_limit:
                    raise ModelPackError("Archive extraction exceeds declared size cap (possible archive bomb).")
                dest = (staging / Path(*rel.parts)).resolve()
                if not str(dest).startswith(str(staging.resolve())):
                    raise ModelPackError(f"Extraction escape blocked: {info.filename}")
                dest.parent.mkdir(parents=True, exist_ok=True)
                with zf.open(info, "r") as src, dest.open("wb") as out:
                    while True:
                        chunk = src.read(65536)
                        if not chunk:
                            break
                        extracted_total += len(chunk)
                        if extracted_total > size_limit:
                            raise ModelPackError("Streamed extraction exceeded size cap (possible archive bomb).")
                        out.write(chunk)
                if norm in expected_by_path:
                    if _sha256_file(dest) != expected_by_path[norm]:
                        raise ModelPackError(f"File checksum mismatch inside pack: {norm}")
                    seen.add(norm)
            missing_files = set(expected_by_path.keys()) - seen
            if missing_files:
                raise ModelPackError(f"Pack missing declared files: {sorted(missing_files)}")

        backup = None
        target_dir.parent.mkdir(parents=True, exist_ok=True)
        if target_dir.exists():
            backup = install_root / f".backup_{manifest['pack_id']}"
            if backup.exists():
                shutil.rmtree(backup)
            target_dir.rename(backup)
        staging.rename(target_dir)
        (target_dir / ".pack_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        if backup and backup.exists():
            shutil.rmtree(backup)
        return {"installed": True, "pack_id": manifest["pack_id"], "version": manifest["version"], "path": str(manifest["install_path"])}
    except Exception:
        if staging.exists():
            shutil.rmtree(staging, ignore_errors=True)
        raise


def remove_model_pack(pack_id: str, install_path: str, install_root: Path, *, active_packs: set[str] | None = None) -> dict[str, Any]:
    if active_packs and pack_id in active_packs:
        raise ModelPackError(f"Cannot remove active pack in use: {pack_id}")
    rel = PurePosixPath(install_path)
    if rel.is_absolute() or ".." in rel.parts:
        raise ModelPackError("Invalid install_path.")
    target = (install_root / Path(*rel.parts)).resolve()
    if not str(target).startswith(str(install_root.resolve())):
        raise ModelPackError("Target path escapes install root.")
    if not target.exists():
        return {"removed": False, "pack_id": pack_id, "reason": "not_installed"}
    shutil.rmtree(target)
    return {"removed": True, "pack_id": pack_id}


def build_default_model_pack_registry() -> list[dict[str, Any]]:
    """Canonical catalog of modular packages and optional model packs (honest sizes & licenses)."""
    return [
        {
            "pack_id": "sympakin-core",
            "title": "Windows Core Application + Local Companion",
            "version": "9.2.0",
            "required": True,
            "compatible_app_versions": ["9.2"],
            "features": ["core_reasoning", "adaptive_questioning", "basic_nlp", "doctor_animation", "anatomy_surface", "anatomy_skeletal", "anatomy_muscular", "anatomy_organs", "offline_operation"],
            "download_bytes": 24500000,
            "installed_bytes": 95000000,
            "sha256": "computed_at_release_build",
            "license": "MIT (source); CC0-1.0 / CC-BY-SA-2.1-JP (3D assets)",
            "redistribution_status": "eligible_with_attribution",
            "install_path": ".",
            "prerequisites": "Python 3.13 + pinned requirements_v3_1.lock.txt (or offline wheels)",
            "hardware_min": "4 GB RAM, dual-core CPU, WebGL or 2D fallback",
            "hosting": "GitHub Releases (<2 GiB asset limit)",
        },
        {
            "pack_id": "sympakin-asr-en",
            "title": "English Offline Speech Recognition (Whisper Large V3 Turbo)",
            "version": "9.2.0",
            "required": False,
            "compatible_app_versions": ["9.2"],
            "features": ["english_asr"],
            "download_bytes": 1622448956,
            "installed_bytes": 1630000000,
            "sha256": "86c1a8469800bcfc1ef1c7b6ccb83dad5d179ff11380c07a87218c354215e05a",
            "license": "MIT (openai/whisper-large-v3-turbo)",
            "redistribution_status": "eligible_github_release_asset",
            "install_path": "artifacts/system_v8_0/models/asr/whisper-large-v3-turbo",
            "prerequisites": "Isolated .venv_voice (PyTorch CUDA optional, CPU fallback supported)",
            "hardware_min": "8 GB RAM (16 GB + 6+ GB VRAM recommended for CUDA)",
            "hosting": "GitHub Releases (1.51 GiB fits under 2 GiB per-asset limit; excluded from Git repo)",
        },
        {
            "pack_id": "sympakin-tts-pack",
            "title": "Offline Doctor Voice Pack (Kokoro EN/HI + Bol Marathi Q8)",
            "version": "9.2.0",
            "required": False,
            "compatible_app_versions": ["9.2"],
            "features": ["english_tts", "hindi_tts", "marathi_tts"],
            "download_bytes": 460000000,
            "installed_bytes": 510000000,
            "sha256": "upstream_acquisition_required_for_gpl_deps",
            "license": "Apache-2.0 (Kokoro v1.0 / Bol Marathi ONNX); note phonemizer GPLv3+, piper-tts GPL-3.0-or-later",
            "redistribution_status": "review_required_due_to_optional_gpl_runtime_deps",
            "install_path": "artifacts/voice_v7_0_a/models/tts",
            "prerequisites": "Isolated .venv_voice; optional GPLv3 deps installed by user from upstream",
            "hardware_min": "8 GB RAM, CPU/ONNX Runtime",
            "hosting": "Upstream acquisition script (recommended until GPL bundle review completes)",
        },
        {
            "pack_id": "sympakin-nlp-advanced",
            "title": "Advanced Medical NLP Pack (BiomedBERT Hybrid Worker)",
            "version": "9.2.0",
            "required": False,
            "compatible_app_versions": ["9.2"],
            "features": ["advanced_nlp"],
            "download_bytes": 450000000,
            "installed_bytes": 520000000,
            "sha256": "local_research_checkout",
            "license": "Apache-2.0 / MIT (verify per fine-tuned checkpoint)",
            "redistribution_status": "review_required_before_public_upload",
            "install_path": "artifacts/nlp_v4_0_c/selected_models",
            "prerequisites": "Isolated .venv_nlp",
            "hardware_min": "8 GB RAM (GPU accelerates inference)",
            "hosting": "Local research checkout / future approved Hugging Face repo",
        },
        {
            "pack_id": "sympakin-multilingual",
            "title": "Multilingual Translation Pack (IndicTrans2 Distilled 200M)",
            "version": "9.2.0",
            "required": False,
            "compatible_app_versions": ["9.2"],
            "features": ["multilingual_text"],
            "download_bytes": 1694730372,
            "installed_bytes": 1800000000,
            "sha256": "local_research_checkout",
            "license": "MIT (AI4Bharat IndicTrans2; verify individual weights)",
            "redistribution_status": "eligible_via_upstream_hf_script",
            "install_path": "artifacts/multilingual_v7_1/models/translation",
            "prerequisites": "Isolated .venv_mt; HI/MR ASR remains restricted regardless",
            "hardware_min": "8 GB RAM, 4+ GB VRAM recommended",
            "hosting": "Upstream Hugging Face acquisition (avoids duplicate mirror hosting)",
        },
        {
            "pack_id": "sympakin-research-extensions",
            "title": "Research Knowledge Graph & Association Extensions",
            "version": "9.2.0",
            "required": False,
            "compatible_app_versions": ["9.2"],
            "features": ["association_reasoning", "research_extensions"],
            "download_bytes": 0,
            "installed_bytes": 0,
            "sha256": "not_publicly_redistributed",
            "license": "Mixed research licenses (incl. SIDER CC-BY-NC-SA-4.0; HealthSearchQA/MedDialog unknown)",
            "redistribution_status": "not_eligible_for_public_distribution",
            "install_path": "medical_data_repository",
            "prerequisites": "Full local research repository only",
            "hardware_min": "16 GB RAM, 70+ GB disk for full raw+extracted archive",
            "hosting": "Not redistributed publicly; acquire directly from original providers",
        },
    ]
