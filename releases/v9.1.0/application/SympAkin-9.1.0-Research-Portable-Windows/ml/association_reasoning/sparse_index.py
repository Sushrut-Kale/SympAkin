"""Pickle-Free SciPy Sparse CSR Representation & Manifest Integrity for Cohorts 0-4 (Sections 14, 17, 52)."""

from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
import scipy.sparse as sp

from ml.association_reasoning.configuration import load_v5_0_b_config, sha256_file
from ml.association_reasoning.evidence_specificity import compute_symptom_idf_weights
from ml.association_reasoning.frequency_interpreter import classify_frequency_type, interpret_frequency_relevance
from ml.association_reasoning.license_policy import is_edge_permitted, validate_license_profile
from ml.association_reasoning.lineage_deduplicator import deduplicate_edges_by_lineage, get_independent_upstream_family
from ml.association_reasoning.source_quality import get_source_quality_weight


def save_csr_no_pickle(path: Path, mat: sp.csr_matrix) -> None:
    """Serialize CSR matrix strictly as numeric arrays (allow_pickle=False compatible)."""
    np.savez_compressed(
        path,
        data=np.asarray(mat.data, dtype=np.float32),
        indices=np.asarray(mat.indices, dtype=np.int32),
        indptr=np.asarray(mat.indptr, dtype=np.int32),
        shape=np.asarray(mat.shape, dtype=np.int64),
    )


def load_csr_no_pickle(path: Path) -> sp.csr_matrix:
    """Load CSR matrix with allow_pickle=False strictly enforced."""
    with np.load(path, allow_pickle=False) as z:
        shape = tuple(int(x) for x in z["shape"])
        return sp.csr_matrix((z["data"], z["indices"], z["indptr"]), shape=shape, dtype=np.float32)


