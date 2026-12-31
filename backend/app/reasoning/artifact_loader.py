"""Thread-Safe Bounded Lazy Artifact Loader with Checksum Verification & LRU Eviction (Sections 46, 48)."""

from __future__ import annotations

import json
import threading
from collections import OrderedDict
from pathlib import Path
from typing import Any

from ml.association_reasoning.reasoning_engine import AssociationReasoningEngine
from ml.probabilistic_expansion.configuration import load_v5_0_c_config
from ml.probabilistic_expansion.inference_engine import ProbabilisticResearchEngine

import os as _os_root
ROOT = Path(_os_root.environ.get("SYMPAKIN_ROOT", Path(__file__).resolve().parents[3])).resolve()


class BoundedRuntimeArtifactManager:
    """Lazy-loads V5.0-B association bundles & V5.0-C probabilistic engines under explicit LRU & RAM bounds."""

    def __init__(self, max_cached_association: int = 3) -> None:
        self._lock = threading.Lock()
        self._max_assoc = max(1, int(max_cached_association))
        self._assoc_cache: OrderedDict[tuple[str, int], AssociationReasoningEngine] = OrderedDict()
        self._prob_cache: dict[str, ProbabilisticResearchEngine] = {}
        self._forced_failures: dict[str, Exception] = {}
        self._cfg_c = load_v5_0_c_config()

    def inject_fault(self, engine_id: str, exc: Exception) -> None:
        """Testing hook for deterministic fault injection without modifying files on disk."""
        with self._lock:
            self._forced_failures[engine_id] = exc

    def clear_faults(self) -> None:
        with self._lock:
            self._forced_failures.clear()

    def _check_fault(self, engine_id: str) -> None:
        if engine_id in self._forced_failures:
            flt = self._forced_failures[engine_id]
            if callable(flt):
                flt()
            else:
                raise flt

    def get_association_engine(self, license_profile: str, cohort: int) -> AssociationReasoningEngine:
        eid = f"association_{license_profile}_cohort_{int(cohort)}"
        self._check_fault(eid)
        key = (str(license_profile), int(cohort))
        with self._lock:
            if key in self._assoc_cache:
                self._assoc_cache.move_to_end(key)
                return self._assoc_cache[key]
            eng = AssociationReasoningEngine.load_engine(profile=license_profile, cohort=int(cohort))
            self._assoc_cache[key] = eng
            while len(self._assoc_cache) > self._max_assoc:
                self._assoc_cache.popitem(last=False)
            return eng

    def get_probabilistic_engine(self, model_id: str) -> ProbabilisticResearchEngine:
        self._check_fault(model_id)
        with self._lock:
            if model_id not in self._prob_cache:
                self._prob_cache[model_id] = ProbabilisticResearchEngine(model_id, cfg=self._cfg_c, verify_checksums=True)
            return self._prob_cache[model_id]

    def status_summary(self) -> dict[str, Any]:
        with self._lock:
            return {
                "cached_association_bundles": [f"{p}_cohort_{c}" for p, c in self._assoc_cache.keys()],
                "cached_probabilistic_models": sorted(self._prob_cache.keys()),
                "max_cached_association_bundles": self._max_assoc,
            }
