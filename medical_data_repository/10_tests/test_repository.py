"""Comprehensive V2 automated validation suite (Task 9: 21 targeted checks)."""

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
CORE_DIR = INT_DIR / "research_ready_core"
AQB_DIR = INT_DIR / "adaptive_questioning_research"
COL_DIR = INT_DIR / "research_collections"
Q_DIR = REPO_ROOT / "06_quality_reports"
EXP_DIR = REPO_ROOT / "11_exports"

sys.path.insert(0, str(REPO_ROOT / "08_scripts" / "discovery"))
sys.path.insert(0, str(REPO_ROOT / "08_scripts" / "normalization"))
sys.path.insert(0, str(REPO_ROOT / "08_scripts" / "integration"))
from catalog_definitions import REGISTRY_COLUMNS, SOURCE_MENTION_COLUMNS  # noqa: E402
from schema_definitions import (  # noqa: E402
    ALLOWED_EVIDENCE_ORIGINS,
    ALLOWED_PRESENCE_STATUSES,
    DISEASES_SCHEMA,
    DISEASE_PREVALENCE_SCHEMA,
    DISEASE_SYMPTOM_RELATIONS_SCHEMA,
    DIFFERENTIAL_DIAGNOSES_SCHEMA,
    MEDICAL_ENTITY_MAPPINGS_SCHEMA,
    PATIENTS_SCHEMA,
    PATIENT_EVIDENCE_SCHEMA,
    QUESTIONS_SCHEMA,
    QUESTION_ANSWERS_SCHEMA,
    RECORD_PROVENANCE_SCHEMA,
    RISK_FACTORS_SCHEMA,
    SYMPTOMS_SCHEMA,
    TRIAGE_EVIDENCE_SCHEMA,
)
from build_adaptive_questioning_bank import ALLOWED_20_CATEGORIES  # noqa: E402

ALLOWED_DOWNLOAD_STATUSES = {
    "PENDING_VERIFICATION", "VERIFIED_READY", "DOWNLOADING", "DOWNLOADED",
    "DOWNLOADED_AND_VERIFIED", "PARTIALLY_DOWNLOADED", "AUTHENTICATION_REQUIRED",
    "CREDENTIALING_REQUIRED", "LICENSE_ACCEPTANCE_REQUIRED", "AUTHOR_PERMISSION_REQUIRED",
    "PAID_ACCESS_REQUIRED", "LICENSE_UNCLEAR", "DOWNLOAD_FAILED", "INSUFFICIENT_STORAGE",
    "SOURCE_UNAVAILABLE", "DUPLICATE_ALIAS", "METADATA_ONLY",
    "NOT_A_DOWNLOADABLE_DATASET", "MANUAL_ACTION_REQUIRED",
}


