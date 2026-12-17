"""Automated validation tests for registry completeness, schemas, probability semantics, licensing boundaries, and data integrity."""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

import duckdb
import pandas as pd
import pyarrow.parquet as pq
import pytest

REPO_ROOT = Path(r"S:\SympAkin\medical_data_repository")
REG_DIR = REPO_ROOT / "01_registry"
STD_DIR = REPO_ROOT / "04_standardized"
INT_DIR = REPO_ROOT / "05_integrated"
Q_DIR = REPO_ROOT / "06_quality_reports"
EXP_DIR = REPO_ROOT / "11_exports"

sys.path.insert(0, str(REPO_ROOT / "08_scripts" / "discovery"))
sys.path.insert(0, str(REPO_ROOT / "08_scripts" / "normalization"))
from catalog_definitions import REGISTRY_COLUMNS, SOURCE_MENTION_COLUMNS  # noqa: E402
from schema_definitions import ALLOWED_EVIDENCE_ORIGINS, ALLOWED_PRESENCE_STATUSES  # noqa: E402

ALLOWED_DOWNLOAD_STATUSES = {
    "PENDING_VERIFICATION",
    "VERIFIED_READY",
    "DOWNLOADING",
    "DOWNLOADED",
    "DOWNLOADED_AND_VERIFIED",
    "PARTIALLY_DOWNLOADED",
    "AUTHENTICATION_REQUIRED",
    "CREDENTIALING_REQUIRED",
    "LICENSE_ACCEPTANCE_REQUIRED",
    "AUTHOR_PERMISSION_REQUIRED",
    "PAID_ACCESS_REQUIRED",
    "LICENSE_UNCLEAR",
    "DOWNLOAD_FAILED",
    "INSUFFICIENT_STORAGE",
    "SOURCE_UNAVAILABLE",
    "DUPLICATE_ALIAS",
    "METADATA_ONLY",
    "NOT_A_DOWNLOADABLE_DATASET",
    "MANUAL_ACTION_REQUIRED",
}


