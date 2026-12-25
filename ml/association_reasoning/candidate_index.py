"""Fast Inverted Symptom-to-Disease & Reverse Disease-to-Symptom Index Loader with Tamper Checksum Verification (Sections 12, 15, 16, 52)."""

from __future__ import annotations

import json
import time
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import scipy.sparse as sp

from ml.association_reasoning.configuration import load_v5_0_b_config, sha256_file
from ml.association_reasoning.license_policy import validate_license_profile
from ml.association_reasoning.sparse_index import load_csr_no_pickle


@dataclass(frozen=True)
class CohortBundle:
    cohort: int
    license_profile: str
    manifest: dict[str, Any]
    disease_ids: list[str]
    disease_to_idx: dict[str, int]
    disease_meta: dict[str, dict[str, Any]]
    symptom_ids: list[str]
    symptom_to_idx: dict[str, int]
    symptom_meta: dict[str, dict[str, Any]]
    ddx_eid_to_symptom_id: dict[str, str]
    pos_csr: sp.csr_matrix
    excl_csr: sp.csr_matrix
    qual_csr: sp.csr_matrix
    lin_csr: sp.csr_matrix
    freq_lo_csr: sp.csr_matrix
    freq_hi_csr: sp.csr_matrix
    conflict_csr: sp.csr_matrix
    q_cov_csr: sp.csr_matrix
    df_counts: np.ndarray
    idf_capped: np.ndarray
    idf_raw: np.ndarray
    idf_smoothed: np.ndarray
    disease_degree: np.ndarray
    sym_to_edges: dict[str, list[dict[str, Any]]]
    dis_to_edges: dict[str, list[dict[str, Any]]]
    questions_df: pd.DataFrame
    load_ms: float


def load_verified_cohort_bundle(
    license_profile: str = "unrestricted",
    cohort: int = 1,
    artifacts_dir: Path | None = None,
    verify_checksums: bool = True,
) -> CohortBundle:
    """Load & verify sparse + inverted + reverse indexes with zero pickle deserialization and zero quarantine leakage."""
    t0 = time.perf_counter()
    cfg = load_v5_0_b_config()
    prof = validate_license_profile(license_profile)
    art = artifacts_dir or Path(cfg["artifacts_dir"])
    bdir = art / "indexes" / f"{prof}_cohort_{int(cohort)}"
    man_p = bdir / "bundle_manifest.json"
    if not man_p.is_file():
        raise FileNotFoundError(f"Missing association bundle manifest: {man_p}")

    manifest = json.loads(man_p.read_text(encoding="utf-8"))
    if manifest.get("schema_version") != "5.0.0-b":
        raise ValueError(f"Incompatible bundle schema version: {manifest.get('schema_version')}")
    if manifest.get("license_profile") != prof or int(manifest.get("cohort", -1)) != int(cohort):
        raise ValueError(f"Bundle license/cohort mismatch: {manifest.get('bundle_id')} vs {prof}_cohort_{cohort}")

    if verify_checksums:
        for fname, fmeta in manifest.get("files", {}).items():
            fp = bdir / fname
            if not fp.is_file():
                raise FileNotFoundError(f"Missing index artifact: {fp}")
            if sha256_file(fp) != fmeta["sha256"]:
                raise ValueError(f"Checksum tamper detected in {fp}")

    dis_df = pd.read_parquet(bdir / "indexed_diseases.parquet")
    sym_df = pd.read_parquet(bdir / "indexed_symptoms.parquet")
    edges_df = pd.read_parquet(bdir / "dedup_edges.parquet")
    q_df = pd.read_parquet(bdir / "permitted_questions.parquet")

    # Double-check strict license isolation on loaded edge rows
    if prof == "unrestricted" and not (edges_df["license_profile"] == "unrestricted").all():
        raise ValueError("License violation: non-unrestricted edge found inside unrestricted bundle!")
    if (edges_df["license_profile"] == "unverified_quarantine").any():
        raise ValueError("License violation: unverified_quarantine edge detected!")

    disease_ids = dis_df["canonical_disease_id"].astype(str).tolist()
    disease_to_idx = {d: i for i, d in enumerate(disease_ids)}
    disease_meta = {str(r["canonical_disease_id"]): r for r in dis_df.to_dict("records")}

    symptom_ids = sym_df["canonical_symptom_id"].astype(str).tolist()
    symptom_to_idx = {s: i for i, s in enumerate(symptom_ids)}
    symptom_meta = {str(r["canonical_symptom_id"]): r for r in sym_df.to_dict("records")}
    ddx_map: dict[str, str] = {}
    for s in symptom_meta.values():
        eids = s.get("ddxplus_evidence_ids")
        if eids is not None and pd.notna(eids):
            for e in str(eids).split("|"):
                e_clean = e.strip()
                if e_clean and e_clean.lower() != "nan":
                    ddx_map[e_clean] = str(s["canonical_symptom_id"])

    pos_csr = load_csr_no_pickle(bdir / "pos_assoc_csr.npz")
    excl_csr = load_csr_no_pickle(bdir / "excl_csr.npz")
    qual_csr = load_csr_no_pickle(bdir / "qual_csr.npz")
    lin_csr = load_csr_no_pickle(bdir / "lin_csr.npz")
    flo_csr = load_csr_no_pickle(bdir / "freq_lo_csr.npz")
    fhi_csr = load_csr_no_pickle(bdir / "freq_hi_csr.npz")
    conflict_csr = load_csr_no_pickle(bdir / "conflict_csr.npz")
    q_cov_csr = load_csr_no_pickle(bdir / "q_cov_csr.npz")

    with np.load(bdir / "symptom_weights.npz", allow_pickle=False) as w:
        df_counts = np.asarray(w["df_counts"], dtype=np.float64)
        idf_capped = np.asarray(w["idf_capped"], dtype=np.float64)
        idf_raw = np.asarray(w["idf_raw"], dtype=np.float64)
        idf_smoothed = np.asarray(w["idf_smoothed"], dtype=np.float64)
        disease_degree = np.asarray(w["disease_degree"], dtype=np.float32)

    sym_to_edges: dict[str, list[dict[str, Any]]] = defaultdict(list)
    dis_to_edges: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for e in edges_df.to_dict("records"):
        sym_to_edges[str(e["canonical_symptom_id"])].append(e)
        dis_to_edges[str(e["canonical_disease_id"])].append(e)

    return CohortBundle(
        cohort=int(cohort),
        license_profile=prof,
        manifest=manifest,
        disease_ids=disease_ids,
        disease_to_idx=disease_to_idx,
        disease_meta=disease_meta,
        symptom_ids=symptom_ids,
        symptom_to_idx=symptom_to_idx,
        symptom_meta=symptom_meta,
        ddx_eid_to_symptom_id=ddx_map,
        pos_csr=pos_csr,
        excl_csr=excl_csr,
        qual_csr=qual_csr,
        lin_csr=lin_csr,
        freq_lo_csr=flo_csr,
        freq_hi_csr=fhi_csr,
        conflict_csr=conflict_csr,
        q_cov_csr=q_cov_csr,
        df_counts=df_counts,
        idf_capped=idf_capped,
        idf_raw=idf_raw,
        idf_smoothed=idf_smoothed,
        disease_degree=disease_degree,
        sym_to_edges=dict(sym_to_edges),
        dis_to_edges=dict(dis_to_edges),
        questions_df=q_df,
        load_ms=round((time.perf_counter() - t0) * 1000.0, 2),
    )
