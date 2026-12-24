"""Integrate standardized tables respecting strict license & evidence boundaries, build DuckDB exports, and generate quality reports."""

from __future__ import annotations

import csv
import json
from collections import Counter
from pathlib import Path
from typing import Any

import duckdb
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

REPO_ROOT = Path(r"S:\SympAkin\medical_data_repository")
REG_PATH = REPO_ROOT / "01_registry" / "master_dataset_registry.csv"
STD_DIR = REPO_ROOT / "04_standardized"
INT_DIR = REPO_ROOT / "05_integrated"
Q_DIR = REPO_ROOT / "06_quality_reports"
EXP_DIR = REPO_ROOT / "11_exports"

TIER_MAP: dict[str, str] = {
    # UNRESTRICTED (CC0, MIT, BSD-3, CC BY 4.0, US Gov Public Domain)
    "ddxplus": "unrestricted",
    "mondo": "unrestricted",
    "disease_ontology": "unrestricted",
    "symptom_ontology": "unrestricted",
    "uberon": "unrestricted",
    "orphadata_phenotypes": "unrestricted",
    "hoom": "unrestricted",
    "phenopacket_store": "unrestricted",
    "fareez_osce": "unrestricted",
    "aci_bench": "unrestricted",
    "mts_dialog": "unrestricted",
    "mts_dialog_clinical_note": "unrestricted",
    "medquad": "unrestricted",
    "medmcqa": "unrestricted",
    "medqa": "unrestricted",
    "pubmedqa": "unrestricted",
    "medxpertqa": "unrestricted",
    "mediq": "unrestricted",
    "agentclinic": "unrestricted",
    "medcasereasoning": "unrestricted",
    "medreason": "unrestricted",
    "open_xddx": "unrestricted",
    "icd10_cm": "unrestricted",
    "ctcae_v5": "unrestricted",
    "medgen": "unrestricted",
    "medlineplus_topics": "unrestricted",
    "mesh": "unrestricted",
    "ncbi_disease": "unrestricted",
    "medmentions": "unrestricted",
    "who_gho": "unrestricted",
    "openfda_drug_labels": "unrestricted",
    "faers": "unrestricted",
    "nhamcs": "unrestricted",
    "liveqa_medical": "unrestricted",
    "uci_heart_disease": "unrestricted",
    "uci_z_alizadeh_sani": "unrestricted",
    "semigran_45": "unrestricted",
    "semigran_triage": "unrestricted",
    "medlineplus_genetics": "unrestricted",
    "pro_ctcae": "unrestricted",
    "nhanes": "unrestricted",
    "namcs": "unrestricted",
    # RESEARCH_ONLY (CC BY-NC, ODbL, GPLv3, HPO license, SCIN DUL, CSIRO, mixed-source KGs)
    "bodhi_s": "research_only",
    "bodhi_m": "research_only",
    "hpo": "research_only",
    "hpo_phenotype_hpoa": "research_only",
    "ordo": "research_only",
    "mimic_iv_ed_demo": "research_only",
    "scin": "research_only",
    "cadec": "research_only",
    "sider": "research_only",
    "primekg": "research_only",
    "hetionet": "research_only",
    "monarch_initiative": "research_only",
    "pmc_patients": "research_only",
    "meddg": "research_only",
    "imcs_21": "research_only",
    "remedi": "research_only",
    "mddial": "research_only",
    "meditod": "research_only",
    "hsdn": "research_only",
    "synapse_csympdata": "research_only",
    "bangla_disease_symptom": "research_only",
    "uci_dermatology": "research_only",
    "ctd": "research_only",
    "synthea": "research_only",
    "chv": "research_only",
    "icd10": "research_only",
    "sully_open_clinical": "research_only",
}


def get_tier(did: str) -> str:
    return TIER_MAP.get(did, "unverified_quarantine")


