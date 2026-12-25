"""Stage 9b & 10: Feature Registry, Missingness-Safe Vectorization & Pre-Diagnosis Enforcement (Sections 19, 20)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from scipy import sparse

from ml.probabilistic_expansion.configuration import connect_bounded_duckdb, load_v5_0_c_config
from ml.probabilistic_expansion.label_harmonizer import (
    NAMCS_TOP3_ICD,
    NHAMCS_TOP13_ICD,
    harmonize_namcs_label,
    harmonize_nhamcs_label,
)
from ml.probabilistic_expansion.split_guard import (
    assert_no_forbidden_features,
    deterministic_patient_group_split,
    verify_group_split_zero_overlap,
)


AGE_EDGES = np.array([0.0, 5.0, 18.0, 40.0, 65.0, 200.0], dtype=np.float32)


def _extract_vital_flags_and_missing(vitals_json: pd.Series) -> tuple[np.ndarray, list[str]]:
    """Convert ED/clinic vitals into clinically bounded indicators + EXPLICIT missingness masks (never imputing normal!)."""
    names = [
        "vit_fever_ge100_4f",
        "vit_tachycardia_gt100",
        "vit_tachypnea_gt22",
        "vit_hypoxia_spo2_lt95",
        "vit_sbp_ge140",
        "vit_sbp_lt90",
        "vit_temp_missing",
        "vit_hr_missing",
        "vit_rr_missing",
        "vit_spo2_missing",
        "vit_bp_missing",
    ]
    mat = np.zeros((len(vitals_json), len(names)), dtype=np.float32)
    for i, raw in enumerate(vitals_json):
        obj: dict[str, Any] = {}
        if raw is not None and isinstance(raw, str) and raw.strip().startswith("{"):
            try:
                obj = json.loads(raw)
            except Exception:
                obj = {}
        t = obj.get("temp_f")
        hr = obj.get("hr")
        rr = obj.get("rr")
        sbp = obj.get("sbp")
        spo2 = obj.get("spo2")

        if t is None or float(t) <= 0:
            mat[i, 6] = 1.0
        elif float(t) >= 100.4:
            mat[i, 0] = 1.0

        if hr is None or float(hr) <= 0:
            mat[i, 7] = 1.0
        elif float(hr) > 100.0:
            mat[i, 1] = 1.0

        if rr is None or float(rr) <= 0:
            mat[i, 8] = 1.0
        elif float(rr) > 22.0:
            mat[i, 2] = 1.0

        if spo2 is None or float(spo2) <= 0:
            mat[i, 9] = 1.0
        elif float(spo2) < 95.0:
            mat[i, 3] = 1.0

        if sbp is None or float(sbp) <= 0:
            mat[i, 10] = 1.0
        else:
            if float(sbp) >= 140.0:
                mat[i, 4] = 1.0
            if float(sbp) < 90.0:
                mat[i, 5] = 1.0
    return mat, names


def build_cdc_encounter_dataset(
    source_name: str,
    cfg: dict[str, Any] | None = None,
    min_rfv_train_df: int = 10,
    shared_rfv_vocab: list[str] | None = None,
) -> dict[str, Any]:
    """Build harmonized pre-diagnosis sparse encounter matrices for 'nhamcs' or 'namcs' with zero target leakage."""
    assert source_name in ("nhamcs", "namcs")
    c = cfg or load_v5_0_c_config()
    mdr = Path(c["mdr_dir"])
    con = connect_bounded_duckdb(c)
    pp_u = (mdr / "05_integrated" / "unrestricted" / "patients.parquet").as_posix()
    pe_u = (mdr / "05_integrated" / "unrestricted" / "patient_evidence.parquet").as_posix()

    # Select ONLY pre-diagnosis fields (NEVER select triage_label, discharge, or diagnosis_status as features!)
    pats_df = con.execute(
        f"""
        SELECT patient_id, original_patient_id, encounter_id, age, sex, vital_signs, diagnosis_id
        FROM read_parquet('{pp_u}')
        WHERE source_dataset_id='{source_name}' AND diagnosis_id IS NOT NULL
        ORDER BY patient_id
        """
    ).fetch_df()
    evs_df = con.execute(
        f"""
        SELECT patient_id, symptom_id, presence_status
        FROM read_parquet('{pe_u}')
        WHERE source_dataset_id='{source_name}'
        """
    ).fetch_df()
    con.close()

    splits = deterministic_patient_group_split(pats_df["original_patient_id"])
    split_audit = verify_group_split_zero_overlap(pats_df["original_patient_id"], splits)

    classes = (NHAMCS_TOP13_ICD + ["OTHER_ED_DIAGNOSIS"]) if source_name == "nhamcs" else (NAMCS_TOP3_ICD + ["OTHER_AMB_DIAGNOSIS"])
    cls_to_i = {cl: i for i, cl in enumerate(classes)}
    lab_fn = harmonize_nhamcs_label if source_name == "nhamcs" else harmonize_namcs_label
    y = np.array([cls_to_i[lab_fn(d)] for d in pats_df["diagnosis_id"]], dtype=np.int32)

    pid_to_row = {str(p): i for i, p in enumerate(pats_df["patient_id"])}
    train_mask = splits == "train"

    # Fit RFV vocabulary strictly on training encounters ONLY!
    if shared_rfv_vocab is not None:
        rfv_vocab = list(shared_rfv_vocab)
    else:
        tr_pids = set(pats_df.loc[train_mask, "patient_id"].astype(str))
        tr_evs = evs_df[evs_df["patient_id"].astype(str).isin(tr_pids) & (evs_df["presence_status"] == "PRESENT")]
        vc = tr_evs["symptom_id"].astype(str).value_counts()
        rfv_vocab = sorted(vc[vc >= min_rfv_train_df].index.tolist())

    demo_cols = [f"age_bin_{b}" for b in range(6)] + ["age_missing", "sex_m", "sex_f", "sex_other", "pain_present", "pain_absent", "pain_missing"]
    vit_mat, vit_cols = _extract_vital_flags_and_missing(pats_df["vital_signs"])
    feat_names = [f"rfv::{s}" for s in rfv_vocab] + demo_cols + vit_cols
    assert_no_forbidden_features(feat_names, c)

    n = len(pats_df)
    n_rfv = len(rfv_vocab)
    rfv_to_j = {s: j for j, s in enumerate(rfv_vocab)}

    rows_idx, cols_idx, vals = [], [], []
    pain_state: dict[int, str] = {}
    for pid, sid, pst in zip(evs_df["patient_id"], evs_df["symptom_id"], evs_df["presence_status"]):
        ri = pid_to_row.get(str(pid))
        if ri is None:
            continue
        s_str = str(sid)
        p_str = str(pst)
        if s_str == "CLINICAL:PAIN_SCORE":
            pain_state[ri] = p_str
        elif p_str == "PRESENT" and s_str in rfv_to_j:
            rows_idx.append(ri)
            cols_idx.append(rfv_to_j[s_str])
            vals.append(1.0)

    X_rfv = sparse.csr_matrix((vals, (rows_idx, cols_idx)), shape=(n, n_rfv), dtype=np.float32)
    X_rfv.data[:] = 1.0  # Duplicate symptom invariance inside single encounter!

    demo_mat = np.zeros((n, len(demo_cols)), dtype=np.float32)
    for i, (age_v, sex_v) in enumerate(zip(pats_df["age"], pats_df["sex"])):
        if age_v is None or pd.isna(age_v):
            demo_mat[i, 6] = 1.0
        else:
            b = int(np.searchsorted(AGE_EDGES[1:-1], float(age_v), side="right"))
            demo_mat[i, min(5, max(0, b))] = 1.0
        sv = str(sex_v or "").upper()
        if sv == "M":
            demo_mat[i, 7] = 1.0
        elif sv == "F":
            demo_mat[i, 8] = 1.0
        else:
            demo_mat[i, 9] = 1.0
        pst = pain_state.get(i, "MISSING")
        if pst == "PRESENT":
            demo_mat[i, 10] = 1.0
        elif pst == "ABSENT":
            demo_mat[i, 11] = 1.0
        else:
            demo_mat[i, 12] = 1.0

    X = sparse.hstack([X_rfv, sparse.csr_matrix(demo_mat), sparse.csr_matrix(vit_mat)], format="csr", dtype=np.float32)
    return {
        "source_name": source_name,
        "X": X,
        "y": y,
        "classes": classes,
        "splits": splits,
        "split_audit": split_audit,
        "feature_names": feat_names,
        "rfv_vocab": rfv_vocab,
        "ages": pats_df["age"].to_numpy(dtype=np.float32),
        "sexes": pats_df["sex"].astype(str).to_numpy(),
        "raw_dx": pats_df["diagnosis_id"].astype(str).to_numpy(),
        "patient_ids": pats_df["original_patient_id"].astype(str).to_numpy(),
    }
