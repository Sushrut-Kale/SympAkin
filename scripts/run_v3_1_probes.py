"""V3.1 Independent Probes: Snapshot Integrity, Exact Duplicate Vector Overlap, EIG Brute-Force Parity, & Chest V-Codes."""

from __future__ import annotations

import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

import duckdb
import numpy as np
import pyarrow.parquet as pq
from scipy import sparse

ROOT = Path(r"S:\SympAkin")
DATA_REPO = ROOT / "medical_data_repository"
SNAP_PATH = ROOT / "artifacts" / "snapshot_v2_frozen" / "DATASET_VERSION_MANIFEST.json"
CACHE_DIR = ROOT / "artifacts" / "cache" / "ddxplus_prepared"
OUT_PATH = ROOT / "documentation" / "v3_1" / "_v3_1_probe_metrics.json"
sys.path.insert(0, str(ROOT))

from backend.app.inference.math_engine import expected_information_gain_binary_batch, shannon_entropy_bits  # noqa: E402


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while chunk := f.read(4 * 1024 * 1024):
            h.update(chunk)
    return h.hexdigest()


def hash_csr_rows(X: sparse.csr_matrix, age: np.ndarray, sex_m: np.ndarray) -> np.ndarray:
    """Compute exact 64-bit hashes for each patient's full (symptom_indices, age, sex) vector."""
    indptr = X.indptr
    indices = X.indices
    out = np.empty(X.shape[0], dtype=np.uint64)
    for i in range(X.shape[0]):
        cols = indices[indptr[i] : indptr[i + 1]]
        # Fast deterministic xx/blake2b 64-bit digest over exact indices + age + sex
        h = hashlib.blake2b(digest_size=8)
        h.update(cols.tobytes())
        h.update(np.int32(int(round(float(age[i])))).tobytes())
        h.update(np.int8(sex_m[i]).tobytes())
        out[i] = int.from_bytes(h.digest(), "little")
    return out


def brute_force_binary_eig(post: np.ndarray, p_yes_mat: np.ndarray) -> np.ndarray:
    """Slow independent reference calculation directly implementing IG(Q) = H(D) - sum P(a|E) H(D|E,a)."""
    h_d = shannon_entropy_bits(post)
    out = []
    for m in range(p_yes_mat.shape[0]):
        py_vec = np.clip(p_yes_mat[m], 1e-12, 1.0 - 1e-12)
        p_yes = float(np.sum(post * py_vec))
        p_no = float(np.sum(post * (1.0 - py_vec)))
        h_yes = shannon_entropy_bits((post * py_vec) / p_yes) if p_yes > 1e-12 else 0.0
        h_no = shannon_entropy_bits((post * (1.0 - py_vec)) / p_no) if p_no > 1e-12 else 0.0
        out.append(max(0.0, h_d - (p_yes * h_yes + p_no * h_no)))
    return np.array(out, dtype=np.float64)


