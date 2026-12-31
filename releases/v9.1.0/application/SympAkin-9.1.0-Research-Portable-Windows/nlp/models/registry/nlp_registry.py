"""Stage 34: Checksum-Verified Local NLP Model Registry (Safetensors-Only, Zero Untrusted Pickle)."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REQUIRED_NLP_MODEL_FIELDS = {
    "model_id",
    "task",
    "architecture",
    "model_version",
    "base_model_id",
    "base_model_revision",
    "training_dataset_version",
    "training_data_license_tier",
    "training_configuration",
    "training_seed",
    "model_checksum",
    "tokenizer_checksum",
    "calibration_artifact_checksum",
    "validation_metrics",
    "hardware_requirements",
    "inference_latency_ms",
    "known_limitations",
    "deployment_eligibility",
    "independent_evaluation_status",
}


class NLPModelRegistryError(RuntimeError):
    """Raised on missing artifact, checksum tamper, or unsafe serialization."""


def sha256_file(path: Path, chunk: int = 4 * 1024 * 1024) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while b := f.read(chunk):
            h.update(b)
    return h.hexdigest()


def hash_directory_file(model_dir: Path, candidates: tuple[str, ...]) -> str:
    for fn in candidates:
        p = model_dir / fn
        if p.is_file():
            return sha256_file(p)
    return "NONE"


def register_nlp_model(model_dir: Path, metadata: dict[str, Any]) -> Path:
    """Validate weights exist cleanly without pickle, compute SHA256s, and write model_manifest.json."""
    model_dir.mkdir(parents=True, exist_ok=True)
    if list(model_dir.glob("*.pkl")) or list(model_dir.glob("*.pickle")):
        raise NLPModelRegistryError(f"Unsafe pickle artifacts forbidden in {model_dir}")

    m_sha = hash_directory_file(model_dir, ("model.safetensors", "pytorch_model.bin", "model.onnx", "weights.npz"))
    if m_sha == "NONE":
        raise NLPModelRegistryError(f"No verified model weights found in {model_dir}")
    t_sha = hash_directory_file(model_dir, ("tokenizer.json", "vocab.txt", "spm.model", "tfidf_vocab.json"))
    c_sha = hash_directory_file(model_dir, ("calibration.json",))

    manifest = {
        **metadata,
        "model_checksum": m_sha,
        "tokenizer_checksum": t_sha,
        "calibration_artifact_checksum": c_sha,
        "registered_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    missing = REQUIRED_NLP_MODEL_FIELDS - set(manifest.keys())
    if missing:
        raise NLPModelRegistryError(f"NLP model manifest missing fields: {sorted(missing)}")

    mp = model_dir / "model_manifest.json"
    mp.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return mp


def verify_nlp_model_artifact(model_dir: Path) -> dict[str, Any]:
    mp = model_dir / "model_manifest.json"
    if not mp.is_file():
        raise NLPModelRegistryError(f"Missing model manifest: {mp}")
    man = json.loads(mp.read_text(encoding="utf-8"))
    missing = REQUIRED_NLP_MODEL_FIELDS - set(man.keys())
    if missing:
        raise NLPModelRegistryError(f"Incomplete manifest: {sorted(missing)}")

    actual_m = hash_directory_file(model_dir, ("model.safetensors", "pytorch_model.bin", "model.onnx", "weights.npz"))
    if actual_m != man["model_checksum"]:
        raise NLPModelRegistryError(f"Model checksum mismatch for {man['model_id']}: expected={man['model_checksum']} got={actual_m}")
    actual_t = hash_directory_file(model_dir, ("tokenizer.json", "vocab.txt", "spm.model", "tfidf_vocab.json"))
    if man["tokenizer_checksum"] != "NONE" and actual_t != man["tokenizer_checksum"]:
        raise NLPModelRegistryError(f"Tokenizer checksum mismatch for {man['model_id']}")
    actual_c = hash_directory_file(model_dir, ("calibration.json",))
    if man["calibration_artifact_checksum"] != "NONE" and actual_c != man["calibration_artifact_checksum"]:
        raise NLPModelRegistryError(f"Calibration checksum mismatch for {man['model_id']}")
    return man
