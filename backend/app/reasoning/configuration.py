"""Configuration & Integrity Helpers for V5.0-D Multi-Engine Orchestration."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import numpy as np
import yaml

import os as _os_root
ROOT = Path(_os_root.environ.get("SYMPAKIN_ROOT", Path(__file__).resolve().parents[3])).resolve()
DEFAULT_V5D_CONFIG = ROOT / "backend" / "configs" / "v5_0_d_config.yaml"


def load_v5_0_d_config(path: Path | None = None) -> dict[str, Any]:
    p = path or DEFAULT_V5D_CONFIG
    with p.open("r", encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def ensure_v5_0_d_dirs() -> dict[str, Path]:
    art = ROOT / "artifacts" / "multi_engine_v5_0_d"
    docs = ROOT / "documentation" / "v5_0_d"
    for sd in ("manifests", "benchmarks", "demonstrations", "contracts"):
        (art / sd).mkdir(parents=True, exist_ok=True)
    docs.mkdir(parents=True, exist_ok=True)
    return {"artifacts": art, "docs": docs}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def sanitize_json(obj: Any) -> Any:
    if isinstance(obj, dict):
        return {str(k): sanitize_json(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [sanitize_json(x) for x in obj]
    if isinstance(obj, np.integer):
        return int(obj)
    if isinstance(obj, (np.floating, float)):
        val = float(obj)
        return 0.0 if np.isnan(val) or np.isinf(val) else val
    if isinstance(obj, np.ndarray):
        return sanitize_json(obj.tolist())
    return obj


def write_clean_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(sanitize_json(data), indent=2), encoding="utf-8")
