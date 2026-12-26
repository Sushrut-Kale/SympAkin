"""SYMPAKIN V6.0-B Spatial Anatomy Ontology Registry, Crosswalk, and Evidence Localization Package."""

from backend.app.anatomy.registry import (
    ANATOMY_LAYERS,
    SUPPORTED_SYMPTOM_TYPES,
    UNSUPPORTED_REGION_IDS,
    AnatomicalRegionSpec,
    build_region_registry,
    get_region_spec,
)

__all__ = [
    "ANATOMY_LAYERS",
    "SUPPORTED_SYMPTOM_TYPES",
    "UNSUPPORTED_REGION_IDS",
    "AnatomicalRegionSpec",
    "build_region_registry",
    "get_region_spec",
]