def main() -> None:
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    snap = json.loads(SNAP_PATH.read_text(encoding="utf-8"))

    # 1. Verify all 62 hashed manifest entries exist & check sizes + SHA256 for files <= 500MB (or all 62!)
    missing_files = []
    size_mismatches = []
    sha_verified = 0
    sha_mismatches = []
    for item in snap["checksum_verified_files"]:
        fp = ROOT / item["path"]
        if not fp.exists():
            missing_files.append(item["path"])
            continue
        if fp.stat().st_size != item["size_bytes"]:
            size_mismatches.append(item["path"])
        # Re-verify SHA256 of ALL non-multi-GB files + check existence/size/rowcount of large ones
        if fp.suffix == ".parquet":
            meta_pq = pq.read_metadata(fp)
            if "num_rows" in item and int(meta_pq.num_rows) != int(item["num_rows"]):
                size_mismatches.append(f"{item['path']}:rows")
        if fp.stat().st_size <= 1_500_000_000:
            if sha256_file(fp) != item["sha256"]:
                sha_mismatches.append(item["path"])
            else:
                sha_verified += 1

    # Check actual training/runtime dependencies omitted from V3.0 62-file manifest
    runtime_deps = [
        "medical_data_repository/04_standardized/patients/ddxplus_patients.parquet",
        "medical_data_repository/04_standardized/patient_evidence/ddxplus_evidence.parquet",
        "medical_data_repository/04_standardized/medical_terminology/ontology_symptoms.parquet",
        "medical_data_repository/03_extracted/ddxplus/figshare/release_conditions.json",
        "medical_data_repository/03_extracted/ddxplus/figshare/release_evidences.json",
    ]
    manifest_paths = {it["path"] for it in snap["checksum_verified_files"]}
    omitted_runtime_deps = [p for p in runtime_deps if p not in manifest_paths and (ROOT / p).exists()]

    # 2. Exact full sparse vector duplicate check across DDXPlus splits
    split_hashes = {}
    split_sizes = {}
    for sp in ("train_fit", "calibration", "validate", "test"):
        X = sparse.load_npz(CACHE_DIR / f"{sp}_sparse.npz")
        m = np.load(CACHE_DIR / f"{sp}_meta.npz", allow_pickle=True)
        h_arr = hash_csr_rows(X, m["age"], m["sex_m"])
        split_hashes[sp] = (h_arr, m["y"])
        split_sizes[sp] = int(X.shape[0])

    tr_set = set(split_hashes["train_fit"][0].tolist())
    tr_pair_set = set(zip(split_hashes["train_fit"][0].tolist(), split_hashes["train_fit"][1].tolist()))

    dup_stats = {}
    for sp in ("train_fit", "calibration", "validate", "test"):
        h_arr, y_arr = split_hashes[sp]
        u_within = len(set(h_arr.tolist()))
        in_tr_feat = sum(1 for hv in h_arr.tolist() if hv in tr_set)
        in_tr_pair = sum(1 for hv, yv in zip(h_arr.tolist(), y_arr.tolist()) if (hv, int(yv)) in tr_pair_set)
        dup_stats[sp] = {
            "total_rows": len(h_arr),
            "unique_full_feature_vectors": u_within,
            "identical_feature_vector_in_train_fit": in_tr_feat,
            "identical_feature_and_dx_in_train_fit": in_tr_pair,
            "pct_exact_vector_match_in_train_fit": round(100.0 * in_tr_feat / len(h_arr), 2),
        }

    # Check single-symptom uniqueness / discriminability in DDXPlus why 99.6% is structurally achieved
    meta = json.loads((CACHE_DIR / "ddxplus_metadata.json").read_text(encoding="utf-8"))
    X_val = sparse.load_npz(CACHE_DIR / "validate_sparse.npz")
    mean_nnz_val = float(X_val.nnz / X_val.shape[0])

    # Extract E_55 pain locations mentioning chest/thorax/breastbone/rib/sternum
    e55_vm = meta["evidence_questions"]["E_55"]["value_meaning"]
    chest_v_codes = {
        k: v for k, v in e55_vm.items()
        if any(w in str(v).lower() for w in ["chest", "thorac", "stern", "breast", "rib", "precord", "pectoral", "side of the chest"])
    }

    # 3. Independent brute-force EIG verification across 25 random trials
    rng = np.random.default_rng(777)
    max_eig_diff = 0.0
    for _ in range(25):
        p_d = rng.dirichlet(np.ones(15))
        p_ym = rng.uniform(0.0, 1.0, size=(12, 15))
        eig_vec = expected_information_gain_binary_batch(p_d, p_ym)
        eig_ref = brute_force_binary_eig(p_d, p_ym)
        diff = float(np.max(np.abs(eig_vec - eig_ref)))
        if diff > max_eig_diff:
            max_eig_diff = diff

    res = {
        "manifest_integrity": {
            "manifest_files_count": len(snap["checksum_verified_files"]),
            "missing_files": missing_files,
            "size_or_row_mismatches": size_mismatches,
            "sha256_verified_count": sha_verified,
            "sha256_mismatches": sha_mismatches,
            "omitted_runtime_or_training_dependencies": omitted_runtime_deps,
        },
        "ddxplus_exact_vector_overlap": dup_stats,
        "ddxplus_mean_active_tokens_per_patient": round(mean_nnz_val, 2),
        "chest_location_v_codes_sample": chest_v_codes,
        "math_brute_force_max_eig_diff": max_eig_diff,
    }
    OUT_PATH.write_text(json.dumps(res, indent=2), encoding="utf-8")
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
