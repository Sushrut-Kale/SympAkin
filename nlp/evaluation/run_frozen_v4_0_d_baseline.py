"""Reproducible runner for the preserved V4.0-D frozen baseline snapshot."""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path("S:/SympAkin")
SNAP = ROOT / "artifacts" / "nlp_v4_0_e_r" / "v4_0_d_baseline_snapshot"
SUPP = ROOT / "artifacts" / "nlp_v4_0_e" / "frozen_release" / "FROZEN_RELEASE_SUPPLEMENTARY_MANIFEST.json"


def verify_snapshot_hashes() -> bool:
    supp = json.loads(SUPP.read_text(encoding="utf-8"))
    for rel, expected_sha in supp["behavior_code_sha256"].items():
        p = SNAP / rel
        if not p.is_file():
            raise FileNotFoundError(f"Missing frozen snapshot file: {p}")
        actual = hashlib.sha256(p.read_bytes()).hexdigest()
        if actual != expected_sha:
            raise RuntimeError(f"Snapshot hash mismatch for {rel}: {actual} != {expected_sha}")
    return True


def run_frozen_v4_0_d_example(text: str = "fever without cough, headache present") -> dict:
    verify_snapshot_hashes()
    import importlib
    sys.path.insert(0, str(ROOT))
    # Pre-register split packages so snapshot files shadow ROOT while shared subpackages (nlp.core, backend.app.config) resolve from ROOT
    for pkg_name in ("nlp", "nlp.hybrid", "nlp.context", "nlp.entity_recognition", "nlp.entity_linking",
                     "nlp.attributes", "nlp.dialogue", "nlp.integration", "nlp.safety", "nlp.worker",
                     "backend", "backend.app", "backend.app.services", "backend.app.safety", "backend.app.knowledge_graph", "backend.app.api", "backend.app.api.v1"):
        pkg = importlib.import_module(pkg_name)
        rel_sub = Path(*pkg_name.split("."))
        snap_dir = SNAP / rel_sub
        root_dir = ROOT / rel_sub
        if hasattr(pkg, "__path__"):
            paths = []
            if snap_dir.is_dir():
                paths.append(str(snap_dir))
            if root_dir.is_dir():
                paths.append(str(root_dir))
            for p in pkg.__path__:
                if p not in paths:
                    paths.append(p)
            pkg.__path__ = paths
    # Clear any already-imported leaf modules under snapshot so snapshot versions are freshly loaded
    for k in list(sys.modules):
        if k.startswith(("nlp.", "backend.")) and (SNAP / (k.replace(".", "/") + ".py")).is_file():
            del sys.modules[k]
    from nlp.hybrid.hybrid_pipeline import HybridMedicalNLPPipeline

    pipe = HybridMedicalNLPPipeline(license_profile="unrestricted", worker_client=None)
    return pipe.analyze(text)


if __name__ == "__main__":
    out = run_frozen_v4_0_d_example()
    print(json.dumps({
        "mode": "FROZEN_V4_0_D_BASELINE_SNAPSHOT",
        "snapshot_verified": True,
        "accepted_evidence": out["accepted_evidence"],
        "extracted_entities": out["extracted_entities"],
    }, indent=2))
