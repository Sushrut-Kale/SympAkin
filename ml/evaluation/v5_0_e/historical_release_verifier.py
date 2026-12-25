"""Stage 2: Exact Historical V4.1 Baseline Recovery from Git Commit 754e04f6 & Multi-Version Frozen Integrity."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any

from ml.evaluation.v5_0_e.configuration import ROOT, load_v5_0_e_config, sha256_file


def recover_exact_v4_1_baseline_snapshot(cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    """Recover ALL 31 files of CONVERSATION_RELEASE_MANIFEST.json verbatim from Git commit 754e04f6 into artifacts snapshot."""
    c = cfg or load_v5_0_e_config()
    commit = str(c["v4_1_recovery_git_commit"])
    snap_dir = ROOT / str(c["v4_1_snapshot_dir"])
    man = json.loads((ROOT / "documentation" / "v4_1" / "CONVERSATION_RELEASE_MANIFEST.json").read_text(encoding="utf-8"))
    expected_map: dict[str, str] = dict(man.get("checksums_sha256") or {})

    recovered: list[dict[str, Any]] = []
    exact_matches = 0
    evolved_live_files: list[str] = []
    failed_recoveries: list[str] = []

    for rel, expected_sha in sorted(expected_map.items()):
        live_p = ROOT / rel
        live_match = live_p.is_file() and sha256_file(live_p) == expected_sha
        if not live_match:
            evolved_live_files.append(rel)

        target_p = snap_dir / rel
        target_p.parent.mkdir(parents=True, exist_ok=True)
        raw_bytes = subprocess.check_output(["git", "show", f"{commit}:{rel}"], cwd=str(ROOT))
        target_p.write_bytes(raw_bytes)
        rec_sha = sha256_file(target_p)
        matched = rec_sha == expected_sha
        if matched:
            exact_matches += 1
        else:
            failed_recoveries.append(rel)
        recovered.append({
            "relative_path": rel,
            "expected_v4_1_sha256": expected_sha,
            "recovered_snapshot_sha256": rec_sha,
            "snapshot_exact_match": matched,
            "live_file_unchanged_since_v4_1": live_match,
        })

    return {
        "recovery_git_commit": commit,
        "snapshot_dir": str(snap_dir.relative_to(ROOT)).replace("\\", "/"),
        "total_manifest_files": len(expected_map),
        "exact_snapshot_matches": exact_matches,
        "all_recovered_exact": exact_matches == len(expected_map) and len(failed_recoveries) == 0,
        "failed_recoveries": failed_recoveries,
        "evolved_live_files_count": len(evolved_live_files),
        "evolved_live_files": evolved_live_files,
        "files": recovered,
    }


def verify_all_frozen_layers() -> dict[str, Any]:
    """Independently check V2 through V5.0-D frozen artifacts & snapshots without mutating manifests."""
    from ml.knowledge_engineering.preflight_and_frozen import verify_all_frozen_artifacts
    hist = verify_all_frozen_artifacts()

    v5a_man = json.loads((ROOT / "documentation" / "v5_0_a" / "REASONING_DATASET_MANIFEST.json").read_text(encoding="utf-8"))["files"]
    v5a_ok = sum(1 for rel, m in v5a_man.items() if (ROOT / rel).is_file() and sha256_file(ROOT / rel) == m["sha256"])

    v5b_reg = json.loads((ROOT / "artifacts" / "association_v5_0_b" / "registry" / "ASSOCIATION_ARTIFACT_REGISTRY.json").read_text(encoding="utf-8"))
    v5b_entries = v5b_reg.get("entries", [])
    v5b_ok = 0
    for ent in v5b_entries:
        bdir = ROOT / "artifacts" / "association_v5_0_b" / "indexes" / f"{ent['license_profile']}_cohort_{ent['supported_cohort']}"
        cks = ent.get("artifact_checksums") or {}
        if cks and all((bdir / f).is_file() and sha256_file(bdir / f) == h for f, h in cks.items()):
            v5b_ok += 1

    v5c_reg = json.loads((ROOT / "documentation" / "v5_0_c" / "PROBABILISTIC_MODEL_REGISTRY.json").read_text(encoding="utf-8"))
    v5c_ok = 0
    v5c_tot = 0
    for m in v5c_reg.get("models", []):
        for rel, sh in (m.get("checksums") or {}).items():
            v5c_tot += 1
            if (ROOT / rel).is_file() and sha256_file(ROOT / rel) == sh:
                v5c_ok += 1

    return {
        "historical_v2_to_v4_1": hist,
        "v5_0_a_files": f"{v5a_ok}/{len(v5a_man)}",
        "v5_0_a_all_ok": v5a_ok == len(v5a_man),
        "v5_0_b_bundles_checked": len(v5b_entries),
        "v5_0_b_bundles_ok": v5b_ok,
        "v5_0_c_artifacts": f"{v5c_ok}/{v5c_tot}",
        "v5_0_c_all_ok": v5c_ok == v5c_tot,
        "all_frozen_ok": bool(hist.get("all_verified") and v5a_ok == len(v5a_man) and v5b_ok == len(v5b_entries) and v5c_ok == v5c_tot),
    }
