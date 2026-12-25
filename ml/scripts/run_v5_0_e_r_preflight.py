"""Run Phase 1 Preflight: Preserve V5.0-E Candidate, Verify Frozen Layers, Reproduce Defects & Emit Preflight Docs."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path("S:/SympAkin")
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ml.evaluation.v5_0_e.historical_release_verifier import verify_all_frozen_layers
from ml.evaluation.v5_0_e_r.preflight_and_reproduction import (
    ensure_v5_0_e_r_dirs,
    preserve_v5_0_e_candidate_snapshot,
    reproduce_all_v5_0_e_defects,
)


def main() -> None:
    dirs = ensure_v5_0_e_r_dirs()
    art, doc = dirs["artifacts"], dirs["docs"]

    frozen = verify_all_frozen_layers()
    pres = preserve_v5_0_e_candidate_snapshot()
    repro = reproduce_all_v5_0_e_defects()

    (art / "manifests" / "frozen_integrity_preflight.json").write_text(json.dumps(frozen, indent=2), encoding="utf-8")
    (art / "manifests" / "v5_0_e_candidate_preservation.json").write_text(json.dumps(pres, indent=2), encoding="utf-8")
    (art / "defect_reproductions" / "original_defects_reproduced.json").write_text(json.dumps(repro, indent=2), encoding="utf-8")

    (doc / "V5_0_E_R_PREFLIGHT_AUDIT.md").write_text(f"""# SYMPAKIN V5.0-E-R Preflight Audit

- **Target Remediation Candidate:** `SYMPAKIN_MULTI_ENGINE_V5_0_E_R_DEV`
- **Preserved Base Candidate:** `{pres['candidate_id']}` (`{pres['exact_snapshot_matches']}/{pres['total_expected']}` exact files preserved prior to modification)
- **Frozen V2..V5.0-B Layers Verified (`all_frozen_ok`):** `{frozen['all_frozen_ok']}`
- **Confirmed Baseline Reproductions Before Edits:**
  - `DEF_01` (CONFIRM polarity override HTTP 200): `reproduced={repro['def_01']['reproduced']}` (`{repro['def_01']['proposed_assertion']} -> {repro['def_01']['recorded_state']}`)
  - `DEF_02` (50ms timeout + 350ms sleep): `reproduced={repro['def_02']['reproduced']}` (`wall_ms={repro['def_02']['observed_caller_wall_ms']} ms`)
  - `DEF_03` (`I dont know` / `reject all` / unsupported): `reproduced={repro['def_03']['reproduced']}` (`unk_q1={repro['def_03']['unknown_answer_q1']} -> q2={repro['def_03']['unknown_answer_q2']}`, `reject_all={repro['def_03']['reject_all_next_state']}`, `unsupported={repro['def_03']['unsupported_init_state']}`)
  - `Spurious E2E Commits Reproduced`: `{repro['spurious_commits_reproduction']['total_incidents']}` incidents logged cleanly.
""", encoding="utf-8")

    (doc / "HISTORICAL_RELEASE_PRESERVATION_REPORT.md").write_text(f"""# Historical Release Preservation Report

- **Original V5.0-E Snapshot Directory:** `{pres['snapshot_dir']}`
- **Exact Bytes Preserved Before Any Modification:** `{pres['exact_snapshot_matches']} / {pres['total_expected']}` (`all_exact={pres['all_exact']}`)
- **V4.1 Historical Snapshot:** `{frozen['historical_v2_to_v4_1']['v4_1_conversation_manifest']}` exact
- **Historical V2 / V3.1 / V4.0-A / V4.0-C / V4.0-D / V4.0-E:** `all_verified={frozen['historical_v2_to_v4_1']['all_verified']}`
""", encoding="utf-8")

    (doc / "FROZEN_ARTIFACT_INTEGRITY_REPORT.md").write_text(f"""# V5.0-E-R Preflight Frozen Artifact Integrity Report

```json
{json.dumps(frozen, indent=2)}
```
""", encoding="utf-8")

    (doc / "ORIGINAL_DEFECT_REPRODUCTION_REPORT.md").write_text(f"""# Original Defect Reproduction Report (Pre-Fix Baseline)

```json
{json.dumps(repro, indent=2)}
```
""", encoding="utf-8")

    print(json.dumps({
        "status": "OK",
        "all_frozen_ok": frozen["all_frozen_ok"],
        "v5_0_e_preserved": f"{pres['exact_snapshot_matches']}/{pres['total_expected']}",
        "def_01_reproduced": repro["def_01"]["reproduced"],
        "def_02_reproduced": repro["def_02"]["reproduced"],
        "def_02_wall_ms": repro["def_02"]["observed_caller_wall_ms"],
        "def_03_reproduced": repro["def_03"]["reproduced"],
        "spurious_commits_reproduced": repro["spurious_commits_reproduction"]["total_incidents"],
    }, indent=2))


if __name__ == "__main__":
    main()
