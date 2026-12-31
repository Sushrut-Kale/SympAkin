"""Configuration, Checksum & JSON Helpers for SYMPAKIN V5.0-E Evaluation."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import numpy as np
import yaml

ROOT = Path("S:/SympAkin")
DEFAULT_V5E_CONFIG = ROOT / "ml" / "configs" / "v5_0_e_config.yaml"


def load_v5_0_e_config(path: Path | None = None) -> dict[str, Any]:
    p = path or DEFAULT_V5E_CONFIG
    with p.open("r", encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def ensure_v5_0_e_dirs(cfg: dict[str, Any] | None = None) -> dict[str, Path]:
    c = cfg or load_v5_0_e_config()
    art = Path(c["artifacts_dir"])
    docs = Path(c["docs_dir"])
    for sd in ("manifests", "protocol", "benchmarks", "results", "demonstrations", "junit"):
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
