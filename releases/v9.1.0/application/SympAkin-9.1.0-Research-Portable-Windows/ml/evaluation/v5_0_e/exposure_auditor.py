"""Stage 6: Exhaustive Dataset & Split Exposure Register (Section 9)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd

from ml.evaluation.v5_0_e.configuration import ROOT


def build_dataset_exposure_register() -> list[dict[str, Any]]:
    """Construct complete dataset/split exposure table accurately separating untouched, weak, blocked, & exposed partitions."""
    rows: list[dict[str, Any]] = []
    mdr = ROOT / "medical_data_repository"

    # 1. DDXPlus official splits
    rows.extend([
        {
            "dataset_id": "ddxplus", "version": "V2_FROZEN", "original_split": "train", "current_split": "train_fit",
            "records": 923032, "unique_patients": 923032, "license": "unrestricted (CC-BY)",
            "training_exposure": True, "calibration_exposure": False, "development_exposure": True, "previous_eval_exposure": False,
            "fresh_independent_eligible": False, "rationale": "V3.0 Bayesian & V5.0-C primary training split.",
        },
        {
            "dataset_id": "ddxplus", "version": "V2_FROZEN", "original_split": "train", "current_split": "calibration",
            "records": 102570, "unique_patients": 102570, "license": "unrestricted (CC-BY)",
            "training_exposure": False, "calibration_exposure": True, "development_exposure": True, "previous_eval_exposure": False,
            "fresh_independent_eligible": False, "rationale": "Temperature calibration & hyperparameter tuning partition.",
        },
        {
            "dataset_id": "ddxplus", "version": "V2_FROZEN", "original_split": "validate", "current_split": "validate",
            "records": 132448, "unique_patients": 132448, "license": "unrestricted (CC-BY)",
            "training_exposure": False, "calibration_exposure": False, "development_exposure": True, "previous_eval_exposure": True,
            "fresh_independent_eligible": False, "rationale": "Development validation benchmarked in V3.0, V5.0-C, and V5.0-D.",
        },
        {
            "dataset_id": "ddxplus", "version": "V2_FROZEN", "original_split": "test", "current_split": "locked_test_historically_exposed",
            "records": 134529, "unique_patients": 134529, "license": "unrestricted (CC-BY)",
            "training_exposure": False, "calibration_exposure": False, "development_exposure": False, "previous_eval_exposure": True,
            "fresh_independent_eligible": False, "rationale": "Historically evaluated once in V3.0 (Full Top-1=99.602%, Adaptive=97.35%); preserved without claiming fresh independence.",
        },
    ])

    # 2. Clinical & Rare-Disease patient datasets from V5.0-A splits
    sp = pd.read_parquet(mdr / "12_reasoning_v5_0_a" / "splits" / "patient_split_assignments.parquet")
    v5c_exposed = {
        ("nhamcs", "calibration"), ("nhamcs", "validation"), ("nhamcs", "evaluation"),
        ("namcs", "calibration"), ("namcs", "validation"), ("namcs", "evaluation"),
        ("phenopacket_store", "train"), ("phenopacket_store", "calibration"), ("phenopacket_store", "validation"), ("phenopacket_store", "evaluation"),
    }
    for (src, asplit), grp in sp.groupby(["source_dataset_id", "assigned_split"]):
        n_rec = int(len(grp))
        n_pat = int(grp["patient_id"].nunique())
        lic = str(grp["license_profile"].iloc[0])
        exp_flag = str(grp["exposure_status"].iloc[0])
        is_prev_eval = (exp_flag != "ISOLATED_V5_PARTITION") or ((src, asplit) in v5c_exposed)
        is_train = asplit == "train"
        is_cal = asplit == "calibration"
        # Evaluate eligibility cleanly
        if lic == "unverified_quarantine" or src == "mz10":
            fresh = False
            rat = "Quarantined dataset; strictly excluded."
        elif src in ("mddial", "mimic_iv_ed_demo"):
            fresh = False
            rat = "Blocked in V5.0-C (insufficient patient-level classes or exposed benchmark)."
        elif src == "phenopacket_store":
            fresh = False
            rat = "Positive-only case series: fit_phenopacket_conditional_phenotype_model used >=50-case OMIMs across dataset; P(d|x) blocked."
        elif (src, asplit) in v5c_exposed:
            fresh = False
            rat = "V5.0-C 70/10/20 deterministic hash overlapped V5.0-A validation+evaluation splits; treat as development/previously exposed."
        elif asplit == "evaluation" and not is_prev_eval and src in ("scin", "agentclinic", "open_xddx", "uci_dermatology", "uci_z_alizadeh_sani"):
            fresh = True
            rat = "Untouched ISOLATED_V5_PARTITION evaluation split reserved for open-set / challenge / research evaluation."
        else:
            fresh = False
            rat = f"Assigned to non-evaluation split ({asplit}) or exposed prior benchmark ({exp_flag})."

        rows.append({
            "dataset_id": str(src), "version": "V5_0_A_SPLITS", "original_split": str(grp["original_split"].iloc[0]),
            "current_split": str(asplit), "records": n_rec, "unique_patients": n_pat, "license": lic,
            "training_exposure": is_train, "calibration_exposure": is_cal, "development_exposure": asplit == "validation",
            "previous_eval_exposure": is_prev_eval, "fresh_independent_eligible": fresh, "rationale": rat,
        })

    # 3. V4.0-C / V4.0-E NLP splits + Human Review Queue + Semigran-45
    rows.extend([
        {
            "dataset_id": "ner_gold_remediated_v4_0_c", "version": "V4_0_C", "original_split": "test", "current_split": "evaluation",
            "records": 745, "unique_patients": 745, "license": "unrestricted/research",
            "training_exposure": False, "calibration_exposure": False, "development_exposure": False, "previous_eval_exposure": True,
            "fresh_independent_eligible": False, "rationale": "Evaluated in V4.0-E; preserved untouched since V4.0-E (valid regression check).",
        },
        {
            "dataset_id": "semantic_pairs_remediated_v4_0_c", "version": "V4_0_C", "original_split": "test", "current_split": "evaluation",
            "records": 8658, "unique_patients": 8658, "license": "unrestricted/research",
            "training_exposure": False, "calibration_exposure": False, "development_exposure": False, "previous_eval_exposure": True,
            "fresh_independent_eligible": False, "rationale": "Evaluated in V4.0-E; includes 1,277 hard negatives; regression-only.",
        },
        {
            "dataset_id": "human_review_queue_v4_0_b", "version": "V4_0_B", "original_split": "queue", "current_split": "PENDING_HUMAN_REVIEW",
            "records": 750, "unique_patients": 750, "license": "research_only",
            "training_exposure": False, "calibration_exposure": False, "development_exposure": False, "previous_eval_exposure": False,
            "fresh_independent_eligible": False, "rationale": "0/750 items human-reviewed (all PENDING_HUMAN_REVIEW); GATE_57 BLOCKED.",
        },
        {
            "dataset_id": "mz10_heldout_test_quarantine", "version": "V2_FROZEN", "original_split": "test", "current_split": "QUARANTINE",
            "records": 811, "unique_patients": 811, "license": "unverified_quarantine",
            "training_exposure": False, "calibration_exposure": False, "development_exposure": False, "previous_eval_exposure": False,
            "fresh_independent_eligible": False, "rationale": "Quarantined non-permissive corpus; strictly excluded from all evaluation and training.",
        },
    ])
    return rows
