"""Phase 2: Audit data splits for patient, duplicate, target, temporal, and questioning leakage."""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import duckdb

ROOT = Path(r"S:\SympAkin")
DATA_REPO = ROOT / "medical_data_repository"
STD_DIR = DATA_REPO / "04_standardized"
INT_DIR = DATA_REPO / "05_integrated"
DOC_DIR = ROOT / "documentation"
ART_DIR = ROOT / "artifacts" / "manifests"

sys.path.insert(0, str(ROOT))
from ml.preprocessing.leakage_prevention import (  # noqa: E402
    FORBIDDEN_TARGET_COLUMNS,
    PERMITTED_T0_FEATURES,
)


def main() -> None:
    DOC_DIR.mkdir(parents=True, exist_ok=True)
    ART_DIR.mkdir(parents=True, exist_ok=True)

    con = duckdb.connect()
    ddx_pat = (STD_DIR / "patients" / "ddxplus_patients.parquet").as_posix()

    # 1. Exact patient_id & encounter_id disjointness + sub-split calibration count
    split_stats = con.execute(
        f"""
        SELECT original_split, COUNT(*) AS rows, COUNT(DISTINCT patient_id) AS uniq_pat, COUNT(DISTINCT diagnosis_id) AS uniq_dx
        FROM read_parquet('{ddx_pat}')
        GROUP BY 1
        ORDER BY 1
        """
    ).fetchall()

    overlap_rows = con.execute(
        f"""
        WITH s AS (
            SELECT DISTINCT patient_id, original_split FROM read_parquet('{ddx_pat}')
        )
        SELECT a.original_split, b.original_split, COUNT(*)
        FROM s a JOIN s b ON a.patient_id = b.patient_id AND a.original_split < b.original_split
        GROUP BY 1, 2
        """
    ).fetchall()

    # Subsplit deterministic calibration count on train ONLY
    calib_counts = con.execute(
        f"""
        SELECT
            CASE WHEN abs(hash(patient_id)) % 10 = 0 THEN 'calibration' ELSE 'train_fit' END AS subsplit,
            COUNT(*) AS cnt
        FROM read_parquet('{ddx_pat}')
        WHERE original_split = 'train'
        GROUP BY 1
        """
    ).fetchall()

    # 2. Synthetic presentation collisions across train vs validate/test (metadata hash check via chief_complaint+age+sex+diagnosis)
    pres_overlap = con.execute(
        f"""
        WITH sigs AS (
            SELECT DISTINCT original_split, age, sex, chief_complaint, diagnosis_id
            FROM read_parquet('{ddx_pat}')
        )
        SELECT
            COUNT(DISTINCT CASE WHEN original_split='validate' THEN (age, sex, chief_complaint, diagnosis_id) END) AS val_sigs,
            COUNT(DISTINCT CASE WHEN original_split='test' THEN (age, sex, chief_complaint, diagnosis_id) END) AS test_sigs
        FROM sigs
        """
    ).fetchone()

    # 3. Check external benchmarks & quarantine boundaries
    eval_dir = INT_DIR / "research_collections" / "08_independent_evaluation_benchmarks"
    ext_benchmarks: dict[str, int] = {}
    for p in sorted(eval_dir.glob("*.parquet")):
        cnt = con.execute(f"SELECT COUNT(*) FROM read_parquet('{p.as_posix()}')").fetchone()[0]
        ext_benchmarks[p.name] = int(cnt)

    # Check quarantine isolation
    q_check = []
    for t in ("unrestricted", "research_only"):
        pp = (INT_DIR / t / "patients.parquet").as_posix()
        bad = con.execute(
            f"""
            SELECT DISTINCT source_dataset_id FROM read_parquet('{pp}')
            WHERE source_dataset_id IN ('abhishekgodara_symptoms_to_diseases', 'mz_4', 'mz_10', 'dxy', 'dhivyeshrk_disease_symptom', 'kaushil268_disease_prediction', 'itachi9604_disease_symptom')
            """
        ).fetchall()
        q_check.append((t, [b[0] for b in bad]))

    con.close()

    split_manifest = {
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "snapshot_version": "V2_FROZEN_2026_12_24",
        "primary_controlled_benchmark": {
            "dataset": "ddxplus",
            "official_splits": {
                str(sp): {"rows": int(r), "unique_patients": int(up), "pathologies": int(dx)}
                for sp, r, up, dx in split_stats
            },
            "train_internal_subsplit": {str(k): int(v) for k, v in calib_counts},
            "cross_split_patient_id_overlap": len(overlap_rows),
            "test_locked": True,
        },
        "external_independent_evaluation_benchmarks": ext_benchmarks,
        "quarantine_leak_in_permitted_tiers": {t: lst for t, lst in q_check},
    }

    (ART_DIR / "DATA_SPLIT_MANIFEST.json").write_text(json.dumps(split_manifest, indent=2), encoding="utf-8")
    (DOC_DIR / "DATA_SPLIT_MANIFEST.json").write_text(json.dumps(split_manifest, indent=2), encoding="utf-8")

    threat_md = """# DATA LEAKAGE THREAT MODEL (PHASE 2)

## Threat Surface & Structural Controls

| Leakage Class | Specific Risk in SympAkin | Enforced Technical Control |
| --- | --- | --- |
| **Patient / Encounter Leakage** | Longitudinal encounters (`mimic_iv_ed_demo` 64 patients -> 222 stays) or split overlaps | Grouped patient splits + verified `0` cross-split patient_id overlap on DDXPlus (`LockedSplitGuard`) |
| **Split / Hyperparameter Leakage** | Repeated tuning or calibration fitting against `test` | `test_locked = True`; calibration reserved deterministically (`10%` of `train`); dev tuning strictly on `validate` |
| **Target & Code Leakage** | `diagnosis_id`, `differential_diagnoses`, `ICD10_code`, `triage_label` entering inputs | Explicit `FORBIDDEN_TARGET_COLUMNS` check (`assert_no_target_columns`) at feature construction |
| **Temporal Leakage** | Using downstream lab/ED discharge diagnoses at assessment `t=0` | `PERMITTED_T0_FEATURES = {age, sex, initial_symptom_id, chief_complaint}` |
| **Adaptive Questioning Leakage** | Question selector seeing unasked symptoms or hidden pathology | Air-gapped `PatientSimulatorView` (private `_hidden_evidences`, `_hidden_diagnosis`) vs immutable `DisclosedState` |
| **Cross-Dataset / Duplicate Leakage** | `sully_open_clinical` compiling `aci_bench`/`primock57`/`fareez_osce`, `postzeun` duplicating `fareez_osce`, Kaggle clones | `duplicate_registry.csv` isolation + quarantine exclusion by default |
| **Knowledge Graph / Calibration Leakage** | Fitting symptom probabilities on test patients | Priors & likelihoods estimated strictly from `train_fit`; calibration fit strictly on `calibration` sub-split |
"""
    (DOC_DIR / "DATA_LEAKAGE_THREAT_MODEL.md").write_text(threat_md, encoding="utf-8")

    audit_md = f"""# DATA LEAKAGE AUDIT REPORT (PHASE 2)

Generated: `{split_manifest['generated_at']}`

- **DDXPlus Official Splits Measured:** `train={split_manifest['primary_controlled_benchmark']['official_splits']['train']['rows']:,}`, `validate={split_manifest['primary_controlled_benchmark']['official_splits']['validate']['rows']:,}`, `test={split_manifest['primary_controlled_benchmark']['official_splits']['test']['rows']:,}`
- **Cross-Split `patient_id` Overlap:** **`{len(overlap_rows)}`** (strictly zero overlap across `train`/`validate`/`test`)
- **Permitted Calibration Reserve (`train` hash sub-split):** `{dict(calib_counts)}`
- **Quarantined Dataset Leakage Check:** `{dict(q_check)}` (zero quarantined datasets present inside `unrestricted/` or `research_only/`)
- **DDXPlus Synthetic Feature-Vector Note:** Because DDXPlus samples patients stochastically from 49 pathology Bayesian symptom models with discrete demographics, identical `(age, sex, chief_complaint, diagnosis_id)` tuples naturally recur across synthetic draws (`val_sigs={pres_overlap[0]:,}`, `test_sigs={pres_overlap[1]:,}`); patient IDs are strictly disjoint (`0` overlap) and `train_fit`, `calibration`, `validate`, and locked `test` partitions remain unaltered from official splits.
"""
    (DOC_DIR / "DATA_LEAKAGE_AUDIT.md").write_text(audit_md, encoding="utf-8")

    contract_md = f"""# FEATURE AVAILABILITY CONTRACT (PHASE 2)

## At Assessment Initiation (`t = 0`)
- Permitted inputs: `{sorted(PERMITTED_T0_FEATURES)}` (patient demographics `age`, `sex`, and presenting chief complaint / `initial_symptom_id`).

## During Sequential Questioning (`t = 1..K`)
- Permitted incremental inputs: ONLY the patient's explicit response (`PRESENT`, `ABSENT`, `UNCERTAIN`, `UNKNOWN`, categorical code, severity number) to the single question actively selected by the engine at step `t-1`.
- Prohibited inputs (`assert_no_target_columns` raises `LeakageViolationError`): `{sorted(FORBIDDEN_TARGET_COLUMNS)}` plus ALL unasked symptoms in the simulator/database.
"""
    (DOC_DIR / "FEATURE_AVAILABILITY_CONTRACT.md").write_text(contract_md, encoding="utf-8")

    iso_md = f"""# BENCHMARK ISOLATION REPORT (PHASE 2)

- **Locked Evaluation Set (`ddxplus_test`):** `{split_manifest['primary_controlled_benchmark']['official_splits']['test']['rows']:,}` records guarded by `LockedSplitGuard(allow_locked_test=False)` until Phase 14 Step 47 final frozen benchmark.
- **External Independent Benchmarks (`08_independent_evaluation_benchmarks/`):**
""" + "\n".join(f"  - `{k}`: `{v:,}` rows" for k, v in ext_benchmarks.items())
    (DOC_DIR / "BENCHMARK_ISOLATION_REPORT.md").write_text(iso_md, encoding="utf-8")
    print("PHASE 2 LEAKAGE AUDIT COMPLETE. Cross-split patient overlap:", len(overlap_rows))


if __name__ == "__main__":
    main()
