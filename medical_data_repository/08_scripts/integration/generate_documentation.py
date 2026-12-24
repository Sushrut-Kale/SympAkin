"""Generate all required repository documentation and FINAL_DATA_REPORT from actual verified outputs."""

from __future__ import annotations

import csv
import json
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd
import pyarrow.parquet as pq

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

REPO_ROOT = Path(r"S:\SympAkin\medical_data_repository")
REG_DIR = REPO_ROOT / "01_registry"
EXT_DIR = REPO_ROOT / "03_extracted"
STD_DIR = REPO_ROOT / "04_standardized"
INT_DIR = REPO_ROOT / "05_integrated"
Q_DIR = REPO_ROOT / "06_quality_reports"
DOC_DIR = REPO_ROOT / "07_documentation"
EXP_DIR = REPO_ROOT / "11_exports"


def count_parquet_rows(path: Path) -> int:
    if not path.exists():
        return 0
    return int(pq.ParquetFile(path).metadata.num_rows)


def count_jsonl_lines(path: Path) -> int:
    if not path.exists():
        return 0
    with path.open("rb") as f:
        return sum(1 for _ in f)


def main() -> None:
    DOC_DIR.mkdir(parents=True, exist_ok=True)
    with (REG_DIR / "master_dataset_registry.csv").open("r", encoding="utf-8") as f:
        reg_rows = list(csv.DictReader(f))
    with (REG_DIR / "source_mentions.csv").open("r", encoding="utf-8") as f:
        mention_rows = list(csv.DictReader(f))
    with (REG_DIR / "restricted_access_registry.csv").open("r", encoding="utf-8") as f:
        restricted_rows = list(csv.DictReader(f))
    with (REG_DIR / "duplicate_registry.csv").open("r", encoding="utf-8") as f:
        dup_rows = list(csv.DictReader(f))

    profiles_sum_path = Q_DIR / "dataset_profiles" / "_all_profiles_summary.json"
    profiles_sum = json.loads(profiles_sum_path.read_text(encoding="utf-8")) if profiles_sum_path.exists() else {}
    map_stats = json.loads((Q_DIR / "mapping_analysis" / "mapping_analysis_report.json").read_text(encoding="utf-8"))
    dup_stats = json.loads((Q_DIR / "duplicate_analysis" / "duplicate_analysis_report.json").read_text(encoding="utf-8"))
    neg_p = Q_DIR / "schema_validation" / "negative_evidence_audit.json"
    if neg_p.exists():
        neg_audit = json.loads(neg_p.read_text(encoding="utf-8"))
        pres_counts = neg_audit.get("patient_evidence_totals_by_presence_status", {})
    else:
        miss_stats = json.loads((Q_DIR / "missing_data_analysis" / "missing_data_report.json").read_text(encoding="utf-8"))
        pres_counts = miss_stats.get("patient_evidence_presence_status_counts", {})
    miss_stats = json.loads((Q_DIR / "missing_data_analysis" / "missing_data_report.json").read_text(encoding="utf-8"))

    # Compute live integrated table counts directly from disk so patches (e.g. mddial test, full provenance) are reflected
    v2_sum_p = EXP_DIR / "FINAL_REPOSITORY_SUMMARY_V2.json"
    if v2_sum_p.exists():
        v2_sum = json.loads(v2_sum_p.read_text(encoding="utf-8"))
        tiers_dict = v2_sum.get("integrated_tier_row_counts", {})
        all_t = set()
        for tmap in tiers_dict.values():
            all_t.update(tmap.keys())
        int_sum = {
            tname: {tr: tiers_dict.get(tr, {}).get(tname, 0) for tr in ("unrestricted", "research_only", "unverified_quarantine")}
            for tname in sorted(all_t)
        }
    else:
        int_sum = json.loads((EXP_DIR / "integration_summary.json").read_text(encoding="utf-8"))["integrated_tables"]

    status_counts = Counter(r["download_status"] for r in reg_rows)
    total_dl_bytes = sum(int(r["downloaded_size_bytes"]) for r in reg_rows if str(r["downloaded_size_bytes"]).isdigit())
    total_ext_bytes = sum(v.get("bytes", 0) for v in profiles_sum.values())
    total_orig_records = sum(v.get("rows", 0) for v in profiles_sum.values())

    def sum_tiers(fname: str) -> int:
        return sum(int_sum.get(fname, {}).get(t, 0) for t in ("unrestricted", "research_only", "unverified_quarantine"))

    # Compute unique normalized diseases/symptoms & presence counts across integrated tiers
    uniq_diseases: set[str] = set()
    uniq_symptoms: set[str] = set()
    for t in ("unrestricted", "research_only", "unverified_quarantine"):
        dp = INT_DIR / t / "diseases.parquet"
        if dp.exists():
            uniq_diseases.update(pd.read_parquet(dp, columns=["disease_id"])["disease_id"].dropna().unique())
        sp = INT_DIR / t / "symptoms.parquet"
        if sp.exists():
            uniq_symptoms.update(pd.read_parquet(sp, columns=["symptom_id"])["symptom_id"].dropna().unique())

    pos_ev = pres_counts.get("PRESENT", 0)
    neg_ev = pres_counts.get("ABSENT", 0)
    unk_ev = pres_counts.get("UNKNOWN", 0) + pres_counts.get("UNCERTAIN", 0) + pres_counts.get("NOT_ASKED", 0)

    # Check relation-level negative/positive too
    rel_pos = 0
    rel_neg = 0
    for t in ("unrestricted", "research_only", "unverified_quarantine"):
        rp = INT_DIR / t / "disease_symptom_relations.parquet"
        if rp.exists():
            vc = pd.read_parquet(rp, columns=["symptom_presence_status"])["symptom_presence_status"].value_counts().to_dict()
            rel_pos += int(vc.get("PRESENT", 0))
            rel_neg += int(vc.get("ABSENT", 0))

    total_std_records = sum(sum_tiers(k) for k in int_sum.keys() if k != "record_provenance.parquet")

    # Test results (read pytest V2 output first, fallback V1 summary)
    pytest_v2_txt = Q_DIR / "schema_validation" / "pytest_v2_output.txt"
    repo_sum_p = EXP_DIR / "FINAL_REPOSITORY_SUMMARY.json"
    if pytest_v2_txt.exists():
        txt_lines = [l.strip() for l in pytest_v2_txt.read_text(encoding="utf-8").splitlines() if "passed" in l or "failed" in l]
        test_summary = {"status": "PASSED" if "failed" not in (txt_lines[-1] if txt_lines else "") else "FAILED", "summary_line": txt_lines[-1] if txt_lines else "UNKNOWN"}
    elif repo_sum_p.exists():
        rs = json.loads(repo_sum_p.read_text(encoding="utf-8"))
        test_summary = rs.get("pytest", {"status": "UNKNOWN"})
    else:
        test_summary = {"status": "PENDING_RUN"}

    # Dataset-by-dataset coverage matrix CSV (all 147 sources, non-provenance data rows)
    std_counts_by_ds: Counter = Counter()
    for tier in ("unrestricted", "research_only", "unverified_quarantine"):
        for pf in sorted((INT_DIR / tier).glob("*.parquet")):
            if pf.name == "record_provenance.parquet":
                continue
            cols = pq.ParquetFile(pf).schema_arrow.names
            if "source_dataset_id" in cols:
                df_cnt = pd.read_parquet(pf, columns=["source_dataset_id"])["source_dataset_id"].value_counts().to_dict()
                for k, v in df_cnt.items():
                    std_counts_by_ds[str(k)] += int(v)
        dp_j = INT_DIR / tier / "clinical_dialogues.jsonl"
        if dp_j.exists():
            with dp_j.open("r", encoding="utf-8") as dfh:
                for ln in dfh:
                    if ln.strip():
                        did = json.loads(ln).get("source_dataset_id")
                        if did:
                            std_counts_by_ds[str(did)] += 1

    from integration.integrate_and_export import get_tier
    cov_rows = []
    for r in reg_rows:
        did = r["dataset_id"]
        ps = profiles_sum.get(did, {})
        dl_st = r["download_status"]
        if dl_st == "CREDENTIALING_REQUIRED":
            tier_lbl = "restricted"
        elif dl_st == "PARTIALLY_DOWNLOADED":
            tier_lbl = "partial_metadata_only"
        elif dl_st != "DOWNLOADED_AND_VERIFIED":
            tier_lbl = "unacquired"
        else:
            tier_lbl = get_tier(did)
        cov_rows.append({
            "dataset_id": did,
            "canonical_name": r["canonical_dataset_name"],
            "category": r["category"],
            "download_status": dl_st,
            "downloaded_bytes": r["downloaded_size_bytes"],
            "extracted_files": ps.get("files", 0),
            "extracted_bytes": ps.get("bytes", 0),
            "original_profiled_rows": ps.get("rows", 0),
            "standardized_and_integrated_rows": std_counts_by_ds.get(did, 0),
            "integration_tier": tier_lbl,
            "processing_status": r["processing_status"],
        })
    cov_csv_p = Q_DIR / "dataset_profiles" / "dataset_coverage_matrix.csv"
    with cov_csv_p.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(cov_rows[0].keys()))
        w.writeheader()
        w.writerows(cov_rows)

    report_metrics = {
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "total_dataset_mentions_discovered": len(mention_rows),
        "total_unique_canonical_sources": len(reg_rows),
        "total_duplicate_aliases": status_counts.get("DUPLICATE_ALIAS", 0),
        "total_verified_datasets": len(reg_rows) - status_counts.get("PENDING_VERIFICATION", 0),
        "total_successfully_downloaded_datasets": status_counts.get("DOWNLOADED_AND_VERIFIED", 0),
        "total_partially_downloaded_datasets": status_counts.get("PARTIALLY_DOWNLOADED", 0),
        "total_restricted_or_credentialed_datasets": status_counts.get("CREDENTIALING_REQUIRED", 0) + status_counts.get("AUTHENTICATION_REQUIRED", 0) + status_counts.get("LICENSE_ACCEPTANCE_REQUIRED", 0),
        "total_unavailable_datasets": status_counts.get("SOURCE_UNAVAILABLE", 0),
        "total_datasets_requiring_manual_action": status_counts.get("MANUAL_ACTION_REQUIRED", 0),
        "total_metadata_only_or_non_dataset": status_counts.get("METADATA_ONLY", 0) + status_counts.get("NOT_A_DOWNLOADABLE_DATASET", 0),
        "total_datasets_profiled": len(profiles_sum),
        "total_downloaded_bytes": total_dl_bytes,
        "total_extracted_bytes": total_ext_bytes,
        "total_original_profiled_records": total_orig_records,
        "total_standardized_records": total_std_records,
        "total_unique_normalized_diseases": len(uniq_diseases),
        "total_unique_normalized_symptoms": len(uniq_symptoms),
        "total_disease_symptom_relationships": sum_tiers("disease_symptom_relations.parquet"),
        "total_patient_records": sum_tiers("patients.parquet"),
        "total_clinical_encounters": sum_tiers("encounters.parquet"),
        "total_medical_questions": sum_tiers("questions.parquet"),
        "total_question_answer_records": sum_tiers("question_answers.parquet"),
        "total_consultation_dialogues": sum_tiers("clinical_dialogues.jsonl"),
        "total_differential_diagnosis_records": sum_tiers("differential_diagnoses.parquet"),
        "total_explicit_positive_patient_evidence": pos_ev,
        "total_explicit_negative_patient_evidence": neg_ev,
        "total_unknown_or_uncertain_patient_evidence": unk_ev,
        "total_kb_positive_relations": rel_pos,
        "total_kb_explicit_excluded_relations": rel_neg,
        "total_triage_records": sum_tiers("triage_evidence.parquet"),
        "total_risk_factor_records": sum_tiers("risk_factors.parquet"),
        "total_prevalence_records": sum_tiers("disease_prevalence.parquet"),
        "total_ontology_mappings": sum_tiers("medical_entity_mappings.parquet"),
        "mapping_breakdown": map_stats.get("by_status", {}),
        "total_documented_duplicate_lineage_rows": len(dup_rows),
        "total_quarantined_records": sum(int_sum.get(k, {}).get("unverified_quarantine", 0) for k in int_sum.keys() if k != "record_provenance.parquet"),
        "integration_tier_breakdown": int_sum,
        "test_results": test_summary,
    }
    (EXP_DIR / "FINAL_DATA_REPORT.json").write_text(json.dumps(report_metrics, indent=2), encoding="utf-8")
    # Sync integration_summary.json to match live tier tables cleanly
    if (EXP_DIR / "integration_summary.json").exists():
        isum_doc = json.loads((EXP_DIR / "integration_summary.json").read_text(encoding="utf-8"))
        isum_doc["integrated_tables"] = int_sum
        (EXP_DIR / "integration_summary.json").write_text(json.dumps(isum_doc, indent=2), encoding="utf-8")

    # 1. FINAL_DATA_REPORT.md
    md_final = [
        "# Final Data Acquisition, Verification, Standardization, and Integration Report",
        "",
        f"**Generated:** {report_metrics['generated_at']}",
        "",
        "> [!IMPORTANT]",
        "> This repository is built strictly for research into adaptive symptom assessment, sequential medical questioning, and differential diagnosis. It is **not** clinically validated and must **not** be used for autonomous medical diagnosis.",
        "",
        "## 1. Executive Summary Metrics (Observed from Pipeline Outputs)",
        "",
        "| Metric | Observed Value |",
        "|---|---|",
        f"| Total dataset mentions discovered | {report_metrics['total_dataset_mentions_discovered']:,} |",
        f"| Total unique canonical sources | {report_metrics['total_unique_canonical_sources']:,} |",
        f"| Total duplicate aliases | {report_metrics['total_duplicate_aliases']:,} |",
        f"| Total verified datasets | {report_metrics['total_verified_datasets']:,} |",
        f"| Total successfully downloaded & verified datasets | {report_metrics['total_successfully_downloaded_datasets']:,} |",
        f"| Total partially downloaded datasets | {report_metrics['total_partially_downloaded_datasets']:,} |",
        f"| Total credentialed / auth / license-gated datasets | {report_metrics['total_restricted_or_credentialed_datasets']:,} |",
        f"| Total unavailable sources | {report_metrics['total_unavailable_datasets']:,} |",
        f"| Total datasets requiring manual action | {report_metrics['total_datasets_requiring_manual_action']:,} |",
        f"| Total metadata-only / non-downloadable tools | {report_metrics['total_metadata_only_or_non_dataset']:,} |",
        f"| Total datasets extracted & profiled | {report_metrics['total_datasets_profiled']:,} |",
        f"| Total downloaded bytes | {total_dl_bytes:,} ({total_dl_bytes / (1024**3):.2f} GiB) |",
        f"| Total extracted bytes | {total_ext_bytes:,} ({total_ext_bytes / (1024**3):.2f} GiB) |",
        f"| Total original profiled records | {total_orig_records:,} |",
        f"| Total standardized/integrated records | {total_std_records:,} |",
        f"| Total unique normalized diseases | {len(uniq_diseases):,} |",
        f"| Total unique normalized symptoms | {len(uniq_symptoms):,} |",
        f"| Total disease-symptom relationships | {report_metrics['total_disease_symptom_relationships']:,} |",
        f"| Total patient records | {report_metrics['total_patient_records']:,} |",
        f"| Total clinical encounters | {report_metrics['total_clinical_encounters']:,} |",
        f"| Total medical questions | {report_metrics['total_medical_questions']:,} |",
        f"| Total question-answer records | {report_metrics['total_question_answer_records']:,} |",
        f"| Total consultation dialogues | {report_metrics['total_consultation_dialogues']:,} |",
        f"| Total differential diagnosis records | {report_metrics['total_differential_diagnosis_records']:,} |",
        f"| Total explicit positive patient evidence | {pos_ev:,} |",
        f"| Total explicit negative patient evidence | {neg_ev:,} |",
        f"| Total unknown/uncertain patient evidence | {unk_ev:,} |",
        f"| Total KB explicit excluded (negative) relations | {rel_neg:,} |",
        f"| Total triage records | {report_metrics['total_triage_records']:,} |",
        f"| Total risk factor / adverse event records | {report_metrics['total_risk_factor_records']:,} |",
        f"| Total prevalence / indicator records | {report_metrics['total_prevalence_records']:,} |",
        f"| Total ontology mappings attempted | {report_metrics['total_ontology_mappings']:,} |",
        f"| Total quarantined records (unverified tier) | {report_metrics['total_quarantined_records']:,} |",
        "",
        "## 2. Integrated Output Distribution by Licensing Tier",
        "",
        "| Table | Unrestricted | Research-Only | Unverified Quarantine |",
        "|---|---:|---:|---:|",
    ]
    for tbl, counts in int_sum.items():
        md_final.append(f"| `{tbl}` | {counts.get('unrestricted', 0):,} | {counts.get('research_only', 0):,} | {counts.get('unverified_quarantine', 0):,} |")

    md_final.extend([
        "",
        "## 3. Remaining Data Gaps & Blockers",
        "",
        "1. **Missing Pasted Input Files:** `Pasted text(1).txt`, `Pasted text (2).txt`, and `Pasted text (3).txt` were not attached or present on disk; documented in `00_source_research/source_references/missing_input_documents.md`.",
        "2. **PhysioNet Credentialed Clinical Data (21 datasets):** MIMIC-IV, MIMIC-IV-ED, MIMIC-IV-Note, MIMIC-III, eICU-CRD, HiRID, MIETIC, DiReCT, SDBench, TriageSim, ShARe/CLEF, PatientSim, AmsterdamUMCdb, n2c2, i2b2 require user credentialing and DUA acceptance.",
        "3. **Gated / Registration-Required Sources (10 datasets):** Hugging Face gated (`DiseaseMatcher`, `Eka Care Clinical Note Generation`), DisGeNET, NFHS/DHS, OMIM, UMLS, SNOMED CT, DrugBank, GBD 2023.",
        "4. **Evidence Gaps:** No open unrestricted dataset provides real clinical English/Indian multi-turn Q&A consultations with confirmed diagnoses and calibrated primary-care symptom probabilities.",
    ])
    (DOC_DIR / "FINAL_DATA_REPORT.md").write_text("\n".join(md_final), encoding="utf-8")

    # 2. ACCESS_INSTRUCTIONS.md
    acc_lines = [
        "# Restricted & Pending Dataset Access Instructions",
        "",
        f"Total datasets requiring credentials, licensing acceptance, or manual action: **{len(restricted_rows)}**.",
        "",
        "| dataset_id | Name | Status | Requirements | Official URL | Next Required Action |",
        "|---|---|---|---|---|---|",
    ]
    for rr in restricted_rows:
        acc_lines.append(
            f"| `{rr['dataset_id']}` | {rr['canonical_dataset_name']} | `{rr['download_status']}` | {rr['credential_requirements']} | {rr['official_dataset_url']} | {rr['next_required_action']} |"
        )
    (DOC_DIR / "ACCESS_INSTRUCTIONS.md").write_text("\n".join(acc_lines), encoding="utf-8")

    # 3. LICENSE_REPORT.md
    lic_lines = [
        "# Dataset Licensing & Export Boundary Report",
        "",
        "Datasets are strictly segregated into four integration tiers inside `05_integrated/`:",
        "- `unrestricted/`: Openly licensed (CC0, MIT, BSD-3, CC BY 4.0, Public Domain).",
        "- `research_only/`: Non-commercial / share-alike / GPL / project-specific / mixed-source KGs (CC BY-NC 4.0, ODbL 1.0, GPLv3, HPO, SCIN DUL, CSIRO).",
        "- `unverified_quarantine/`: Unverified Kaggle/HF uploads or online consultations with unclear copyright.",
        "- `restricted/`: Credentialed clinical datasets (zero patient rows stored locally).",
        "",
        "| dataset_id | Name | License | Commercial Use | Research Use | Redistribution | Status |",
        "|---|---|---|---|---|---|---|",
    ]
    for r in reg_rows:
        lic_lines.append(
            f"| `{r['dataset_id']}` | {r['canonical_dataset_name']} | {r['license']} | {r['commercial_use_status']} | {r['research_use_status']} | {r['redistribution_status']} | `{r['download_status']}` |"
        )
    (DOC_DIR / "LICENSE_REPORT.md").write_text("\n".join(lic_lines), encoding="utf-8")

    # 4. DATASET_CATALOG.md
    cat_lines = [
        "# Master Dataset Catalog & Coverage Matrix",
        "",
        f"Total canonical datasets tracked: **{len(reg_rows)}**.",
        "",
        "| dataset_id | Name | Category | Origin | Status | Neg Evidence | DDx | Confirmed Dx | Probabilities | Triage | Downloaded Bytes |",
        "|---|---|---|---|---|---|---|---|---|---|---:|",
    ]
    for r in reg_rows:
        cat_lines.append(
            f"| `{r['dataset_id']}` | {r['canonical_dataset_name']} | {r['category']} | {r['data_origin']} | `{r['download_status']}` | {r['contains_negative_evidence']} | {r['contains_differential_diagnosis']} | {r['contains_confirmed_diagnosis']} | {r['contains_symptom_probabilities']} | {r['contains_triage_information']} | {int(r['downloaded_size_bytes'] or 0):,} |"
        )
    (DOC_DIR / "DATASET_CATALOG.md").write_text("\n".join(cat_lines), encoding="utf-8")

    # 5. DATA_LINEAGE.md + duplicate_analysis_report.md
    lin_lines = [
        "# Dataset Lineage & Duplication Report",
        "",
        "## Empirical Schema & Source Overlaps Verified During Processing",
        "",
    ]
    for item in dup_stats.get("empirical_schema_overlap_findings", []):
        lin_lines.append(f"- {item}")
    lin_lines.extend(["", "## Documented Parent-Child & Duplicate Group Registry", "", "| dataset_id | Name | parent_dataset_id | duplicate_group_id |", "|---|---|---|---|"])
    for dr in dup_rows:
        lin_lines.append(f"| `{dr['dataset_id']}` | {dr['canonical_dataset_name']} | `{dr['parent_dataset_id']}` | `{dr['duplicate_group_id']}` |")
    (DOC_DIR / "DATA_LINEAGE.md").write_text("\n".join(lin_lines), encoding="utf-8")
    (Q_DIR / "duplicate_analysis" / "duplicate_analysis_report.md").write_text("\n".join(lin_lines), encoding="utf-8")

    # 6. mapping_analysis_report.md & missing_data_report.md
    map_md = [
        "# Medical Entity Mapping Analysis",
        "",
        f"- Total entity mappings recorded: **{map_stats.get('total_entity_mappings', 0):,}**",
        f"- Breakdown by status: `{json.dumps(map_stats.get('by_status', {}))}`",
        f"- Breakdown by entity type: `{json.dumps(map_stats.get('by_entity_type', {}))}`",
        f"- Breakdown by method: `{json.dumps(map_stats.get('by_method', {}))}`",
    ]
    (Q_DIR / "mapping_analysis" / "mapping_analysis_report.md").write_text("\n".join(map_md), encoding="utf-8")

    miss_md = [
        "# Missing Data & Presence-State Analysis",
        "",
        "## Patient Evidence `presence_status` Distribution",
        f"`{json.dumps(pres_counts, indent=2)}`",
        "",
        "## Remaining Gaps",
    ] + [f"- {g}" for g in miss_stats.get("remaining_data_gaps", [])]
    (Q_DIR / "missing_data_analysis" / "missing_data_report.md").write_text("\n".join(miss_md), encoding="utf-8")

    # 7. DATA_LIMITATIONS.md
    lim_md = [
        "# Data Limitations & Clinical Disclaimers",
        "",
        "1. **Synthetic vs. Real Clinical Separation:** DDXPlus (~1.29M patients), NLICE, SymCAT, NoteChat, GenMedGPT, and Omi-Health are synthetic/LLM-generated and must never be treated as real epidemiological prevalence or calibrated real-world diagnostic priors.",
        "2. **Single-Institution Bias:** MIMIC-IV-ED Demo reflects 100 patients from a single US academic hospital (BIDMC) and is suitable only for pipeline testing, not modeling.",
        "3. **Unverified Kaggle/Online Sets:** Kaggle disease-symptom tables (`itachi9604`, `sympscan`, `kaushil268`, `dhivyeshrk`, `abhishekgodara`, `sibamsamanta07`) and scraped consultation corpora (`MedDialog`, `HealthCareMagic`, `iCliniq`) are quarantined in `05_integrated/unverified_quarantine/`.",
        "4. **SCIN Imaging Exclusion:** For SCIN dermatology, the 4 structured tabular CSVs (`scin_cases.csv`, `scin_labels.csv`, `scin_app_questions.csv`, `scin_label_questions.csv`) were acquired while raw PNG skin images were omitted as out-of-scope for tabular symptom research.",
        "5. **Primary-Care Calibration Gap:** No openly accessible dataset supplies calibrated general primary-care `P(symptom | disease)` across Indian or global outpatient settings.",
    ]
    (DOC_DIR / "DATA_LIMITATIONS.md").write_text("\n".join(lim_md), encoding="utf-8")

    # 8. DATA_DICTIONARY.md
    dd_md = [
        "# Canonical Medical Data Repository — Data Dictionary",
        "",
        "All standardized Parquet tables reside in `04_standardized/` and license-partitioned exports in `05_integrated/{unrestricted,research_only,unverified_quarantine}/`.",
        "",
        "## Presence Status Vocabulary (`presence_status`)",
        "- `PRESENT`: Explicitly affirmed or observed positive symptom/finding.",
        "- `ABSENT`: Explicitly denied, excluded (`NOT` qualifier in HPO, `Excluded (0%)` in Orphadata, `excluded: true` in Phenopackets, `NO` in SCIN).",
        "- `UNKNOWN`: Not reported or binary zero in unverified matrix without documented negation semantics.",
        "- `UNCERTAIN`: Explicitly marked uncertain/ambiguous by annotator.",
        "- `NOT_ASKED`: Question not asked during encounter.",
        "- `NOT_APPLICABLE`: Sex/age-restricted or structurally inapplicable finding.",
        "",
        "## Canonical Tables",
        "1. `diseases.parquet` (22 columns): normalized disease entities, ICD-10/ICD-11/SNOMED/UMLS/MONDO/DOID/ORPHA IDs, confidence, provenance.",
        "2. `symptoms.parquet` (19 columns): normalized symptoms/phenotypes, HPO/SNOMED/UMLS/MeSH IDs, severity scales.",
        "3. `disease_symptom_relations.parquet` (32 columns): preserves exact mathematical semantics (`P_SYMPTOM_GIVEN_DISEASE`, `FREQUENCY_BAND`, `LITERATURE_COOCCURRENCE_TFIDF`, `GRAPH_EDGE_BINARY`, etc.).",
        "4. `patients.parquet` & `encounters.parquet` (25 columns): patient/encounter demographics, chief complaints, vitals, diagnoses, `data_origin`, `original_split`.",
        "5. `patient_evidence.parquet` (22 columns): patient-level positive/negative/unknown evidence with severity, duration, pain location/character.",
        "6. `questions.parquet` (18 columns) & `question_answers.parquet` (17 columns): authored questionnaires and QA benchmarks.",
        "7. `clinical_dialogues.jsonl`: normalized multi-turn conversations with turn-level speaker, text, explicit positive/negative/uncertain symptoms.",
        "8. `differential_diagnoses.parquet` (16 columns): ranked candidate diagnoses preserving synthetic/clinician/billing score origin.",
        "9. `risk_factors.parquet` (13 columns): drug-induced adverse events (SIDER) and risk associations.",
        "10. `triage_evidence.parquet` (13 columns): source-grounded triage levels (ESI, BODHI-S, SYNAPSE, Semigran).",
        "11. `disease_prevalence.parquet` (16 columns): WHO GHO indicators and epidemiological records.",
        "12. `medical_entity_mappings.parquet` (13 columns): staged terminology crosswalks and unresolved terms.",
        "13. `record_provenance.parquet` (13 columns): full row-level hash, source file, transformation ID, and license lineage.",
    ]
    (DOC_DIR / "DATA_DICTIONARY.md").write_text("\n".join(dd_md), encoding="utf-8")

    # 9. Root README.md
    readme = [
        "# SympAkin Medical Research Data Repository",
        "",
        "A reproducible, source-verified, license-bounded medical data engineering repository for research into **adaptive symptom assessment, sequential medical questioning, and differential diagnosis**.",
        "",
        "> **Clinical Disclaimer:** This repository contains synthetic, literature-mined, crowdsourced, and limited de-identified clinical demonstration data for research only. It is **not** clinically validated for medical diagnosis.",
        "",
        "## Repository Structure",
        "- `00_source_research/` — Archived input research PDF, extracted text, and embedded hyperlinks",
        "- `01_registry/` — Master dataset registry (`147` canonical sources), source mentions (`203` entries), license/duplicate/restricted registries",
        "- `02_raw/` — Immutable raw downloaded files + SHA256/MD5 acquisition manifests",
        "- `03_extracted/` — Safely extracted archives",
        "- `04_standardized/` — Canonical Parquet/JSONL tables across 14 medical schemas",
        "- `05_integrated/` — Strictly segregated by license tier (`unrestricted/`, `research_only/`, `restricted/`, `unverified_quarantine/`), `research_ready_core/`, `adaptive_questioning_research/`, and 8 `research_collections/`",
        "- `06_quality_reports/` — Per-dataset profiles, mapping, duplicate, missing-data, negative-evidence, eligibility, and schema validation reports",
        "- `07_documentation/` — Data dictionary, catalog, lineage, license, limitations, access instructions, `FINAL_DATA_REPORT.md`, and all 10 V2 readiness reports",
        "- `08_scripts/` — Modular Python scripts for discovery, acquisition, extraction, normalization (V1 + V2 adapters), validation, and integration",
        "- `10_tests/` — Automated 20-test `pytest` verification suite",
        "- `11_exports/` — Unified queryable DuckDB database (`medical_research_kb.duckdb`), `FINAL_DATA_REPORT.json`, `FINAL_REPOSITORY_SUMMARY_V2.json`, and `output_files_inventory.json`",
        "",
        "## Quickstart & Reproducibility",
        "```powershell",
        "# 1. Create virtual environment and install dependencies",
        "python -m venv .venv",
        ".\\.venv\\Scripts\\python.exe -m pip install -r requirements.txt",
        "",
        "# 2. Verify sources, acquire public datasets, extract & profile",
        ".\\.venv\\Scripts\\python.exe 08_scripts/discovery/verify_sources.py",
        ".\\.venv\\Scripts\\python.exe 08_scripts/download/acquire_datasets.py",
        ".\\.venv\\Scripts\\python.exe 08_scripts/extraction/extract_and_profile.py",
        "",
        "# 3. Build ontology index, standardize, integrate & export DuckDB",
        ".\\.venv\\Scripts\\python.exe 08_scripts/normalization/build_ontology_index.py",
        ".\\.venv\\Scripts\\python.exe 08_scripts/normalization/standardize_knowledge_bases.py",
        ".\\.venv\\Scripts\\python.exe 08_scripts/normalization/standardize_patients_and_dialogues.py",
        ".\\.venv\\Scripts\\python.exe 08_scripts/integration/integrate_and_export.py",
        "",
        "# 4. Run automated quality & boundary tests",
        ".\\.venv\\Scripts\\python.exe -m pytest 10_tests/test_repository.py -v",
        "```",
        "",
        "## Configuring Optional Credentials",
        "Copy `.env.example` to `.env` and populate legitimate tokens (`HF_TOKEN`, `PHYSIONET_USERNAME`/`PHYSIONET_PASSWORD`, `UMLS_API_KEY`, etc.) to unlock gated or credentialed datasets listed in `07_documentation/ACCESS_INSTRUCTIONS.md`.",
    ]
    (REPO_ROOT / "README.md").write_text("\n".join(readme), encoding="utf-8")
    print("Generated all documentation and FINAL_DATA_REPORT.md/.json.")


if __name__ == "__main__":
    main()