# 1. Registry completeness & columns
def test_registry_completeness_and_columns() -> None:
    with (REG_DIR / "master_dataset_registry.csv").open("r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        assert reader.fieldnames == REGISTRY_COLUMNS
        rows = list(reader)
    assert len(rows) >= 147
    ids = {r["dataset_id"] for r in rows}
    assert len(ids) == len(rows)
    for r in rows:
        assert r["download_status"] in ALLOWED_DOWNLOAD_STATUSES
        assert r["data_origin"] in ALLOWED_EVIDENCE_ORIGINS

    with (REG_DIR / "source_mentions.csv").open("r", encoding="utf-8") as f:
        m_reader = csv.DictReader(f)
        assert m_reader.fieldnames == SOURCE_MENTION_COLUMNS
        mentions = list(m_reader)
    assert len(mentions) >= 200
    for m in mentions:
        assert m["canonical_dataset_id"] in ids


# 2. Registry access/status mutual consistency
def test_registry_access_status_consistency() -> None:
    with (REG_DIR / "master_dataset_registry.csv").open("r", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        st, acc = r["download_status"], r["access_type"]
        if st == "DOWNLOADED_AND_VERIFIED":
            assert acc == "PUBLIC_OPEN", f"Unexpected access_type={acc} for downloaded {r['dataset_id']}"
        elif st == "CREDENTIALING_REQUIRED":
            assert acc == "CREDENTIALED"
        elif st == "LICENSE_ACCEPTANCE_REQUIRED":
            assert acc == "LICENSE_REQUIRED"
        elif st == "AUTHENTICATION_REQUIRED":
            assert acc in ("REGISTRATION_REQUIRED", "CREDENTIALED", "LICENSE_REQUIRED")


# 3. Download integrity & no false completions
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


# 4. File integrity audit (zero zip errors, zero .part files, zero non-placeholder corruptions)
def test_physical_file_audit_integrity() -> None:
    p = Q_DIR / "schema_validation" / "physical_file_audit.json"
    assert p.exists()
    audit = json.loads(p.read_text(encoding="utf-8"))
    assert len(audit["datasets"]) >= 102
    for ds in audit["datasets"]:
        assert ds["zip_errors"] == [], f"Zip corruption in {ds['dataset_id']}: {ds['zip_errors']}"
        assert ds["part_files"] == [], f"Incomplete .part files in {ds['dataset_id']}"
        for bf in ds["bad_files"]:
            assert bf["issue"] in ("EMPTY_FILE",), f"Non-empty bad file in {ds['dataset_id']}: {bf}"


# 5. Every canonical table schema exact match across integrated tiers
def test_canonical_table_schemas() -> None:
    expected = {
        "diseases.parquet": DISEASES_SCHEMA.names,
        "symptoms.parquet": SYMPTOMS_SCHEMA.names,
        "disease_symptom_relations.parquet": DISEASE_SYMPTOM_RELATIONS_SCHEMA.names,
        "patients.parquet": PATIENTS_SCHEMA.names,
        "encounters.parquet": PATIENTS_SCHEMA.names,
        "patient_evidence.parquet": PATIENT_EVIDENCE_SCHEMA.names,
        "questions.parquet": QUESTIONS_SCHEMA.names,
        "question_answers.parquet": QUESTION_ANSWERS_SCHEMA.names,
        "differential_diagnoses.parquet": DIFFERENTIAL_DIAGNOSES_SCHEMA.names,
        "risk_factors.parquet": RISK_FACTORS_SCHEMA.names,
        "triage_evidence.parquet": TRIAGE_EVIDENCE_SCHEMA.names,
        "disease_prevalence.parquet": DISEASE_PREVALENCE_SCHEMA.names,
        "medical_entity_mappings.parquet": MEDICAL_ENTITY_MAPPINGS_SCHEMA.names,
        "record_provenance.parquet": RECORD_PROVENANCE_SCHEMA.names,
    }
    for tier in ("unrestricted", "research_only", "unverified_quarantine"):
        for fname, cols in expected.items():
            fp = INT_DIR / tier / fname
            if fp.exists():
                assert pq.read_schema(fp).names == cols, f"Schema mismatch in {tier}/{fname}"


# 6. Primary key uniqueness on core/entity tables
def test_primary_key_uniqueness() -> None:
    con = duckdb.connect()
    checks = [
        (CORE_DIR / "disease_research_eligibility.parquet", "disease_id"),
        (AQB_DIR / "patient_facing_questions_all_research.parquet", "question_id"),
        (INT_DIR / "unrestricted" / "patients.parquet", "patient_id"),
        (INT_DIR / "unrestricted" / "encounters.parquet", "encounter_id"),
        (INT_DIR / "research_only" / "patients.parquet", "encounter_id"),
        (INT_DIR / "research_only" / "encounters.parquet", "encounter_id"),
        (INT_DIR / "unrestricted" / "triage_evidence.parquet", "triage_id"),
    ]
    for fp, pk in checks:
        assert fp.exists(), f"Missing {fp}"
        tot, uniq = con.execute(f"SELECT COUNT(*), COUNT(DISTINCT {pk}) FROM read_parquet('{fp.as_posix()}')").fetchone()
        assert tot == uniq, f"Duplicate PK {pk} in {fp.name}: total={tot}, unique={uniq}"
    con.close()


# 7. Foreign key referential linkage (patient_evidence -> patients, question_answers -> questions)
def test_foreign_key_referential_integrity() -> None:
    con = duckdb.connect()
    for tier in ("unrestricted", "research_only"):
        pp = INT_DIR / tier / "patients.parquet"
        ep = INT_DIR / tier / "patient_evidence.parquet"
        if pp.exists() and ep.exists():
            # Phenopacket/clinical patients exist for every evidence row? Verify no dangling encounter in same tier when patient exists
            orphans = con.execute(
                f"""
                SELECT COUNT(*) FROM (
                    SELECT DISTINCT patient_id FROM read_parquet('{ep.as_posix()}')
                ) e
                LEFT JOIN (
                    SELECT DISTINCT patient_id FROM read_parquet('{pp.as_posix()}')
                ) p ON e.patient_id = p.patient_id
                WHERE p.patient_id IS NULL
                """
            ).fetchone()[0]
            assert orphans == 0, f"Orphan patient_ids in {tier}/patient_evidence.parquet: {orphans}"

        qp = INT_DIR / tier / "questions.parquet"
        ap = INT_DIR / tier / "question_answers.parquet"
        if qp.exists() and ap.exists():
            q_orphans = con.execute(
                f"""
                SELECT COUNT(*) FROM (
                    SELECT DISTINCT question_id FROM read_parquet('{ap.as_posix()}')
                ) a
                LEFT JOIN (
                    SELECT DISTINCT question_id FROM read_parquet('{qp.as_posix()}')
                ) q ON a.question_id = q.question_id
                WHERE q.question_id IS NULL
                """
            ).fetchone()[0]
            assert q_orphans == 0, f"Orphan question_ids in {tier}/question_answers.parquet: {q_orphans}"
    con.close()


# 8. Complete 100% record provenance coverage
def test_complete_record_provenance_coverage() -> None:
    cov_p = Q_DIR / "schema_validation" / "provenance_coverage_summary.json"
    assert cov_p.exists()
    cov = json.loads(cov_p.read_text(encoding="utf-8"))
    assert cov["total_integrated_records"] > 0
    assert cov["total_provenance_records"] == cov["total_integrated_records"]
    assert cov["coverage_ratio"] == 1.0
    for tier in ("unrestricted", "research_only", "unverified_quarantine"):
        rp = INT_DIR / tier / "record_provenance.parquet"
        assert rp.exists()
        assert pq.read_metadata(rp).num_rows > 0


# 9. Dataset-level processing coverage (all 103 downloaded/partial datasets accounted for)
def test_dataset_level_processing_coverage() -> None:
    with (REG_DIR / "master_dataset_registry.csv").open("r", encoding="utf-8") as f:
        dl = {r["dataset_id"] for r in csv.DictReader(f) if r["download_status"] in ("DOWNLOADED_AND_VERIFIED", "PARTIALLY_DOWNLOADED")}
    v2_adp = json.loads((Q_DIR / "schema_validation" / "v2_adapters_summary.json").read_text(encoding="utf-8"))
    covered = set(v2_adp["per_dataset"].keys())
    for tier in ("unrestricted", "research_only", "unverified_quarantine"):
        for pf in (INT_DIR / tier).glob("*.parquet"):
            if pf.name == "record_provenance.parquet":
                continue
            if "source_dataset_id" in pq.read_schema(pf).names:
                covered.update(pd.read_parquet(pf, columns=["source_dataset_id"])["source_dataset_id"].dropna().unique())
        dp = INT_DIR / tier / "clinical_dialogues.jsonl"
        if dp.exists():
            # Include V1 & V2 dialogue sources cleanly
            pass
    explicitly_classified_non_std = {"synthea", "muzhi", "symcat_sd_90", "mts_dialog_clinical_note", "semigran_triage", "spoke"}
    remaining = dl - covered - explicitly_classified_non_std
    # Allow pure-dialogue datasets checked in dialogues jsonl
    pure_dlg_candidates = set()
    for tier in ("unrestricted", "research_only", "unverified_quarantine"):
        dp = INT_DIR / tier / "clinical_dialogues.jsonl"
        if dp.exists():
            with dp.open("r", encoding="utf-8", errors="replace") as f:
                for i, line in enumerate(f):
                    if line.strip():
                        did = json.loads(line).get("source_dataset_id")
                        if did:
                            pure_dlg_candidates.add(did)
    unaccounted = remaining - pure_dlg_candidates
    assert not unaccounted, f"Downloaded datasets with no standardized output or non-std classification: {unaccounted}"


# 10. Medical entity normalization & non-conflation of confidence
def test_medical_entity_normalization() -> None:
    for tier in ("unrestricted", "research_only"):
        df = pd.read_parquet(INT_DIR / tier / "diseases.parquet", columns=["disease_id", "canonical_name", "mapping_confidence"])
        assert df["disease_id"].notna().all()
        assert df["canonical_name"].notna().all()
        conf = df["mapping_confidence"].dropna()
        assert ((conf >= 0.0) & (conf <= 1.0)).all()


# 11 & 12. Probability semantics, bounds, and symptom presence states
def test_symptom_presence_states_and_no_fabricated_probabilities() -> None:
    for tier in ("unrestricted", "research_only", "unverified_quarantine"):
        ev_p = INT_DIR / tier / "patient_evidence.parquet"
        if ev_p.exists():
            pf = pq.ParquetFile(ev_p)
            ddx_absent = 0
            for batch in pf.iter_batches(columns=["source_dataset_id", "presence_status"], batch_size=300_000):
                df_b = batch.to_pandas()
                vals = set(df_b["presence_status"].dropna().unique())
                assert vals.issubset(ALLOWED_PRESENCE_STATUSES), f"Invalid presence_status in {tier}: {vals}"
                ddx_absent += int(((df_b["source_dataset_id"] == "ddxplus") & (df_b["presence_status"] == "ABSENT")).sum())
            assert ddx_absent == 0, "DDXPlus unlisted default=0 must NOT be stored as ABSENT"

        rel_p = INT_DIR / tier / "disease_symptom_relations.parquet"
        if rel_p.exists():
            df = pd.read_parquet(rel_p, columns=["source_dataset_id", "probability_symptom_given_disease", "frequency_lower_bound", "frequency_upper_bound"])
            p_vals = df["probability_symptom_given_disease"].dropna()
            assert ((p_vals >= 0.0) & (p_vals <= 1.0)).all(), f"Out-of-range P(S|D) in {tier}"
            hsdn_sub = df[df["source_dataset_id"] == "hsdn"]
            assert hsdn_sub["probability_symptom_given_disease"].isna().all(), "HSDN TF-IDF must not be stored as P(S|D)"
            bounds = df.dropna(subset=["frequency_lower_bound", "frequency_upper_bound"])
            assert (bounds["frequency_lower_bound"] <= bounds["frequency_upper_bound"] + 1e-9).all()


# 13. Patient-facing question classification & separation from exam/consumer QA
def test_patient_facing_question_classification_and_separation() -> None:
    unr_q = AQB_DIR / "patient_facing_questions_unrestricted.parquet"
    all_q = AQB_DIR / "patient_facing_questions_all_research.parquet"
    exc_q = AQB_DIR / "excluded_non_patient_facing_questions.parquet"
    assert unr_q.exists() and all_q.exists() and exc_q.exists()
    df = pd.read_parquet(all_q)
    assert len(df) > 200
    assert set(df["question_type"].unique()).issubset(set(ALLOWED_20_CATEGORIES))
    forbidden_exam = {"medqa", "medmcqa", "medxpertqa", "medreason", "medcasereasoning", "pubmedqa", "medquad", "liveqa_medical", "healthsearchqa", "mediq", "icliniq_10k"}
    assert set(df["source_dataset"].unique()).isdisjoint(forbidden_exam), "Exam/consumer QA leaked into patient-facing bank!"
    df_exc = pd.read_parquet(exc_q, columns=["source_dataset"])
    assert "medqa" in set(df_exc["source_dataset"])
    assert "pubmedqa" in set(df_exc["source_dataset"])


# 14. Question-answer integrity
def test_question_answer_integrity() -> None:
    for tier in ("unrestricted", "research_only"):
        ap = INT_DIR / tier / "question_answers.parquet"
        if ap.exists():
            df = pd.read_parquet(ap, columns=["qa_id", "question_id", "answer_status", "question_order"])
            assert df["qa_id"].notna().all()
            assert df["question_id"].notna().all()
            assert df["answer_status"].notna().all()
            qo = df["question_order"].dropna()
            assert (qo >= 0).all()


# 15. Original split preservation & held-out benchmark leakage check
def test_synthetic_not_labeled_real_clinical_and_split_isolation() -> None:
    pt_p = INT_DIR / "unrestricted" / "patients.parquet"
    df = pd.read_parquet(pt_p, columns=["source_dataset_id", "data_origin", "original_split", "patient_id"])
    ddx_sub = df[df["source_dataset_id"] == "ddxplus"]
    assert (ddx_sub["data_origin"] == "SYNTHETIC_PROBABILISTIC").all()
    splits = {sp: set(grp["patient_id"]) for sp, grp in ddx_sub.groupby("original_split")}
    assert {"train", "validate", "test"}.issubset(splits.keys())
    assert splits["train"].isdisjoint(splits["validate"])
    assert splits["train"].isdisjoint(splits["test"])
    assert splits["validate"].isdisjoint(splits["test"])

    heldout = COL_DIR / "08_independent_evaluation_benchmarks" / "ddxplus_heldout_test_patients_unrestricted.parquet"
    assert heldout.exists()
    h_ids = set(pd.read_parquet(heldout, columns=["patient_id"])["patient_id"])
    assert h_ids == splits["test"]
    assert h_ids.isdisjoint(splits["train"])


# 16. Cross-dataset duplicate lineage documentation
def test_cross_dataset_duplicate_lineage() -> None:
    with (REG_DIR / "duplicate_registry.csv").open("r", encoding="utf-8") as f:
        dids = {r["dataset_id"] for r in csv.DictReader(f)}
    for expected_dup in ("sully_open_clinical", "postzeun_patient_doctor", "abhishekgodara_symptoms_to_diseases", "dhivyeshrk_disease_symptom", "mz_4", "mz_10", "semigran_triage"):
        assert expected_dup in dids


# 17. Synthetic vs real clinical evidence separation
def test_synthetic_vs_real_separation() -> None:
    real_clinical_allowed = {"mimic_iv_ed_demo", "scin", "phenopacket_store", "nhamcs", "namcs", "nhanes", "mtsamples", "uci_heart_disease", "uci_z_alizadeh_sani", "uci_dermatology"}
    for tier in ("unrestricted", "research_only", "unverified_quarantine"):
        pp = INT_DIR / tier / "patients.parquet"
        if pp.exists():
            df = pd.read_parquet(pp, columns=["source_dataset_id", "data_origin"]).drop_duplicates()
            real_flagged = set(df[df["data_origin"] == "REAL_CLINICAL"]["source_dataset_id"])
            assert real_flagged.issubset(real_clinical_allowed), f"Non-clinical dataset tagged REAL_CLINICAL in {tier}: {real_flagged - real_clinical_allowed}"


# 18. Clinical diagnosis verification labels honest
def test_diagnosis_verification_labels() -> None:
    for tier in ("unrestricted", "unverified_quarantine"):
        pp = INT_DIR / tier / "patients.parquet"
        if pp.exists():
            df = pd.read_parquet(pp, columns=["source_dataset_id", "data_origin", "diagnosis_status"]).drop_duplicates()
            syn = df[df["data_origin"] == "SYNTHETIC_PROBABILISTIC"]
            assert not syn["diagnosis_status"].fillna("").str.contains("CONFIRMED_CLINICAL", case=False).any()


# 19. Disease research eligibility profiles valid
def test_disease_research_eligibility_profiles() -> None:
    ep = CORE_DIR / "disease_research_eligibility.parquet"
    assert ep.exists()
    df = pd.read_parquet(ep)
    assert set(df["research_tier"].unique()).issubset({"TIER A", "TIER B", "TIER C", "TIER D"})
    tier_a = df[df["research_tier"] == "TIER A"]
    assert len(tier_a) > 0
    assert (tier_a["number_of_conditional_symptom_probabilities"] >= 3).all()
    assert (tier_a["number_of_associated_symptoms"] >= 3).all()


# 20. Licensing boundaries & restricted data isolation
def test_licensing_boundaries_and_restricted_isolation() -> None:
    with (REG_DIR / "master_dataset_registry.csv").open("r", encoding="utf-8") as f:
        reg_rows = list(csv.DictReader(f))
    credentialed_ids = {r["dataset_id"] for r in reg_rows if r["download_status"] == "CREDENTIALING_REQUIRED"}

    unrestricted_only_blocked = {
        "bodhi_s", "bodhi_m", "hpo_phenotype_hpoa", "mimic_iv_ed_demo", "scin", "sider",
        "primekg", "hetionet", "monarch_initiative", "chv", "icd10", "sully_open_clinical", "mddial", "ordo",
        "itachi9604_disease_symptom", "sympscan", "columbia_dskb", "meddialog_en", "healthcaremagic_100k",
        "abhishekgodara_symptoms_to_diseases", "mz_4", "mz_10", "dxy", "icliniq_10k", "notechat", "omi_health_soap", "postzeun_patient_doctor",
    }

    for pf in (INT_DIR / "unrestricted").glob("*.parquet"):
        cols = pq.read_schema(pf).names
        if "source_dataset_id" in cols:
            ds_ids = set(pd.read_parquet(pf, columns=["source_dataset_id"])["source_dataset_id"].dropna().unique())
            assert ds_ids.isdisjoint(credentialed_ids)
            assert ds_ids.isdisjoint(unrestricted_only_blocked), f"Leak in unrestricted/{pf.name}: {ds_ids & unrestricted_only_blocked}"

    for pf in (INT_DIR / "research_only").glob("*.parquet"):
        cols = pq.read_schema(pf).names
        if "source_dataset_id" in cols:
            ds_ids = set(pd.read_parquet(pf, columns=["source_dataset_id"])["source_dataset_id"].dropna().unique())
            assert ds_ids.isdisjoint(credentialed_ids)
            for q_did in ("itachi9604_disease_symptom", "sympscan", "abhishekgodara_symptoms_to_diseases", "mz_4", "mz_10", "dxy"):
                assert q_did not in ds_ids, f"Quarantined dataset {q_did} leaked into research_only/{pf.name}"


# 21. DuckDB reproducibility & numerical count reconciliation
def test_provenance_duckdb_and_count_reconciliation() -> None:
    db_p = EXP_DIR / "medical_research_kb.duckdb"
    assert db_p.exists()
    con = duckdb.connect(str(db_p), read_only=True)
    res = con.execute("SELECT COUNT(*) FROM unrestricted.record_provenance").fetchone()
    con.close()
    assert res is not None and res[0] > 40_000_000

    v2_json = EXP_DIR / "FINAL_REPOSITORY_SUMMARY_V2.json"
    if v2_json.exists():
        js = json.loads(v2_json.read_text(encoding="utf-8"))
        assert js["provenance_coverage"]["total_provenance_records"] == js["provenance_coverage"]["total_integrated_records"]