def build_cohort_index_bundle(
    cohort_num: int,
    license_profile: str,
    tables: dict[str, Any],
    out_base: Path,
    cfg: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build deterministic, license-isolated, lineage-deduplicated sparse + metadata bundle for one (profile, cohort)."""
    t0 = time.perf_counter()
    cfg = cfg or load_v5_0_b_config()
    prof = validate_license_profile(license_profile)
    bundle_dir = out_base / f"{prof}_cohort_{cohort_num}"
    bundle_dir.mkdir(parents=True, exist_ok=True)

    coh_df: pd.DataFrame = tables["cohorts"][cohort_num].copy()
    dis_df: pd.DataFrame = tables["diseases"]
    cov_df: pd.DataFrame = tables["coverage"]
    sym_df: pd.DataFrame = tables["symptoms"]
    rel_df: pd.DataFrame = tables["relationships"]
    q_df: pd.DataFrame = tables["questions"]
    confl_df: pd.DataFrame = tables["conflicts"]

    # Enforce strict valid disease targets & requested license profile on BOTH cohort rows and actual supporting edges!
    valid_target_ids = set(dis_df[dis_df["is_valid_disease_target"]]["canonical_disease_id"])
    candidate_ids = {d for d in coh_df["canonical_disease_id"] if d in valid_target_ids}

    # Filter relationships strictly to permitted license tier + valid endpoints + cohort diseases
    rel_sub = rel_df[
        rel_df["canonical_disease_id"].isin(candidate_ids)
        & rel_df["canonical_symptom_id"].notna()
        & (rel_df["is_valid_disease_target"] == True)
    ].copy()
    if prof == "unrestricted":
        rel_sub = rel_sub[rel_sub["license_profile"] == "unrestricted"]
    else:
        rel_sub = rel_sub[rel_sub["license_profile"].isin(["unrestricted", "research_only"])]

    raw_edge_count = len(rel_sub)

    # Lineage-aware deduplication prevents mirrored copies (e.g., Monarch/PrimeKG + HPO) from amplifying scores
    dedup_edges = deduplicate_edges_by_lineage(rel_sub.to_dict("records"))

    # Only diseases with >= 1 permitted supporting edge enter the active cohort index (report honest indexed count!)
    indexed_dis_ids = sorted({str(e["canonical_disease_id"]) for e in dedup_edges})
    indexed_sym_ids = sorted({str(e["canonical_symptom_id"]) for e in dedup_edges})
    dis_to_idx = {d: i for i, d in enumerate(indexed_dis_ids)}
    sym_to_idx = {s: i for i, s in enumerate(indexed_sym_ids)}
    n_d, n_s = len(indexed_dis_ids), len(indexed_sym_ids)

    # Conflict lookup set per (disease, symptom)
    conflict_pairs: dict[tuple[str, str], dict[str, Any]] = {}
    for c in confl_df.to_dict("records"):
        conflict_pairs[(str(c["canonical_disease_id"]), str(c["canonical_symptom_id"]))] = {
            "conflict_type": str(c["conflict_type"]),
            "summary": str(c["source_estimates_summary"]),
            "sources": str(c["sources_involved"]),
        }

    # Aggregate lineage-deduplicated edges per (disease, symptom) into sparse cells WITHOUT averaging conflicts
    pair_pos: dict[tuple[int, int], list[dict[str, Any]]] = {}
    pair_neg: dict[tuple[int, int], list[dict[str, Any]]] = {}
    enriched_edges: list[dict[str, Any]] = []

    for e in dedup_edges:
        did = str(e["canonical_disease_id"])
        sid = str(e["canonical_symptom_id"])
        di, si = dis_to_idx[did], sym_to_idx[sid]
        freq_rel, fclass = interpret_frequency_relevance(e, interval_mode="conservative_midpoint")
        sq = get_source_quality_weight(str(e["source_dataset_id"]), mode="quality_weighted")
        enr = {
            **e,
            "frequency_class": fclass,
            "frequency_relevance_weight": freq_rel,
            "source_quality_weight": sq,
            "has_conflict": (did, sid) in conflict_pairs,
        }
        enriched_edges.append(enr)
        if e["evidence_polarity"] == "ABSENT" or e["relationship_type"] == "EXPLICITLY_EXCLUDED":
            pair_neg.setdefault((di, si), []).append(enr)
        else:
            pair_pos.setdefault((di, si), []).append(enr)

    # Build sparse matrices cleanly (missing entry stays absent, NEVER coerced to zero probability!)
    p_rows, p_cols, p_vals, q_vals, f_lo, f_hi, lin_vals = [], [], [], [], [], [], []
    c_rows, c_cols, c_vals = [], [], []
    for (di, si), grp in pair_pos.items():
        # Combine independent upstream families cleanly: max base relevance + bounded corroboration bonus
        best_rel = max(g["frequency_relevance_weight"] * g["source_quality_weight"] for g in grp)
        indep_fams = len({g["independent_upstream_family"] for g in grp})
        bonus = min(float(cfg["scoring"]["max_corroboration_bonus"]), max(0, indep_fams - 1) * float(cfg["scoring"]["corroboration_bonus_per_lineage"]))
        p_rows.append(di)
        p_cols.append(si)
        p_vals.append(min(1.25, best_rel + bonus))
        q_vals.append(max(g["source_quality_weight"] for g in grp))
        lin_vals.append(float(indep_fams))
        los = [float(g["frequency_lower_bound"]) for g in grp if g.get("frequency_lower_bound") is not None and g["frequency_lower_bound"] == g["frequency_lower_bound"]]
        his = [float(g["frequency_upper_bound"]) for g in grp if g.get("frequency_upper_bound") is not None and g["frequency_upper_bound"] == g["frequency_upper_bound"]]
        f_lo.append(min(los) if los else -1.0)  # -1.0 sentinel marks UNKNOWN interval in numeric sparse layer
        f_hi.append(max(his) if his else -1.0)
        if any(g["has_conflict"] for g in grp):
            c_rows.append(di)
            c_cols.append(si)
            c_vals.append(1.0)

    n_rows, n_cols, n_vals = [], [], []
    for (di, si), grp in pair_neg.items():
        n_rows.append(di)
        n_cols.append(si)
        n_vals.append(max(g["source_quality_weight"] for g in grp))
        if any(g["has_conflict"] for g in grp):
            c_rows.append(di)
            c_cols.append(si)
            c_vals.append(1.0)

    pos_csr = sp.csr_matrix((p_vals, (p_rows, p_cols)), shape=(n_d, n_s), dtype=np.float32)
    qual_csr = sp.csr_matrix((q_vals, (p_rows, p_cols)), shape=(n_d, n_s), dtype=np.float32)
    lin_csr = sp.csr_matrix((lin_vals, (p_rows, p_cols)), shape=(n_d, n_s), dtype=np.float32)
    flo_csr = sp.csr_matrix((f_lo, (p_rows, p_cols)), shape=(n_d, n_s), dtype=np.float32)
    fhi_csr = sp.csr_matrix((f_hi, (p_rows, p_cols)), shape=(n_d, n_s), dtype=np.float32)
    excl_csr = sp.csr_matrix((n_vals, (n_rows, n_cols)), shape=(n_d, n_s), dtype=np.float32)
    confl_csr = sp.csr_matrix((c_vals, (c_rows, c_cols)), shape=(n_d, n_s), dtype=np.float32)
    confl_csr.sum_duplicates()
    confl_csr.data = np.ones_like(confl_csr.data, dtype=np.float32)

    # Question coverage binary CSR vector/matrix on symptom axis
    q_perm = q_df[q_df["canonical_symptom_id"].isin(sym_to_idx) & (q_df["answerability_class"] == "PATIENT_ANSWERABLE")]
    if prof == "unrestricted":
        q_perm = q_perm[q_perm["license_profile"] == "unrestricted"]
    q_sym_set = set(q_perm["canonical_symptom_id"].tolist())
    q_diag = sp.diags([1.0 if s in q_sym_set else 0.0 for s in indexed_sym_ids], format="csr", dtype=np.float32)
    q_cov_csr = pos_csr.sign().dot(q_diag).tocsr()

    # Symptom DF & Specificity vectors
    df_counts = np.asarray((pos_csr > 0).sum(axis=0)).ravel().astype(np.float64)
    idf_capped = compute_symptom_idf_weights(n_d, df_counts, mode="capped_idf", idf_cap=float(cfg["scoring"]["idf_cap"]))
    idf_raw = compute_symptom_idf_weights(n_d, df_counts, mode="idf")
    idf_smoothed = compute_symptom_idf_weights(n_d, df_counts, mode="smoothed_idf", idf_cap=float(cfg["scoring"]["idf_cap"]))
    dis_norm_vec = np.asarray(pos_csr.getnnz(axis=1), dtype=np.float32)

    # Save pickle-free NPZ arrays
    save_csr_no_pickle(bundle_dir / "pos_assoc_csr.npz", pos_csr)
    save_csr_no_pickle(bundle_dir / "excl_csr.npz", excl_csr)
    save_csr_no_pickle(bundle_dir / "qual_csr.npz", qual_csr)
    save_csr_no_pickle(bundle_dir / "lin_csr.npz", lin_csr)
    save_csr_no_pickle(bundle_dir / "freq_lo_csr.npz", flo_csr)
    save_csr_no_pickle(bundle_dir / "freq_hi_csr.npz", fhi_csr)
    save_csr_no_pickle(bundle_dir / "conflict_csr.npz", confl_csr)
    save_csr_no_pickle(bundle_dir / "q_cov_csr.npz", q_cov_csr)
    np.savez_compressed(
        bundle_dir / "symptom_weights.npz",
        df_counts=df_counts,
        idf_capped=idf_capped,
        idf_raw=idf_raw,
        idf_smoothed=idf_smoothed,
        disease_degree=dis_norm_vec,
    )

    # Save ordered disease & symptom metadata + deduped edges in Parquet
    dis_meta = cov_df[cov_df["canonical_disease_id"].isin(indexed_dis_ids)].drop_duplicates("canonical_disease_id").copy()
    dis_meta["_ord"] = dis_meta["canonical_disease_id"].map(dis_to_idx)
    dis_meta = dis_meta.sort_values("_ord").drop(columns=["_ord"])
    sym_meta = sym_df[sym_df["canonical_symptom_id"].isin(indexed_sym_ids)].drop_duplicates("canonical_symptom_id").copy()
    sym_meta["_ord"] = sym_meta["canonical_symptom_id"].map(sym_to_idx)
    sym_meta = sym_meta.sort_values("_ord").drop(columns=["_ord"])
    edges_out_df = pd.DataFrame(enriched_edges)

    pq.write_table(pa.Table.from_pandas(dis_meta, preserve_index=False), bundle_dir / "indexed_diseases.parquet")
    pq.write_table(pa.Table.from_pandas(sym_meta, preserve_index=False), bundle_dir / "indexed_symptoms.parquet")
    pq.write_table(pa.Table.from_pandas(edges_out_df, preserve_index=False), bundle_dir / "dedup_edges.parquet")
    pq.write_table(pa.Table.from_pandas(q_perm.drop_duplicates("question_id"), preserve_index=False), bundle_dir / "permitted_questions.parquet")

    # Save integrity manifest with SHA256 checksums for every file in bundle
    bundle_files = {fp.name: {"size_bytes": fp.stat().st_size, "sha256": sha256_file(fp)} for fp in sorted(bundle_dir.iterdir()) if fp.is_file() and fp.name != "bundle_manifest.json"}
    manifest = {
        "schema_version": "5.0.0-b",
        "bundle_id": f"{prof}_cohort_{cohort_num}",
        "cohort": cohort_num,
        "license_profile": prof,
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "requested_candidate_count": len(coh_df),
        "indexed_disease_count": n_d,
        "excluded_no_permitted_edges_count": len(coh_df) - n_d,
        "indexed_symptom_count": n_s,
        "raw_permitted_edges": raw_edge_count,
        "dedup_edges_count": len(edges_out_df),
        "pos_nnz": int(pos_csr.nnz),
        "excl_nnz": int(excl_csr.nnz),
        "conflict_nnz": int(confl_csr.nnz),
        "permitted_questions_count": int(q_perm["question_id"].nunique()),
        "build_seconds": round(time.perf_counter() - t0, 3),
        "files": bundle_files,
    }
    (bundle_dir / "bundle_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest
