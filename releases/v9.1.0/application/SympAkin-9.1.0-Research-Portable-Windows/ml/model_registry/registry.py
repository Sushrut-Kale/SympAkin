"""Phase 12 Model Registry: Safe, checksum-verified artifact storage & loading (zero pickle)."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np


class ModelCompatibilityError(RuntimeError):
    """Raised on checksum mismatch, corrupted artifact, or unsupported schema/dataset version."""


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while chunk := f.read(1024 * 1024):
            h.update(chunk)
    return h.hexdigest()


REQUIRED_MANIFEST_FIELDS = {
    "model_id",
    "model_version",
    "algorithm_name",
    "training_dataset_version",
    "training_split_hash",
    "feature_schema_version",
    "preprocessing_version",
    "calibration_version",
    "training_configuration",
    "random_seed",
    "dependency_versions",
    "evaluation_metrics",
    "applicable_licenses",
    "artifact_checksum",
    "creation_timestamp",
    "known_limitations",
}


def save_bayesian_artifact(
    out_dir: Path,
    arrays: dict[str, np.ndarray],
    manifest: dict[str, Any],
) -> Path:
    """Save safe NumPy `.npz` arrays + complete SHA256-verified JSON manifest."""
    out_dir.mkdir(parents=True, exist_ok=True)
    weights_path = out_dir / "model_weights.npz"
    np.savez(weights_path, **arrays)

    manifest["artifact_file"] = weights_path.name
    manifest["artifact_checksum"] = sha256_file(weights_path)
    manifest.setdefault("creation_timestamp", datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))

    missing = REQUIRED_MANIFEST_FIELDS - set(manifest.keys())
    if missing:
        raise ValueError(f"Model manifest missing required fields: {sorted(missing)}")

    manifest_path = out_dir / "model_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return out_dir


def load_verified_bayesian_artifact(
    model_dir: Path,
    expected_dataset_version: str | None = None,
    expected_schema_version: str | None = None,
) -> tuple[dict[str, np.ndarray], dict[str, Any]]:
    """Verify SHA256 checksum & schema compatibility before loading model weights."""
    manifest_path = model_dir / "model_manifest.json"
    if not manifest_path.exists():
        raise ModelCompatibilityError(f"Missing model manifest: {manifest_path}")

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    missing = REQUIRED_MANIFEST_FIELDS - set(manifest.keys())
    if missing:
        raise ModelCompatibilityError(f"Incomplete model manifest; missing: {sorted(missing)}")

    if expected_dataset_version and manifest["training_dataset_version"] != expected_dataset_version:
        raise ModelCompatibilityError(
            f"Dataset version mismatch: model={manifest['training_dataset_version']} vs expected={expected_dataset_version}"
        )
    if expected_schema_version and manifest["feature_schema_version"] != expected_schema_version:
        raise ModelCompatibilityError(
            f"Feature schema mismatch: model={manifest['feature_schema_version']} vs expected={expected_schema_version}"
        )

    weights_path = model_dir / manifest.get("artifact_file", "model_weights.npz")
    if not weights_path.exists():
        raise ModelCompatibilityError(f"Missing model weights file: {weights_path}")

    actual_sha = sha256_file(weights_path)
    if actual_sha != manifest["artifact_checksum"]:
        raise ModelCompatibilityError(
            f"Model artifact checksum mismatch for {weights_path}: actual={actual_sha} != manifest={manifest['artifact_checksum']}"
        )

    with np.load(weights_path, allow_pickle=False) as data:
        arrays = {k: data[k] for k in data.files}
    return arrays, manifest