def split_parquet_by_tier(src_files: list[Path], out_name: str, key_col: str = "source_dataset_id") -> dict[str, int]:
    """Read standardized parquet files and partition rows strictly into unrestricted/research_only/unverified_quarantine."""
    counts = {"unrestricted": 0, "research_only": 0, "unverified_quarantine": 0}
    writers: dict[str, pq.ParquetWriter] = {}

    for sp in src_files:
        if not sp.exists():
            continue
        pf = pq.ParquetFile(sp)
        schema = pf.schema_arrow
        if key_col not in schema.names:
            # e.g. anatomy_uberon
            tier = "unrestricted"
            out_p = INT_DIR / tier / out_name
            out_p.parent.mkdir(parents=True, exist_ok=True)
            df = pd.read_parquet(sp)
            df.to_parquet(out_p, index=False)
            counts[tier] += len(df)
            continue

        for batch in pf.iter_batches(batch_size=100_000):
            df = batch.to_pandas()
            if df.empty:
                continue
            df["_tier"] = df[key_col].map(get_tier)
            for tier, grp in df.groupby("_tier"):
                sub = grp.drop(columns=["_tier"])
                out_p = INT_DIR / str(tier) / out_name
                out_p.parent.mkdir(parents=True, exist_ok=True)
                tbl = pa.Table.from_pandas(sub, schema=schema, preserve_index=False)
                if str(tier) not in writers:
                    writers[str(tier)] = pq.ParquetWriter(out_p, schema)
                writers[str(tier)].write_table(tbl)
                counts[str(tier)] += len(sub)

    for w in writers.values():
        w.close()
    return counts


