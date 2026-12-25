"""Versioned V5.0-B Association Artifact Registry (Research-Only Development Activation) (Section 53)."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def build_association_artifact_registry(
    bundle_manifests: dict[str, dict[str, Any]],
    dev_metrics: dict[str, Any],
    out_paths: list[Path],
) -> dict[str, Any]:
    entries: list[dict[str, Any]] = []
    for bid, bm in sorted(bundle_manifests.items()):
        entries.append({
            "engine_id": f"sympakin_association_{bid}_v5_0_b",
            "engine_version": "5.0.0-b",
            "reasoning_type": "KNOWLEDGE_GRAPH_AND_FREQUENCY_ASSOCIATION_RANKING",
            "supported_cohort": int(bm["cohort"]),
            "license_profile": bm["license_profile"],
            "supported_evidence_types": [
                "PRESENT", "ABSENT", "UNCERTAIN", "UNKNOWN", "NOT_ASKED", "NOT_APPLICABLE"
            ],
            "score_semantics": "ASSOCIATION_RELEVANCE_SCORE_NOT_DISEASE_PROBABILITY",
            "indexed_diseases": bm["indexed_disease_count"],
            "indexed_symptoms": bm["indexed_symptom_count"],
            "dedup_edges": bm["dedup_edges_count"],
            "artifact_checksums": {k: v["sha256"] for k, v in bm["files"].items()},
            "development_metrics": dev_metrics.get(bid, {}),
            "independent_evaluation_status": "BLOCKED_PENDING_HUMAN_AND_CLINICAL_QUALIFICATION",
            "clinical_validation_status": "UNVALIDATED_RESEARCH_PROTOTYPE",
            "known_limitations": [
                "Association scores are non-probabilistic IR/frequency/source-quality heuristics.",
                "Does not replace V3.1 49-pathology Bayesian CPT engine.",
                "Cohort 1-4 consist predominantly of rare diseases (HPO/Orphadata) lacking training patient cases.",
            ],
            "activation_status": "RESEARCH_ONLY_DEVELOPMENT_NOT_ACTIVATED",
        })

    reg = {
        "registry_version": "5.0.0-b",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "default_production_bayesian_engine": "ddxplus_bayesian_eig:3.1",
        "association_engines_activated_in_sessions": False,
        "entries": entries,
    }
    for p in out_paths:
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(reg, indent=2), encoding="utf-8")
    return reg
