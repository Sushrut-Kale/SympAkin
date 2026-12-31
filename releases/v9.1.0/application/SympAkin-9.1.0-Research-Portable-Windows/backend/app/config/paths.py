"""Portable root and user-writable runtime data directory resolution for SympAkin V9.0."""

from __future__ import annotations

import os
from pathlib import Path


def get_sympakin_root() -> Path:
    """Resolve SympAkin installation/repository root without hardcoded drive letters."""
    env = os.environ.get("SYMPAKIN_ROOT")
    if env:
        return Path(env).resolve()
    return Path(__file__).resolve().parents[3]


def get_runtime_data_dir() -> Path:
    """Resolve user-writable runtime data directory (sessions, logs, settings, diagnostics)."""
    env = os.environ.get("SYMPAKIN_DATA_DIR")
    if env:
        p = Path(env).resolve()
        p.mkdir(parents=True, exist_ok=True)
        return p
    local_app = os.environ.get("LOCALAPPDATA")
    if local_app:
        p = Path(local_app) / "SympAkin"
        p.mkdir(parents=True, exist_ok=True)
        return p
    p = get_sympakin_root() / "runtime_data"
    p.mkdir(parents=True, exist_ok=True)
    return p


def resolve_repo_path(*parts: str) -> Path:
    """Resolve a path relative to the active SympAkin root."""
    return get_sympakin_root().joinpath(*parts)
