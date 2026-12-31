"""Transparent Source Quality Weighting (Section 22)."""

from __future__ import annotations

from typing import Any

# Explicit documented heuristic weights by source provenance & validation basis (NOT disease probabilities)
SOURCE_AUTHORITY_WEIGHTS: dict[str, float] = {
    "ddxplus": 0.90,
    "orphadata_phenotypes": 1.00,
    "hoom": 0.95,
    "hpo_phenotype_hpoa": 0.95,
    "bodhi_s": 0.85,
    "bodhi_m": 0.80,
    "monarch_initiative": 0.65,
    "primekg": 0.65,
    "hetionet": 0.60,
    "hsdn": 0.55,
    "bangla_disease_symptom": 0.50,
}


def get_source_quality_weight(source_dataset_id: str, mode: str = "quality_weighted") -> float:
    if mode == "equal":
        return 1.0
    return SOURCE_AUTHORITY_WEIGHTS.get(str(source_dataset_id or "").strip().lower(), 0.50)
