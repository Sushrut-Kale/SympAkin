"""V5.0-B Configuration, Paths & Streaming SHA256 Helpers."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

import yaml

ROOT = Path("S:/SympAkin")
CONFIG_PATH = ROOT / "ml" / "configs" / "v5_0_b_config.yaml"


def load_v5_0_b_config() -> dict[str, Any]:
    return yaml.safe_load(CONFIG_PATH.read_text(encoding="utf-8"))


def ensure_v5_0_b_dirs(cfg: dict[str, Any] | None = None) -> dict[str, Path]:
    cfg = cfg or load_v5_0_b_config()
    art = Path(cfg["artifacts_dir"])
    doc = Path(cfg["docs_dir"])
    for sub in ("indexes", "benchmarks", "manifests", "registry", "demonstrations"):
        (art / sub).mkdir(parents=True, exist_ok=True)
    doc.mkdir(parents=True, exist_ok=True)
    return {"artifacts": art, "docs": doc, "v5_0_a": Path(cfg["v5_0_a_dir"])}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while ch := f.read(4 * 1024 * 1024):
            h.update(ch)
    return h.hexdigest()