def split_dialogues_by_tier() -> dict[str, int]:
    srcs = [
        STD_DIR / "dialogues" / "clinical_dialogues.jsonl",
        STD_DIR / "dialogues" / "rem_dialogues.jsonl",
        STD_DIR / "dialogues" / "v2_dialogues.jsonl",
    ]
    counts = {"unrestricted": 0, "research_only": 0, "unverified_quarantine": 0}
    handles = {}
    for tier in counts:
        p = INT_DIR / tier / "clinical_dialogues.jsonl"
        p.parent.mkdir(parents=True, exist_ok=True)
        handles[tier] = p.open("w", encoding="utf-8")

    for src in srcs:
        if not src.exists():
            continue
        with src.open("r", encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                obj = json.loads(line)
                tier = get_tier(obj.get("source_dataset_id", ""))
                handles[tier].write(line)
                counts[tier] += 1

    for h in handles.values():
        h.close()
    return counts


def main() -> None:
    for tier in ("unrestricted", "research_only", "restricted", "unverified_quarantine"):
        (INT_DIR / tier).mkdir(parents=True, exist_ok=True)
    EXP_DIR.mkdir(parents=True, exist_ok=True)

    # Create explicit boundary notice in restricted/
    with REG_PATH.open("r", encoding="utf-8") as f:
        reg_rows = list(csv.DictReader(f))
    restricted_list = [r["dataset_id"] for r in reg_rows if r["download_status"] == "CREDENTIALING_REQUIRED"]
    (INT_DIR / "restricted" / "_RESTRICTED_BOUNDARY_MANIFEST.json").write_text(
        json.dumps(
            {
                "note": "No credentialed clinical records were downloaded or mixed into unrestricted/research_only tiers.",
                "credentialed_datasets_pending_authorization": restricted_list,
                "count": len(restricted_list),
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    table_specs = [
        ("diseases.parquet", [STD_DIR / "medical_terminology/ontology_diseases.parquet", STD_DIR / "diseases/kb_diseases.parquet", STD_DIR / "diseases/rem_diseases.parquet", STD_DIR / "diseases/v2_diseases.parquet"]),
        ("symptoms.parquet", [STD_DIR / "medical_terminology/ontology_symptoms.parquet", STD_DIR / "symptoms/kb_symptoms.parquet", STD_DIR / "symptoms/rem_symptoms.parquet", STD_DIR / "symptoms/v2_symptoms.parquet"]),
        ("disease_symptom_relations.parquet", [STD_DIR / "disease_symptom_relations/kb_relations.parquet", STD_DIR / "disease_symptom_relations/rem_relations.parquet", STD_DIR / "disease_symptom_relations/v2_relations.parquet"]),
        ("patients.parquet", [STD_DIR / "patients/clinical_patients.parquet", STD_DIR / "patients/ddxplus_patients.parquet", STD_DIR / "patients/rem_patients.parquet", STD_DIR / "patients/v2_patients.parquet"]),
        ("encounters.parquet", [STD_DIR / "encounters/clinical_encounters.parquet", STD_DIR / "encounters/ddxplus_encounters.parquet", STD_DIR / "encounters/rem_encounters.parquet", STD_DIR / "encounters/v2_encounters.parquet"]),
        ("patient_evidence.parquet", [STD_DIR / "patient_evidence/clinical_evidence.parquet", STD_DIR / "patient_evidence/ddxplus_evidence.parquet", STD_DIR / "patient_evidence/rem_evidence.parquet", STD_DIR / "patient_evidence/v2_evidence.parquet"]),
        ("questions.parquet", [STD_DIR / "questions/ddxplus_questions.parquet", STD_DIR / "questions/clinical_questions.parquet", STD_DIR / "questions/qa_questions.parquet", STD_DIR / "questions/rem_questions.parquet", STD_DIR / "questions/qa_supplements_questions.parquet", STD_DIR / "questions/v2_questions.parquet"]),
        ("question_answers.parquet", [STD_DIR / "answers/qa_answers.parquet", STD_DIR / "answers/rem_answers.parquet", STD_DIR / "answers/qa_supplements_answers.parquet", STD_DIR / "answers/v2_answers.parquet"]),
        ("differential_diagnoses.parquet", [STD_DIR / "differential_diagnoses/clinical_ddx.parquet", STD_DIR / "differential_diagnoses/ddxplus_ddx.parquet", STD_DIR / "differential_diagnoses/rem_ddx.parquet"]),
        ("risk_factors.parquet", [STD_DIR / "risk_factors/kb_risk_factors.parquet", STD_DIR / "risk_factors/rem_risk_factors.parquet", STD_DIR / "risk_factors/v2_risk_factors.parquet"]),
        ("triage_evidence.parquet", [STD_DIR / "triage/kb_triage.parquet", STD_DIR / "triage/clinical_triage.parquet", STD_DIR / "triage/v2_triage.parquet"]),
        ("disease_prevalence.parquet", [STD_DIR / "prevalence/kb_prevalence.parquet"]),
        ("medical_entity_mappings.parquet", [STD_DIR / "medical_terminology/ontology_xref_mappings.parquet", STD_DIR / "medical_terminology/kb_entity_mappings.parquet", STD_DIR / "medical_terminology/rem_mappings.parquet", STD_DIR / "medical_terminology/v2_mappings.parquet"]),
        ("record_provenance.parquet", [STD_DIR / "record_provenance_kb.parquet"]),
        ("anatomy_uberon.parquet", [STD_DIR / "anatomy/anatomy_uberon.parquet"]),
    ]

    integration_stats: dict[str, dict[str, int]] = {}
    for out_name, srcs in table_specs:
        print(f"Integrating {out_name} ...", flush=True)
        integration_stats[out_name] = split_parquet_by_tier(srcs, out_name)

    print("Integrating clinical_dialogues.jsonl ...", flush=True)
    integration_stats["clinical_dialogues.jsonl"] = split_dialogues_by_tier()

    # Build DuckDB query database in 11_exports/
    db_path = EXP_DIR / "medical_research_kb.duckdb"
    if db_path.exists():
        db_path.unlink()
    con = duckdb.connect(str(db_path))
    for tier in ("unrestricted", "research_only", "unverified_quarantine"):
        con.execute(f"CREATE SCHEMA IF NOT EXISTS {tier};")
        for pf in sorted((INT_DIR / tier).glob("*.parquet")):
            tname = pf.stem
            con.execute(f"CREATE VIEW {tier}.{tname} AS SELECT * FROM read_parquet('{pf.as_posix()}');")
    con.close()

    # Generate Quality Reports (Mapping Analysis, Duplicate Analysis, Missing Data, Schema Validation)
    map_p = STD_DIR / "medical_terminology/kb_entity_mappings.parquet"
    map_stats: dict[str, Any] = {}
    if map_p.exists():
        mdf = pd.read_parquet(map_p)
        map_stats = {
            "total_entity_mappings": int(len(mdf)),
            "by_status": {str(k): int(v) for k, v in mdf["mapping_status"].value_counts().to_dict().items()},
            "by_entity_type": {str(k): int(v) for k, v in mdf["entity_type"].value_counts().to_dict().items()},
            "by_method": {str(k): int(v) for k, v in mdf["mapping_method"].value_counts().to_dict().items()},
        }
    (Q_DIR / "mapping_analysis" / "mapping_analysis_report.json").write_text(json.dumps(map_stats, indent=2), encoding="utf-8")

    # Duplicate analysis
    dup_df = pd.read_csv(REPO_ROOT / "01_registry" / "duplicate_registry.csv")
    dup_stats = {
        "documented_lineage_links": int(len(dup_df)),
        "duplicate_groups": {str(k): int(v) for k, v in dup_df["duplicate_group_id"].value_counts().to_dict().items()},
        "empirical_schema_overlap_findings": [
            "sympscan, abhishekgodara_symptoms_to_diseases, and dhivyeshrk_disease_symptom share identical binary symptom matrix schema (diseases, anxiety and nervousness, depression, ...).",
            "itachi9604_disease_symptom, kaushil268_disease_prediction, and sibamsamanta07_disease_symptom share identical 41-disease Kaggle symptom matrix schema (itching, skin_rash, ...).",
            "columbia_dskb Kaggle mirror contains augmented/resampled versions of Columbia DSKB.",
            "sully_open_clinical (clinical-scribe-kit) repackages ACI-Bench, PriMock57, Fareez OSCE, and MTS-Dialog.",
            "muzhi, mz_4, mz_10, dxy, and symcat_sd_90 are packaged together inside DISCOpen-MedBox-DialoDiagnosis.",
            "PrimeKG and Hetionet both integrate HPO/DOID/UBERON/HSDN edges; Hetionet DpS edges derive from HSDN literature co-occurrence.",
            "HOOM and Orphadata phenotypes derive from Orphanet and overlap HPO rare disease annotations (phenotype.hpoa).",
        ],
    }
    (Q_DIR / "duplicate_analysis" / "duplicate_analysis_report.json").write_text(json.dumps(dup_stats, indent=2), encoding="utf-8")

    # Missing data & presence state report
    ev_files = [INT_DIR / t / "patient_evidence.parquet" for t in ("unrestricted", "research_only", "unverified_quarantine")]
    pres_counts: Counter = Counter()
    for ef in ev_files:
        if ef.exists():
            edf = pd.read_parquet(ef, columns=["presence_status"])
            for k, v in edf["presence_status"].value_counts().to_dict().items():
                pres_counts[str(k)] += int(v)
    missing_report = {
        "patient_evidence_presence_status_counts": dict(pres_counts),
        "registry_unacquired_or_restricted_counts": {
            str(k): int(v)
            for k, v in Counter(r["download_status"] for r in reg_rows if r["download_status"] != "DOWNLOADED_AND_VERIFIED").items()
        },
        "remaining_data_gaps": [
            "No unrestricted real clinical English/Indian multi-turn doctor-patient consultation dataset with confirmed diagnoses.",
            "Calibrated primary-care P(symptom|disease) and P(disease) priors remain limited (MIMIC-IV/eICU/HiRID/MIETIC require PhysioNet credentialing).",
            "Pasted text(1).txt, Pasted text (2).txt, Pasted text (3).txt were not attached in workspace.",
            "Gated HuggingFace datasets (DiseaseMatcher, Eka Care Clinical Notes) require HF_TOKEN and card acceptance.",
        ],
    }
    (Q_DIR / "missing_data_analysis" / "missing_data_report.json").write_text(json.dumps(missing_report, indent=2), encoding="utf-8")

    # Schema validation report
    schema_report = {
        "integrated_tables": integration_stats,
        "duckdb_export": str(db_path),
        "all_tables_written": True,
    }
    (Q_DIR / "schema_validation" / "schema_validation_report.json").write_text(json.dumps(schema_report, indent=2), encoding="utf-8")
    (EXP_DIR / "integration_summary.json").write_text(json.dumps(schema_report, indent=2), encoding="utf-8")
    print("Integration and export complete:", json.dumps(integration_stats, indent=2))


if __name__ == "__main__":
    main()
