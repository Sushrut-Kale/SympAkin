"""Configuration, Deterministic Directories, Checksums & Memory-Bounded DuckDB Helpers (Sections 11, 12, 47)."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import duckdb
import numpy as np
import yaml

ROOT = Path("S:/SympAkin")
DEFAULT_CONFIG_PATH = ROOT / "ml" / "configs" / "v5_0_c_config.yaml"


def load_v5_0_c_config(path: Path | None = None) -> dict[str, Any]:
    cfg_p = path or DEFAULT_CONFIG_PATH
    with cfg_p.open("r", encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def ensure_v5_0_c_dirs(cfg: dict[str, Any] | None = None) -> dict[str, Path]:
    c = cfg or load_v5_0_c_config()
    art = Path(c["artifacts_dir"])
    docs = Path(c["docs_dir"])
    subdirs = [
        "bridges",
        "splits",
        "models",
        "calibration",
        "registry",
        "benchmarks",
        "demonstrations",
        "manifests",
    ]
    for sd in subdirs:
        (art / sd).mkdir(parents=True, exist_ok=True)
    docs.mkdir(parents=True, exist_ok=True)
    return {"artifacts": art, "docs": docs}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def connect_bounded_duckdb(cfg: dict[str, Any] | None = None) -> duckdb.DuckDBPyConnection:
    c = cfg or load_v5_0_c_config()
    con = duckdb.connect()
    mem = str(c.get("duckdb_memory_limit", "1GB"))
    thr = int(c.get("duckdb_threads", 2))
    con.execute(f"SET memory_limit='{mem}'; SET threads={thr};")
    return con


def sanitize_json(obj: Any) -> Any:
    if isinstance(obj, dict):
        return {str(k): sanitize_json(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [sanitize_json(x) for x in obj]
    if isinstance(obj, (np.integer,)):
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
