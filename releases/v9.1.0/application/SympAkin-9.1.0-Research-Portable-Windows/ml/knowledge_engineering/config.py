"""V5.0-A Configuration, Paths, Bounded DuckDB Connection & SHA256 Helpers."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

import duckdb
import yaml

ROOT = Path("S:/SympAkin")
CONFIG_PATH = ROOT / "ml" / "configs" / "v5_0_a_config.yaml"


def load_v5_0_a_config() -> dict[str, Any]:
    """Load V5.0-A configuration from YAML."""
    return yaml.safe_load(CONFIG_PATH.read_text(encoding="utf-8"))


def ensure_v5_0_a_dirs(cfg: dict[str, Any] | None = None) -> dict[str, Path]:
    """Create all V5.0-A data, artifact, and documentation subdirectories."""
    cfg = cfg or load_v5_0_a_config()
    out = Path(cfg["output_dir"])
    art = Path(cfg["artifacts_dir"])
    doc = Path(cfg["docs_dir"])
    subdirs = [
        "manifests",
        "registries",
        "canonical_diseases",
        "canonical_symptoms",
        "crosswalks",
        "relationships",
        "quantitative_evidence",
        "patient_cases",
        "question_mappings",
        "eligibility",
        "cohorts",
        "graph_exports",
        "splits",
        "quality_reports",
        "review_queues",
        "quarantine",
    ]
    paths: dict[str, Path] = {"output": out, "artifacts": art, "docs": doc}
    for sd in subdirs:
        p = out / sd
        p.mkdir(parents=True, exist_ok=True)
        paths[sd] = p
    art.mkdir(parents=True, exist_ok=True)
    doc.mkdir(parents=True, exist_ok=True)
    return paths


def connect_bounded_duckdb(cfg: dict[str, Any] | None = None, db_path: Path | None = None, read_only: bool = False) -> duckdb.DuckDBPyConnection:
    """Open a DuckDB connection configured for bounded RAM (default 4GB) on 15.7 GB host."""
    cfg = cfg or load_v5_0_a_config()
    ddb = cfg.get("duckdb", {})
    con = duckdb.connect(str(db_path) if db_path else ":memory:", read_only=read_only)
    if not read_only:
        con.execute(f"SET memory_limit='{ddb.get('memory_limit', '4GB')}';")
        con.execute(f"SET threads={int(ddb.get('threads', 8))};")
        if ddb.get("preserve_insertion_order") is False:
            con.execute("SET preserve_insertion_order=false;")
    return con


def sha256_file(path: Path) -> str:
    """Compute streaming SHA256 hex digest without loading full file into RAM."""
    h = hashlib.sha256()
    with path.open("rb") as f:
        while chunk := f.read(4 * 1024 * 1024):
            h.update(chunk)
    return h.hexdigest()