def test_registry_completeness_and_columns() -> None:
    with (REG_DIR / "master_dataset_registry.csv").open("r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        assert reader.fieldnames == REGISTRY_COLUMNS
        rows = list(reader)
    assert len(rows) >= 147

    ids = {r["dataset_id"] for r in rows}
    assert len(ids) == len(rows), "Duplicate dataset_id in master registry"
    for r in rows:
        assert r["download_status"] in ALLOWED_DOWNLOAD_STATUSES
        assert r["data_origin"] in ALLOWED_EVIDENCE_ORIGINS

    with (REG_DIR / "source_mentions.csv").open("r", encoding="utf-8") as f:
        m_reader = csv.DictReader(f)
        assert m_reader.fieldnames == SOURCE_MENTION_COLUMNS
        mentions = list(m_reader)
    assert len(mentions) >= 200
    for m in mentions:
        assert m["canonical_dataset_id"] in ids, f"Unmapped mention: {m['mention_id']}"


def test_download_integrity_no_false_completions() -> None:
    with (REG_DIR / "master_dataset_registry.csv").open("r", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        if r["download_status"] == "DOWNLOADED_AND_VERIFIED":
            lp = Path(r["local_path"])
            assert lp.exists(), f"Missing local_path for {r['dataset_id']}"
            assert int(r["downloaded_size_bytes"]) > 0
            assert r["SHA256"] not in ("NULL", "", "NOT_REPORTED")
        if r["access_type"] == "CREDENTIALED":
            assert r["download_status"] != "DOWNLOADED_AND_VERIFIED"


def test_symptom_presence_states_and_no_fabricated_probabilities() -> None:
    for tier in ("unrestricted", "research_only", "unverified_quarantine"):
        ev_p = INT_DIR / tier / "patient_evidence.parquet"
        if ev_p.exists():
            pf = pq.ParquetFile(ev_p)
            for batch in pf.iter_batches(columns=["presence_status"], batch_size=200_000):
                vals = set(batch.column("presence_status").to_pylist())
                assert vals.issubset(ALLOWED_PRESENCE_STATUSES), f"Invalid presence_status in {tier}: {vals}"

        rel_p = INT_DIR / tier / "disease_symptom_relations.parquet"
        if rel_p.exists():
            df = pd.read_parquet(rel_p, columns=["source_dataset_id", "probability_symptom_given_disease", "probability_type"])
            p_vals = df["probability_symptom_given_disease"].dropna()
            assert ((p_vals >= 0.0) & (p_vals <= 1.0)).all(), f"Out-of-range P(S|D) in {tier}"
            hsdn_sub = df[df["source_dataset_id"] == "hsdn"]
            assert hsdn_sub["probability_symptom_given_disease"].isna().all(), "HSDN TF-IDF must not be stored as P(S|D)"


def test_licensing_boundaries_and_restricted_isolation() -> None:
    with (REG_DIR / "master_dataset_registry.csv").open("r", encoding="utf-8") as f:
        reg_rows = list(csv.DictReader(f))
    credentialed_ids = {r["dataset_id"] for r in reg_rows if r["download_status"] == "CREDENTIALING_REQUIRED"}

    unrestricted_only_blocked = {"bodhi_s", "bodhi_m", "hpo_phenotype_hpoa", "mimic_iv_ed_demo", "scin", "sider", "primekg", "hetionet", "itachi9604_disease_symptom", "sympscan", "columbia_dskb", "meddialog_en", "healthcaremagic_100k"}

    for pf in (INT_DIR / "unrestricted").glob("*.parquet"):
        cols = pq.ParquetFile(pf).schema_arrow.names
        if "source_dataset_id" in cols:
            ds_ids = set(pd.read_parquet(pf, columns=["source_dataset_id"])["source_dataset_id"].dropna().unique())
            assert ds_ids.isdisjoint(credentialed_ids), f"Credentialed data leaked into unrestricted/{pf.name}: {ds_ids & credentialed_ids}"
            assert ds_ids.isdisjoint(unrestricted_only_blocked), f"Non-unrestricted data leaked into unrestricted/{pf.name}: {ds_ids & unrestricted_only_blocked}"

    for pf in (INT_DIR / "research_only").glob("*.parquet"):
        cols = pq.ParquetFile(pf).schema_arrow.names
        if "source_dataset_id" in cols:
            ds_ids = set(pd.read_parquet(pf, columns=["source_dataset_id"])["source_dataset_id"].dropna().unique())
            assert ds_ids.isdisjoint(credentialed_ids), f"Credentialed data leaked into research_only/{pf.name}"
            assert "itachi9604_disease_symptom" not in ds_ids
            assert "sympscan" not in ds_ids


def test_synthetic_not_labeled_real_clinical_and_split_isolation() -> None:
    pt_p = INT_DIR / "unrestricted" / "patients.parquet"
    if pt_p.exists():
        df = pd.read_parquet(pt_p, columns=["source_dataset_id", "data_origin", "original_split", "patient_id"])
        ddx_sub = df[df["source_dataset_id"] == "ddxplus"]
        assert (ddx_sub["data_origin"] == "SYNTHETIC_PROBABILISTIC").all()
        splits = {sp: set(grp["patient_id"]) for sp, grp in ddx_sub.groupby("original_split")}
        if {"train", "validate", "test"}.issubset(splits.keys()):
            assert splits["train"].isdisjoint(splits["validate"])
            assert splits["train"].isdisjoint(splits["test"])
            assert splits["validate"].isdisjoint(splits["test"])


def test_provenance_and_duckdb_queryable() -> None:
    prov_p = STD_DIR / "record_provenance_kb.parquet"
    assert prov_p.exists()
    df = pd.read_parquet(prov_p, columns=["canonical_record_id", "source_dataset_id", "original_record_hash"])
    assert len(df) > 0
    assert df["source_dataset_id"].notna().all()
    assert df["original_record_hash"].notna().all()

    db_p = EXP_DIR / "medical_research_kb.duckdb"
    assert db_p.exists()
    con = duckdb.connect(str(db_p), read_only=True)
    res = con.execute("SELECT COUNT(*) FROM unrestricted.diseases").fetchone()
    con.close()
    assert res is not None and res[0] > 0
