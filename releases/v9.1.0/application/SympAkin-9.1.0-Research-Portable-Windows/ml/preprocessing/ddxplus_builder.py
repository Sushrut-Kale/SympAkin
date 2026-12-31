"""Memory-bounded DDXPlus sparse matrix & vocabulary builder with strict split isolation."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import duckdb
import numpy as np
import pyarrow.parquet as pq
from scipy import sparse

ROOT = Path(r"S:\SympAkin")
DATA_REPO = ROOT / "medical_data_repository"
STD_DIR = DATA_REPO / "04_standardized"
EXT_DDX = list((DATA_REPO / "03_extracted" / "ddxplus").rglob("release_conditions.json"))[0].parent
CACHE_DIR = ROOT / "artifacts" / "cache" / "ddxplus_prepared"

sys.path.insert(0, str(ROOT))
from ml.preprocessing.leakage_prevention import LockedSplitGuard  # noqa: E402


def build_ddxplus_metadata() -> dict[str, Any]:
    """Load official DDXPlus evidence & condition schemas plus verified ICD10/MONDO display names."""
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    meta_path = CACHE_DIR / "ddxplus_metadata.json"

    evs = json.loads((EXT_DDX / "release_evidences.json").read_text(encoding="utf-8"))
    conds = json.loads((EXT_DDX / "release_conditions.json").read_text(encoding="utf-8"))

    con = duckdb.connect()
    dx_rows = con.execute(
        f"""
        SELECT DISTINCT p.diagnosis_id, COALESCE(d.canonical_name, p.diagnosis_id) AS name
        FROM read_parquet('{(STD_DIR / "patients" / "ddxplus_patients.parquet").as_posix()}') p
        LEFT JOIN (
            SELECT disease_id, MIN(canonical_name) AS canonical_name
            FROM read_parquet('{(DATA_REPO / "05_integrated" / "unrestricted" / "diseases.parquet").as_posix()}')
            GROUP BY 1
        ) d ON p.diagnosis_id = d.disease_id
        ORDER BY 1
        """
    ).fetchall()

    # Discover all binary + categorical/multi-choice evidence tokens ONLY from 'train_fit' patients!
    train_tokens = con.execute(
        f"""
        SELECT DISTINCT
            e.symptom_id,
            COALESCE(e.severity, e.anatomical_location, '') AS val_token
        FROM read_parquet('{(STD_DIR / "patient_evidence" / "ddxplus_evidence.parquet").as_posix()}') e
        JOIN read_parquet('{(STD_DIR / "patients" / "ddxplus_patients.parquet").as_posix()}') p
          ON e.patient_id = p.patient_id
        WHERE p.original_split = 'train'
          AND abs(hash(p.patient_id)) % 10 != 0
        ORDER BY 1, 2
        """
    ).fetchall()

    age_stats = con.execute(
        f"""
        SELECT AVG(age), STDDEV(age)
        FROM read_parquet('{(STD_DIR / "patients" / "ddxplus_patients.parquet").as_posix()}')
        WHERE original_split = 'train' AND abs(hash(patient_id)) % 10 != 0
        """
    ).fetchone()
    con.close()

    # Build unified evidence-token vocabulary (fitted strictly on train_fit + official 223 binary defs)
    vocab_tokens: list[str] = []
    seen_tok: set[str] = set()
    for eid in sorted(evs.keys()):
        if evs[eid].get("data_type") == "B":
            if eid not in seen_tok:
                vocab_tokens.append(eid)
                seen_tok.add(eid)
    for sid, val in train_tokens:
        tok = f"{sid}@{val}" if val else sid
        if tok not in seen_tok:
            vocab_tokens.append(tok)
            seen_tok.add(tok)

    # Map condition metadata cleanly
    icd_to_cond = {}
    for _, cobj in conds.items():
        icd = str(cobj.get("icd10-id", "")).upper().replace(".", "")
        if icd:
            icd_to_cond[icd] = {
                "name_eng": cobj.get("cond-name-eng"),
                "severity": cobj.get("severity"),
            }

    diseases = []
    for idx, (did, cname) in enumerate(dx_rows):
        short_icd = did.replace("ICD10CM:", "").replace(".", "")
        cinfo = icd_to_cond.get(short_icd, {})
        diseases.append(
            {
                "index": idx,
                "disease_id": did,
                "canonical_name": cinfo.get("name_eng") or cname,
                "severity": cinfo.get("severity"),
            }
        )

    evidence_questions = {}
    for eid, eobj in evs.items():
        evidence_questions[eid] = {
            "question_en": eobj.get("question_en"),
            "data_type": eobj.get("data_type"),
            "is_antecedent": bool(eobj.get("is_antecedent", False)),
            "default_value": eobj.get("default_value"),
            "possible_values": eobj.get("possible-values", []),
            "value_meaning": {k: (v.get("en") if isinstance(v, dict) else v) for k, v in (eobj.get("value_meaning") or {}).items()},
        }

    meta = {
        "diseases": diseases,
        "disease_to_idx": {d["disease_id"]: d["index"] for d in diseases},
        "vocab_tokens": vocab_tokens,
        "token_to_idx": {t: i for i, t in enumerate(vocab_tokens)},
        "base_evidences": sorted(evs.keys()),
        "base_evidence_to_idx": {e: i for i, e in enumerate(sorted(evs.keys()))},
        "evidence_questions": evidence_questions,
        "age_mean_train_fit": float(age_stats[0]),
        "age_std_train_fit": float(age_stats[1]),
    }
    meta_path.write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return meta


def build_split_arrays(
    split_name: str,
    guard: LockedSplitGuard,
    purpose: str,
    meta: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Stream a single permitted split ('train_fit', 'calibration', 'validate', or locked 'test') into CSR + metadata."""
    norm = split_name.strip().lower()
    raw_split = "train" if norm in ("train_fit", "calibration") else norm
    guard.assert_split_allowed(raw_split, purpose)

    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    if meta is None:
        meta_p = CACHE_DIR / "ddxplus_metadata.json"
        meta = json.loads(meta_p.read_text(encoding="utf-8")) if meta_p.exists() else build_ddxplus_metadata()

    out_npz = CACHE_DIR / f"{norm}_sparse.npz"
    out_meta = CACHE_DIR / f"{norm}_meta.npz"
    if out_npz.exists() and out_meta.exists():
        X = sparse.load_npz(out_npz)
        m = np.load(out_meta, allow_pickle=True)
        return {
            "X": X,
            "y": m["y"],
            "age": m["age"],
            "sex_m": m["sex_m"],
            "init_ev_idx": m["init_ev_idx"],
            "patient_ids": m["patient_ids"],
        }

    if norm == "train_fit":
        where_clause = "p.original_split = 'train' AND abs(hash(p.patient_id)) % 10 != 0"
    elif norm == "calibration":
        where_clause = "p.original_split = 'train' AND abs(hash(p.patient_id)) % 10 = 0"
    elif norm in ("validate", "test"):
        where_clause = f"p.original_split = '{norm}'"
    else:
        raise ValueError(f"Unknown split_name: {split_name}")

    con = duckdb.connect()
    pats = con.execute(
        f"""
        SELECT patient_id, diagnosis_id, COALESCE(age, {meta['age_mean_train_fit']}) AS age,
               CASE WHEN sex = 'M' THEN 1 ELSE 0 END AS sex_m,
               initial_symptom_id
        FROM read_parquet('{(STD_DIR / "patients" / "ddxplus_patients.parquet").as_posix()}') p
        WHERE {where_clause}
        ORDER BY patient_id
        """
    ).fetchall()

    n = len(pats)
    pat_idx = {r[0]: i for i, r in enumerate(pats)}
    dx_map = meta["disease_to_idx"]
    base_map = meta["base_evidence_to_idx"]
    y = np.array([dx_map[r[1]] for r in pats], dtype=np.int32)
    age = np.array([float(r[2]) for r in pats], dtype=np.float32)
    sex_m = np.array([int(r[3]) for r in pats], dtype=np.int8)
    init_ev_idx = np.array([base_map.get(r[4], -1) for r in pats], dtype=np.int32)
    patient_ids = np.array([r[0] for r in pats], dtype=object)

    # Stream evidence joins into CSR index arrays
    tok_map = meta["token_to_idx"]
    cur = con.execute(
        f"""
        SELECT e.patient_id, e.symptom_id, COALESCE(e.severity, e.anatomical_location, '') AS val_token
        FROM read_parquet('{(STD_DIR / "patient_evidence" / "ddxplus_evidence.parquet").as_posix()}') e
        JOIN read_parquet('{(STD_DIR / "patients" / "ddxplus_patients.parquet").as_posix()}') p
          ON e.patient_id = p.patient_id
        WHERE {where_clause}
        """
    )
    row_chunks: list[np.ndarray] = []
    col_chunks: list[np.ndarray] = []
    while True:
        batch = cur.fetchmany(500_000)
        if not batch:
            break
        r_idx = []
        c_idx = []
        for pid, sid, val in batch:
            ri = pat_idx.get(pid)
            if ri is None:
                continue
            tok = f"{sid}@{val}" if val else sid
            ci = tok_map.get(tok)
            if ci is not None:
                r_idx.append(ri)
                c_idx.append(ci)
        if r_idx:
            row_chunks.append(np.array(r_idx, dtype=np.int32))
            col_chunks.append(np.array(c_idx, dtype=np.int32))
    con.close()

    rows_all = np.concatenate(row_chunks) if row_chunks else np.empty(0, dtype=np.int32)
    cols_all = np.concatenate(col_chunks) if col_chunks else np.empty(0, dtype=np.int32)
    vals_all = np.ones(len(rows_all), dtype=np.uint8)
    X = sparse.csr_matrix((vals_all, (rows_all, cols_all)), shape=(n, len(meta["vocab_tokens"])), dtype=np.uint8)
    X.sum_duplicates()
    X.data[:] = 1  # strictly binary token activation indicators

    sparse.save_npz(out_npz, X)
    np.savez(out_meta, y=y, age=age, sex_m=sex_m, init_ev_idx=init_ev_idx, patient_ids=patient_ids)
    return {
        "X": X,
        "y": y,
        "age": age,
        "sex_m": sex_m,
        "init_ev_idx": init_ev_idx,
        "patient_ids": patient_ids,
    }


if __name__ == "__main__":
    g = LockedSplitGuard(allow_locked_test=False)
    m = build_ddxplus_metadata()
    print(f"Vocab size={len(m['vocab_tokens'])}, Pathologies={len(m['diseases'])}, age_mean={m['age_mean_train_fit']:.2f}")
    for sp, purp in [("train_fit", "train"), ("calibration", "calibrate"), ("validate", "validate")]:
        d = build_split_arrays(sp, g, purp, meta=m)
        print(f"  Built {sp}: X={d['X'].shape}, nnz={d['X'].nnz:,}")
