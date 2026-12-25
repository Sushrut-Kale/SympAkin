"""Stages 10 & 11: Patient-Group Split Guards & Leakage Threat Controls (Sections 21, 22)."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from ml.probabilistic_expansion.configuration import load_v5_0_c_config


def assert_no_forbidden_features(feature_names: list[str], cfg: dict[str, Any] | None = None) -> None:
    """Reject target-derived, discharge, billing, and triage leakage columns strictly."""
    c = cfg or load_v5_0_c_config()
    forbidden = [str(f).lower() for f in c.get("forbidden_target_leakage_columns", [])]
    violations: list[str] = []
    for col in feature_names:
        clow = str(col).strip().lower()
        for fpat in forbidden:
            if clow == fpat or clow.startswith(fpat):
                violations.append(col)
    if violations:
        raise ValueError(f"LEAKAGE_VIOLATION: Forbidden target/post-diagnosis features detected: {violations}")


def deterministic_patient_group_split(
    patient_ids: pd.Series | list[str],
    train_frac: float = 0.70,
    cal_frac: float = 0.10,
) -> np.ndarray:
    """Deterministically assign 'train', 'calibration', or 'validation' grouped strictly by original_patient_id."""
    out = np.empty(len(patient_ids), dtype=object)
    t_cut = int(round(train_frac * 1000))
    c_cut = int(round((train_frac + cal_frac) * 1000))
    for i, pid in enumerate(patient_ids):
        h = int(hashlib.sha256(str(pid).encode("utf-8")).hexdigest()[:8], 16) % 1000
        if h < t_cut:
            out[i] = "train"
        elif h < c_cut:
            out[i] = "calibration"
        else:
            out[i] = "validation"
    return out


def verify_group_split_zero_overlap(patient_ids: pd.Series | list[str], splits: np.ndarray) -> dict[str, Any]:
    """Assert zero shared original_patient_id across train, calibration, and validation."""
    df = pd.DataFrame({"pid": [str(p) for p in patient_ids], "sp": splits})
    tr = set(df.loc[df["sp"] == "train", "pid"])
    ca = set(df.loc[df["sp"] == "calibration", "pid"])
    va = set(df.loc[df["sp"] == "validation", "pid"])
    ov_tc = len(tr & ca)
    ov_tv = len(tr & va)
    ov_cv = len(ca & va)
    if ov_tc or ov_tv or ov_cv:
        raise ValueError(f"Split leakage! Overlap counts train-cal={ov_tc}, train-val={ov_tv}, cal-val={ov_cv}")
    return {
        "train_rows": int((splits == "train").sum()),
        "calibration_rows": int((splits == "calibration").sum()),
        "validation_rows": int((splits == "validation").sum()),
        "unique_train_patients": len(tr),
        "unique_cal_patients": len(ca),
        "unique_val_patients": len(va),
        "cross_split_patient_overlap": 0,
    }
