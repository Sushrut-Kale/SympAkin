"""Stage 20: Versioned Probabilistic Model Registry Preserving Frozen V3.1 (Section 48)."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ml.probabilistic_expansion.configuration import sanitize_json


def build_probabilistic_model_registry(
    entries: list[dict[str, Any]],
    out_paths: list[Path],
) -> dict[str, Any]:
    """Build versioned PROBABILISTIC_MODEL_REGISTRY.json strictly setting all V5.0-C models to non-activated."""
    # Always verify & preserve reference to untouched V3.1 model
    v3_man = json.loads(Path("S:/SympAkin/artifacts/models/ddxplus_bayesian_eig_v3/model_manifest.json").read_text(encoding="utf-8"))
    for ent in entries:
        ent["activation_status"] = "RESEARCH_ONLY_DEVELOPMENT_NOT_ACTIVATED"

    registry = {
        "registry_version": "5.0.0-c",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "default_production_bayesian_engine": "ddxplus_bayesian_eig_v3",
        "v3_1_frozen_checksum": v3_man["artifact_checksum"],
        "v5_0_c_models_activated_in_sessions": False,
        "models": entries,
    }
    clean = sanitize_json(registry)
    for op in out_paths:
        op.parent.mkdir(parents=True, exist_ok=True)
        op.write_text(json.dumps(clean, indent=2), encoding="utf-8")
    return clean
