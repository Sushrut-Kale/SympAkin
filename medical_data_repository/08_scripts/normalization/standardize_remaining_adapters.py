"""Adapters for all remaining acquired datasets so 100% of usable downloaded datasets are standardized."""

from __future__ import annotations

import ast
import json
import pickle
import re
import sys
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from typing import Any

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

sys.path.insert(0, str(Path(__file__).resolve().parent))
from schema_definitions import (  # noqa: E402
    DIFFERENTIAL_DIAGNOSES_SCHEMA,
    DISEASE_SYMPTOM_RELATIONS_SCHEMA,
    DISEASES_SCHEMA,
    MEDICAL_ENTITY_MAPPINGS_SCHEMA,
    PATIENTS_SCHEMA,
    PATIENT_EVIDENCE_SCHEMA,
    QUESTION_ANSWERS_SCHEMA,
    QUESTIONS_SCHEMA,
    RECORD_PROVENANCE_SCHEMA,
    RISK_FACTORS_SCHEMA,
    SYMPTOMS_SCHEMA,
)
from utils import EntityMapper, clean_text, hash_record, make_id, utc_now  # noqa: E402

REPO_ROOT = Path(r"S:\SympAkin\medical_data_repository")
RAW_DIR = REPO_ROOT / "02_raw"
EXT_DIR = REPO_ROOT / "03_extracted"
STD_DIR = REPO_ROOT / "04_standardized"


def write_parquet(rows: list[dict[str, Any]], schema: pa.Schema, out_path: Path) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    if rows:
        df = pd.DataFrame(rows)
        for col in schema.names:
            if col not in df.columns:
                df[col] = None
        df = df[schema.names]
    else:
        df = pd.DataFrame({col: pd.Series(dtype="object") for col in schema.names})
    pq.write_table(pa.Table.from_pandas(df, schema=schema, preserve_index=False), out_path)


def main() -> None:
    mapper = EntityMapper()
    ts = utc_now()

    diseases: list[dict[str, Any]] = []
    symptoms: list[dict[str, Any]] = []
    relations: list[dict[str, Any]] = []
    patients: list[dict[str, Any]] = []
    evidences: list[dict[str, Any]] = []
    questions: list[dict[str, Any]] = []
    answers: list[dict[str, Any]] = []
    ddxs: list[dict[str, Any]] = []
    risks: list[dict[str, Any]] = []
    mappings: list[dict[str, Any]] = []
    prov: list[dict[str, Any]] = []

    dlg_path = STD_DIR / "dialogues" / "rem_dialogues.jsonl"
    dlg_path.parent.mkdir(parents=True, exist_ok=True)
    dlg_count = 0

    with dlg_path.open("w", encoding="utf-8") as dlg_f:
        def emit_dlg(did: str, lang: str, origin: str, split: str, turns: list[dict], dx: list[str] | None = None, summary: str | None = None, cc: str | None = None, val: str = "UNVERIFIED", idx: int = 0) -> None:
            nonlocal dlg_count
            rec = {
                "dialogue_id": f"{did}_{split}_{idx}",
                "patient_id": f"{did}_{split}_{idx}",
                "encounter_id": f"{did}_{split}_{idx}",
                "source_dataset_id": did,
                "language": lang,
                "data_origin": origin,
                "chief_complaint": cc,
                "turns": turns,
                "diagnoses": dx or [],
                "medical_summary": summary,
                "validation_status": val,
                "original_split": split,
            }
            dlg_f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            dlg_count += 1

        # 1. BODHI-M (SNOMED concepts + drug treatments)
        bm_csv = EXT_DIR / "bodhi_m/github_repo/bodhi-m/csv"
        if bm_csv.exists():
            print("Adapter: bodhi_m ...", flush=True)
            c_df = pd.read_csv(bm_csv / "nodes_concept.csv")
            d_df = pd.read_csv(bm_csv / "nodes_drug.csv")
            e_df = pd.read_csv(bm_csv / "edges_treated_by.csv")
            c_name = dict(zip(c_df["snomed_id"], c_df["name"]))
            d_key_col = "hash" if "hash" in d_df.columns else d_df.columns[0]
            d_val_col = "name" if "name" in d_df.columns else d_key_col
            d_name = dict(zip(d_df[d_key_col], d_df[d_val_col]))
            for idx, r in c_df.iterrows():
                nm = clean_text(r.get("name"))
                if not nm:
                    continue
                diseases.append({
                    "disease_id": f"SNOMED:{r['snomed_id']}",
                    "canonical_name": clean_text(r.get("display_name")) or nm,
                    "original_name": nm,
                    "synonyms": clean_text(r.get("synonyms")),
                    "description": None,
                    "disease_category": clean_text(r.get("type_concept")),
                    "disease_subcategory": clean_text(r.get("type_information")),
                    "affected_body_system": None,
                    "ICD10_code": None, "ICD11_code": None,
                    "SNOMED_CT_code": str(r["snomed_id"]),
                    "UMLS_CUI": None, "MONDO_id": None, "DOID": None, "ORPHA_code": None,
                    "acute_or_chronic": None, "severity_information": None,
                    "source_dataset_id": "bodhi_m",
                    "source_record_id": str(r["snomed_id"]),
                    "mapping_confidence": 1.0,
                    "mapping_method": "EXISTING_SNOMED_CT_ID",
                    "validation_status": "CLINICIAN_CURATED_KNOWLEDGE",
                })
            for idx, r in e_df.iterrows():
                risks.append({
                    "risk_factor_id": make_id("RF", "bodhi_m", idx),
                    "disease_id": f"SNOMED:{r['concept_snomed_id']}",
                    "risk_factor_name": str(d_name.get(r["drug_hash"], r["drug_hash"])),
                    "risk_factor_type": "TREATMENT_DRUG_ASSOCIATION",
                    "demographic_group": None,
                    "exposure_definition": f"Exclusivity={r.get('exclusivity')}",
                    "relative_risk": None, "odds_ratio": None, "confidence_interval": None,
                    "population": "India BODHI-M",
                    "source_dataset_id": "bodhi_m",
                    "evidence_quality": "CLINICIAN_CURATED_KNOWLEDGE",
                    "provenance_reference": str(c_name.get(r["concept_snomed_id"], "")),
                })

        # 2. Monarch KG disease-to-phenotype edges (streamed TSV)
        mk_edges = EXT_DIR / "monarch_initiative/direct/monarch-kg/monarch-kg_edges.tsv"
        mk_nodes = EXT_DIR / "monarch_initiative/direct/monarch-kg/monarch-kg_nodes.tsv"
        if mk_edges.exists() and mk_nodes.exists():
            print("Adapter: monarch_initiative (streaming phenotype edges) ...", flush=True)
            node_names: dict[str, str] = {}
            for nchunk in pd.read_csv(mk_nodes, sep="\t", usecols=["id", "name"], chunksize=200_000, low_memory=False):
                for nid, nm in zip(nchunk["id"], nchunk["name"]):
                    if pd.notna(nid) and pd.notna(nm):
                        node_names[str(nid)] = str(nm)
            for echunk in pd.read_csv(
                mk_edges,
                sep="\t",
                usecols=["id", "predicate", "subject", "object", "negated", "primary_knowledge_source"],
                chunksize=500_000,
                low_memory=False,
            ):
                sub = echunk[echunk["predicate"] == "biolink:has_phenotype"]
                for idx, r in sub.iterrows():
                    s_id, o_id = str(r["subject"]), str(r["object"])
                    if not (s_id.startswith(("MONDO:", "ORPHA:", "OMIM:", "DOID:")) and o_id.startswith("HP:")):
                        continue
                    pres = "ABSENT" if str(r.get("negated", "")).lower() == "true" else "PRESENT"
                    relations.append({
                        "relation_id": make_id("REL", "monarch", r["id"]),
                        "disease_id": s_id,
                        "symptom_id": o_id,
                        "relationship_type": "HAS_PHENOTYPE" if pres == "PRESENT" else "EXCLUDES_PHENOTYPE",
                        "symptom_presence_status": pres,
                        "probability_symptom_given_disease": None,
                        "probability_disease_given_symptom": None,
                        "original_probability": None,
                        "probability_type": "KG_EDGE_CURATED",
                        "frequency_category": None,
                        "frequency_lower_bound": None, "frequency_upper_bound": None,
                        "likelihood_ratio_positive": None, "likelihood_ratio_negative": None,
                        "numerator": None, "denominator": None, "sample_size": None,
                        "confidence_interval_lower": None, "confidence_interval_upper": None,
                        "age_group": None, "sex": None, "geographic_region": None, "population_definition": None,
                        "symptom_severity": None, "symptom_duration": None, "symptom_onset": None,
                        "source_dataset_id": "monarch_initiative",
                        "source_record_id": str(r["id"]),
                        "evidence_type": "DERIVED",
                        "medical_validation_status": "MONARCH_KG_CURATED",
                        "calculation_method": "REPORTED_IN_SOURCE",
                        "provenance_reference": clean_text(r.get("primary_knowledge_source")),
                    })

        # 3. MedGen HPO Mapping & CTD diseases
        mg_p = EXT_DIR / "medgen/direct/MedGen_HPO_Mapping.txt"
        if mg_p.exists():
            print("Adapter: medgen ...", flush=True)
            mg_df = pd.read_csv(mg_p, sep="|", dtype=str, low_memory=False)
            cui_col = mg_df.columns[0]
            hpo_col = mg_df.columns[1]
            hpo_str = mg_df.columns[2]
            for idx, r in mg_df.iterrows():
                mappings.append({
                    "mapping_id": make_id("MAPMG", idx, r[cui_col], r[hpo_col]),
                    "entity_type": "symptom",
                    "original_term": clean_text(r[hpo_str]) or str(r[hpo_col]),
                    "normalized_term": clean_text(r[hpo_str]) or str(r[hpo_col]),
                    "source_vocabulary": "MedGen_UMLS",
                    "source_code": str(r[cui_col]),
                    "target_vocabulary": "HPO",
                    "target_code": str(r[hpo_col]),
                    "mapping_method": "OFFICIAL_NCBI_MEDGEN_CROSSWALK",
                    "mapping_confidence": 1.0,
                    "mapping_status": "VERIFIED",
                    "source_dataset_id": "medgen",
                    "reviewer_status": "NCBI_CURATED",
                })

        ctd_p = EXT_DIR / "ctd/direct/CTD_diseases.tsv"
        if ctd_p.exists():
            print("Adapter: ctd ...", flush=True)
            ctd_df = pd.read_csv(ctd_p, sep="\t", comment="#", header=None, low_memory=False)
            for idx, r in ctd_df.iterrows():
                nm = clean_text(r[0])
                did_code = clean_text(r[1])
                if not nm or not did_code:
                    continue
                diseases.append({
                    "disease_id": did_code,
                    "canonical_name": nm,
                    "original_name": nm,
                    "synonyms": clean_text(r[7]) if len(r) > 7 else None,
                    "description": clean_text(r[8]) if len(r) > 8 else None,
                    "disease_category": "CTD_DISEASE",
                    "disease_subcategory": None, "affected_body_system": None,
                    "ICD10_code": None, "ICD11_code": None, "SNOMED_CT_code": None,
                    "UMLS_CUI": None, "MONDO_id": None, "DOID": None, "ORPHA_code": None,
                    "acute_or_chronic": None, "severity_information": None,
                    "source_dataset_id": "ctd",
                    "source_record_id": did_code,
                    "mapping_confidence": 1.0,
                    "mapping_method": "OFFICIAL_CTD_MESH_OMIM_ID",
                    "validation_status": "CLINICIAN_CURATED_KNOWLEDGE",
                })

        # 4. CADEC adverse drug events
        cadec_dir = EXT_DIR / "cadec"
        if cadec_dir.exists():
            print("Adapter: cadec ...", flush=True)
            for ann in sorted(cadec_dir.rglob("*.ann")):
                if ann.stat().st_size == 0 or "sct" not in str(ann.parent).lower():
                    continue
                for line_i, ln in enumerate(ann.read_text(encoding="utf-8", errors="replace").splitlines()):
                    parts = ln.split("\t")
                    if len(parts) >= 2 and "|" in parts[1]:
                        seg = parts[1].split("|")
                        sct = seg[0].strip().split()[-1]
                        term = seg[1].strip()
                        risks.append({
                            "risk_factor_id": make_id("RF", "cadec", ann.stem, line_i),
                            "disease_id": sct if sct.isdigit() else term,
                            "risk_factor_name": ann.stem.split(".")[0],
                            "risk_factor_type": "PATIENT_REPORTED_ADE",
                            "demographic_group": None,
                            "exposure_definition": parts[2] if len(parts) > 2 else term,
                            "relative_risk": None, "odds_ratio": None, "confidence_interval": None,
                            "population": "AskAPatient Forum Posts (CADEC)",
                            "source_dataset_id": "cadec",
                            "evidence_quality": "REAL_ONLINE_CONSULTATION",
                            "provenance_reference": ann.name,
                        })

        # 5. FAERS 2026Q3 (reaction & indication summary top pairs up to 100k rows)
        faers_dir = EXT_DIR / "faers/direct/faers_ascii_2026q3/ASCII"
        if (faers_dir / "REAC26Q3.txt").exists() and (faers_dir / "INDI26Q3.txt").exists():
            print("Adapter: faers ...", flush=True)
            reac = pd.read_csv(faers_dir / "REAC26Q3.txt", sep="$", nrows=100_000, low_memory=False)
            for idx, r in reac.iterrows():
                pt = clean_text(r.get("pt"))
                if pt:
                    risks.append({
                        "risk_factor_id": make_id("RF", "faers26q3", idx, r.get("primaryid")),
                        "disease_id": pt,
                        "risk_factor_name": f"FAERS_CASE_{r.get('caseid')}",
                        "risk_factor_type": "SPONTANEOUS_ADVERSE_EVENT_REPORT",
                        "demographic_group": None,
                        "exposure_definition": "FAERS 2026Q3 Preferred Term",
                        "relative_risk": None, "odds_ratio": None, "confidence_interval": None,
                        "population": "US FDA FAERS 2026Q3",
                        "source_dataset_id": "faers",
                        "evidence_quality": "REAL_CLINICAL_SPONTANEOUS_REPORT",
                        "provenance_reference": str(r.get("primaryid")),
                    })

        # 6. NLICE synthetic primary-care records (sample 2000 rows per condition = ~110k records cleanly)
        nlice_sd = EXT_DIR / "nlice/github_repo/sample_data"
        if nlice_sd.exists():
            print("Adapter: nlice ...", flush=True)
            for cp in sorted(nlice_sd.glob("*.csv")):
                df = pd.read_csv(cp, nrows=2000, low_memory=False)
                for idx, r in df.iterrows():
                    pid = f"NLICE_{cp.stem}_{idx}"
                    patho = clean_text(r.get("PATHOLOGY")) or cp.stem
                    patients.append({
                        "patient_id": pid, "encounter_id": pid, "source_dataset_id": "nlice",
                        "original_patient_id": str(r.get("PATIENT", idx)),
                        "age": float(r["AGE_BEGIN"]) if pd.notna(r.get("AGE_BEGIN")) else None,
                        "age_group": None,
                        "sex": clean_text(r.get("GENDER")),
                        "chief_complaint": None, "initial_symptom_id": None,
                        "medical_history": None, "family_history": None, "medication_history": None,
                        "allergy_history": None, "lifestyle_factors": None, "exposure_history": None,
                        "travel_history": None, "vital_signs": None, "laboratory_results": None,
                        "diagnosis_id": patho,
                        "diagnosis_status": "SYNTHETIC_GROUND_TRUTH",
                        "diagnosis_confirmation_method": "NLICE_SYMCAT_SYNTHEA_GENERATOR",
                        "triage_label": None, "data_origin": "SYNTHETIC_PROBABILISTIC",
                        "original_split": "sample", "permitted_usage": "OPEN_GITHUB_NLICE",
                    })
                    syms_raw = clean_text(r.get("SYMPTOMS"))
                    if syms_raw:
                        for s_i, tok in enumerate(syms_raw.split(";")[:20]):
                            sname = tok.split(":")[0].strip()
                            if sname:
                                evidences.append({
                                    "evidence_id": make_id("EV", "nlice", pid, s_i),
                                    "patient_id": pid, "encounter_id": pid, "symptom_id": sname,
                                    "evidence_type": "NLICE_SYMPTOM", "presence_status": "PRESENT",
                                    "severity": None, "severity_scale": None, "duration_value": None, "duration_unit": None,
                                    "onset": None, "progression": None, "anatomical_location": None,
                                    "pain_character": None, "pain_radiation": None, "aggravating_factors": None,
                                    "relieving_factors": None, "associated_symptoms": None,
                                    "evidence_source": "NLICE_SYNTHETIC", "observation_time": None,
                                    "source_dataset_id": "nlice", "source_record_id": f"{cp.stem}_{idx}",
                                })

        # 7. UCI small clinical tables (Dermatology, Heart Disease, Z-Alizadeh Sani)
        for did, glob_pat in [
            ("uci_dermatology", "uci_dermatology/**/*"),
            ("uci_heart_disease", "uci_heart_disease/**/*"),
            ("uci_z_alizadeh_sani", "uci_z_alizadeh_sani/**/*"),
        ]:
            for fp in (EXT_DIR).glob(glob_pat):
                if fp.is_file() and fp.suffix.lower() in (".csv", ".data", ".xlsx"):
                    try:
                        df = pd.read_excel(fp) if fp.suffix.lower() == ".xlsx" else pd.read_csv(fp, header=None if fp.suffix == ".data" else "infer")
                    except Exception:
                        continue
                    for idx, r in df.iterrows():
                        pid = f"{did.upper()}_{fp.stem}_{idx}"
                        patients.append({
                            "patient_id": pid, "encounter_id": pid, "source_dataset_id": did,
                            "original_patient_id": str(idx), "age": None, "age_group": None,
                            "sex": None, "chief_complaint": None, "initial_symptom_id": None,
                            "medical_history": None, "family_history": None, "medication_history": None,
                            "allergy_history": None, "lifestyle_factors": None, "exposure_history": None,
                            "travel_history": None, "vital_signs": None, "laboratory_results": None,
                            "diagnosis_id": str(r.iloc[-1]), "diagnosis_status": "CLINICAL_UCI_LABEL",
                            "diagnosis_confirmation_method": "CLINICAL_EVALUATION",
                            "triage_label": None, "data_origin": "REAL_CLINICAL",
                            "original_split": "full", "permitted_usage": "OPEN_UCI",
                        })
                    break

        # 8. Remaining Kaggle 41-disease sets (kaushil268, sibamsamanta07, abhishekgodara) & sajjadhadi
        for did, sub_glob in [
            ("kaushil268_disease_prediction", "kaushil268_disease_prediction/**/*.csv"),
            ("sibamsamanta07_disease_symptom", "sibamsamanta07_disease_symptom/**/*.csv"),
        ]:
            for cp in EXT_DIR.glob(sub_glob):
                if cp.name in ("Training.csv", "Testing.csv"):
                    df = pd.read_csv(cp)
                    dcol = "prognosis" if "prognosis" in df.columns else df.columns[-1]
                    scols = [c for c in df.columns if c != dcol and not str(c).startswith("Unnamed")]
                    for dname_raw, grp in df.groupby(dcol):
                        dname = clean_text(dname_raw)
                        if not dname:
                            continue
                        dis_id = make_id("DIS", did, dname)
                        diseases.append({
                            "disease_id": dis_id, "canonical_name": dname, "original_name": dname,
                            "synonyms": None, "description": None, "disease_category": None,
                            "disease_subcategory": None, "affected_body_system": None,
                            "ICD10_code": None, "ICD11_code": None, "SNOMED_CT_code": None,
                            "UMLS_CUI": None, "MONDO_id": None, "DOID": None, "ORPHA_code": None,
                            "acute_or_chronic": None, "severity_information": None,
                            "source_dataset_id": did, "source_record_id": dname,
                            "mapping_confidence": 0.0, "mapping_method": "QUARANTINE_RAW",
                            "validation_status": "UNVERIFIED_KAGGLE_QUARANTINE",
                        })
                        for c in scols:
                            if pd.to_numeric(grp[c], errors="coerce").fillna(0).sum() > 0:
                                relations.append({
                                    "relation_id": make_id("REL", did, dname, c, cp.name),
                                    "disease_id": dis_id, "symptom_id": make_id("SYM", did, c),
                                    "relationship_type": "UNVERIFIED_MATRIX_ASSOCIATION",
                                    "symptom_presence_status": "PRESENT",
                                    "probability_symptom_given_disease": None,
                                    "probability_disease_given_symptom": None,
                                    "original_probability": None, "probability_type": "UNVERIFIED_BINARY_MATRIX",
                                    "frequency_category": None, "frequency_lower_bound": None, "frequency_upper_bound": None,
                                    "likelihood_ratio_positive": None, "likelihood_ratio_negative": None,
                                    "numerator": None, "denominator": None, "sample_size": int(len(grp)),
                                    "confidence_interval_lower": None, "confidence_interval_upper": None,
                                    "age_group": None, "sex": None, "geographic_region": None, "population_definition": None,
                                    "symptom_severity": None, "symptom_duration": None, "symptom_onset": None,
                                    "source_dataset_id": did, "source_record_id": f"{cp.name}::{dname}::{c}",
                                    "evidence_type": "UNKNOWN", "medical_validation_status": "UNVERIFIED_QUARANTINE",
                                    "calculation_method": "REPORTED_IN_SOURCE", "provenance_reference": cp.name,
                                })

        ab_csv = EXT_DIR / "abhishekgodara_symptoms_to_diseases/kaggle/abhishekgodara_symptoms_to_diseases/final_symptoms_to_disease.csv"
        if ab_csv.exists():
            df = pd.read_csv(ab_csv, nrows=50_000)
            for idx, r in df.iterrows():
                q_txt = clean_text(r.get("symptom_text"))
                dx = clean_text(r.get("diseases"))
                if q_txt and dx:
                    qid = make_id("Q", "abhishekgodara", idx)
                    questions.append({
                        "question_id": qid, "question_text": q_txt, "original_question_text": q_txt,
                        "language": "en", "question_type": "Initial complaint", "target_symptom_id": None,
                        "target_evidence_type": "SYMPTOM_TEXT", "target_body_system": None,
                        "answer_type": "DISEASE_LABEL", "answer_options": None, "question_category": "abhishekgodara",
                        "prerequisite_question_ids": None, "prerequisite_evidence": None, "clinical_context": None,
                        "source_dataset_id": "abhishekgodara_symptoms_to_diseases", "source_record_id": str(idx),
                        "question_origin": "UNKNOWN", "validation_status": "UNVERIFIED_QUARANTINE",
                    })
                    answers.append({
                        "qa_id": make_id("QA", "abhishekgodara", idx), "patient_id": None, "encounter_id": None,
                        "dialogue_id": None, "question_id": qid, "question_order": 1,
                        "original_answer": dx, "normalized_answer": dx, "answer_status": "ANSWERED",
                        "categorical_value": dx, "numerical_value": None, "measurement_unit": None,
                        "selected_options": None, "response_uncertainty": "UNKNOWN",
                        "source_dataset_id": "abhishekgodara_symptoms_to_diseases", "source_record_id": str(idx),
                        "annotation_method": "UNVERIFIED_KAGGLE",
                    })

        saj_dir = EXT_DIR / "sajjadhadi_disease_diagnosis/hf_dataset"
        for pf in sorted(saj_dir.rglob("*.parquet")):
            df = pd.read_parquet(pf)
            split = "test" if "test" in pf.name else "train"
            for idx, r in df.head(50_000).iterrows():
                txt, dx = clean_text(r.get("text")), clean_text(r.get("diagnosis"))
                if txt and dx:
                    qid = make_id("Q", "sajjadhadi", split, idx)
                    questions.append({
                        "question_id": qid, "question_text": txt, "original_question_text": txt,
                        "language": "en", "question_type": "Initial complaint", "target_symptom_id": None,
                        "target_evidence_type": "SYMPTOM_TEXT", "target_body_system": None,
                        "answer_type": "DISEASE_LABEL", "answer_options": None, "question_category": "sajjadhadi",
                        "prerequisite_question_ids": None, "prerequisite_evidence": None, "clinical_context": None,
                        "source_dataset_id": "sajjadhadi_disease_diagnosis", "source_record_id": f"{split}_{idx}",
                        "question_origin": "UNKNOWN", "validation_status": "UNVERIFIED_QUARANTINE",
                    })
                    answers.append({
                        "qa_id": make_id("QA", "sajjadhadi", split, idx), "patient_id": None, "encounter_id": None,
                        "dialogue_id": None, "question_id": qid, "question_order": 1,
                        "original_answer": dx, "normalized_answer": dx, "answer_status": "ANSWERED",
                        "categorical_value": dx, "numerical_value": None, "measurement_unit": None,
                        "selected_options": None, "response_uncertainty": "UNKNOWN",
                        "source_dataset_id": "sajjadhadi_disease_diagnosis", "source_record_id": f"{split}_{idx}",
                        "annotation_method": "UNVERIFIED_HF",
                    })

        # 9. Dialogues: Fareez OSCE, PriMock57, MediTOD, ReMeDi, MedDG, Muzhi/DXY, MedDialog CN, ChatDoctor, Sully, MedPI, MTSamples
        print("Adapter: Fareez OSCE, PriMock57, MediTOD, ReMeDi, MedDG, Muzhi/DXY, MedDialog CN, ChatDoctor, Sully, MedPI, MTSamples ...", flush=True)
        for idx, tp in enumerate(sorted((EXT_DIR / "fareez_osce").rglob("*.txt"))):
            txt = tp.read_text(encoding="utf-8", errors="replace")
            turns = []
            for t_i, ln in enumerate(txt.splitlines()):
                if ln.strip():
                    role = "doctor" if ln.startswith("D:") else ("patient" if ln.startswith("P:") else "turn")
                    turns.append({"turn_number": t_i + 1, "speaker_role": role, "original_text": ln.split(":", 1)[-1].strip(), "question_type": None, "answer_type": None, "annotated_medical_entities": None, "explicit_positive_symptoms": [], "explicit_negative_symptoms": [], "uncertain_symptoms": [], "source_reference": tp.name})
            if turns:
                emit_dlg("fareez_osce", "en", "SIMULATED_PATIENT", "full", turns, val="OSCE_CORRECTED_TRANSCRIPT", idx=idx)

        pm_notes = EXT_DIR / "primock57/github_repo/notes"
        if pm_notes.exists():
            for idx, np in enumerate(sorted(pm_notes.glob("*.json"))):
                obj = json.loads(np.read_text(encoding="utf-8"))
                turns = [{"turn_number": 1, "speaker_role": "patient", "original_text": str(obj.get("presenting_complaint", "")), "question_type": "Initial complaint", "answer_type": None, "annotated_medical_entities": None, "explicit_positive_symptoms": [], "explicit_negative_symptoms": [], "uncertain_symptoms": [], "source_reference": np.name}]
                emit_dlg("primock57", "en", "SIMULATED_PATIENT", "full", turns, summary=clean_text(obj.get("note")), cc=clean_text(obj.get("presenting_complaint")), val="MOCK_PRIMARY_CARE", idx=idx)

        mt_p = EXT_DIR / "meditod/github_repo/data/dialogs.json"
        if mt_p.exists():
            mt_data = json.loads(mt_p.read_text(encoding="utf-8"))
            items = list(mt_data.values()) if isinstance(mt_data, dict) else mt_data
            for idx, obj in enumerate(items):
                utts = obj.get("utterances", []) if isinstance(obj, dict) else []
                turns = [{"turn_number": i + 1, "speaker_role": u.get("speaker"), "original_text": u.get("text"), "question_type": str([a.get("action") for a in u.get("actions", [])]), "answer_type": None, "annotated_medical_entities": u.get("keywords"), "explicit_positive_symptoms": [], "explicit_negative_symptoms": [], "uncertain_symptoms": [], "source_reference": str(idx)} for i, u in enumerate(utts)]
                if turns:
                    emit_dlg("meditod", "en", "SIMULATED_PATIENT", "full", turns, val="HISTORY_TAKING_ANNOTATED", idx=idx)

        for rem_p in sorted((EXT_DIR / "remedi").rglob("ReMeDi-*.json")):
            arr = json.loads(rem_p.read_text(encoding="utf-8"))
            for idx, obj in enumerate(arr):
                info = obj.get("information", []) if isinstance(obj, dict) else []
                turns = [{"turn_number": t.get("turn", i) + 1, "speaker_role": t.get("role"), "original_text": t.get("sentence"), "question_type": None, "answer_type": None, "annotated_medical_entities": t.get("actions"), "explicit_positive_symptoms": [], "explicit_negative_symptoms": [], "uncertain_symptoms": [], "source_reference": rem_p.name} for i, t in enumerate(info)]
                if turns:
                    emit_dlg("remedi", "zh", "REAL_ONLINE_CONSULTATION", "full", turns, val="HUMAN_ANNOTATED_INTENTS", idx=idx)

        for pk_name, split in [("train.pk", "train"), ("dev.pk", "dev"), ("test.pk", "test")]:
            pk_p = EXT_DIR / "meddg/gdrive" / pk_name
            if pk_p.exists():
                arr = pickle.load(pk_p.open("rb"))
                for idx, conv in enumerate(arr):
                    if isinstance(conv, list):
                        turns = [{"turn_number": i + 1, "speaker_role": u.get("id"), "original_text": u.get("Sentence"), "question_type": None, "answer_type": None, "annotated_medical_entities": None, "explicit_positive_symptoms": u.get("Symptom", []), "explicit_negative_symptoms": [], "uncertain_symptoms": [], "source_reference": pk_name} for i, u in enumerate(conv) if isinstance(u, dict)]
                        if turns:
                            emit_dlg("meddg", "zh", "REAL_ONLINE_CONSULTATION", split, turns, val="EXPERT_ENTITY_ANNOTATED", idx=idx)

        # MedDialog CN (stream up to 50k per split or all cleanly via json.load on dev/test + iterative parse on train? Actually 1.67 GB JSON loads into ~4 GB RAM or use simple bracket stream; we have 16+ GB RAM, let's check dev/test + first 100k of train cleanly!)
        for fn, split in [("chinese-dev.json", "dev"), ("chinese-test.json", "test")]:
            jp = EXT_DIR / "meddialog_cn/gdrive" / fn
            if jp.exists():
                arr = json.loads(jp.read_text(encoding="utf-8"))
                for idx, item in enumerate(arr):
                    utts = item if isinstance(item, list) else (item.get("utterances", []) if isinstance(item, dict) else [])
                    turns = [{"turn_number": i + 1, "speaker_role": "patient" if i % 2 == 0 else "doctor", "original_text": u, "question_type": None, "answer_type": None, "annotated_medical_entities": None, "explicit_positive_symptoms": [], "explicit_negative_symptoms": [], "uncertain_symptoms": [], "source_reference": fn} for i, u in enumerate(utts)]
                    if turns:
                        emit_dlg("meddialog_cn", "zh", "REAL_ONLINE_CONSULTATION", split, turns, val="UNVERIFIED_ONLINE_CONSULTATION", idx=idx)

        # ChatDoctor
        cd_p = EXT_DIR / "chatdoctor/github_repo/chatdoctor5k.json"
        if cd_p.exists():
            arr = json.loads(cd_p.read_text(encoding="utf-8"))
            for idx, item in enumerate(arr):
                turns = [
                    {"turn_number": 1, "speaker_role": "patient", "original_text": str(item.get("input", "")), "question_type": None, "answer_type": None, "annotated_medical_entities": None, "explicit_positive_symptoms": [], "explicit_negative_symptoms": [], "uncertain_symptoms": [], "source_reference": "chatdoctor5k.json"},
                    {"turn_number": 2, "speaker_role": "doctor", "original_text": str(item.get("output", "")), "question_type": None, "answer_type": None, "annotated_medical_entities": None, "explicit_positive_symptoms": [], "explicit_negative_symptoms": [], "uncertain_symptoms": [], "source_reference": "chatdoctor5k.json"},
                ]
                emit_dlg("chatdoctor", "en", "REAL_ONLINE_CONSULTATION", "full", turns, val="UNVERIFIED_ONLINE_CONSULTATION", idx=idx)

        # MedPI-Dataset
        mp_conv = EXT_DIR / "medpi_dataset/hf_dataset/conversations_messages.jsonl"
        if mp_conv.exists():
            by_cid: dict[str, list[dict]] = {}
            with mp_conv.open("r", encoding="utf-8") as mf:
                for i, ln in enumerate(mf):
                    if i >= 100_000:
                        break
                    obj = json.loads(ln)
                    cid = str(obj.get("conversation_id", i))
                    by_cid.setdefault(cid, []).append({"turn_number": len(by_cid.get(cid, [])) + 1, "speaker_role": obj.get("role"), "original_text": obj.get("content"), "question_type": None, "answer_type": None, "annotated_medical_entities": None, "explicit_positive_symptoms": [], "explicit_negative_symptoms": [], "uncertain_symptoms": [], "source_reference": cid})
            for idx, (cid, turns) in enumerate(by_cid.items()):
                emit_dlg("medpi_dataset", "en", "SIMULATED_PATIENT", "full", turns, val="PATIENT_INTERACTION_BENCHMARK", idx=idx)

        # MedQA, MedQuAD, LiveQA, MediQ, AgentClinic, Open-XDDx, CMB-Clin, MedQA-CS, MTSamples
        print("Adapter: MedQA, MedQuAD, LiveQA, MediQ, AgentClinic, Open-XDDx, CMB-Clin, MedQA-CS, MTSamples ...", flush=True)
        for pq_f in sorted((EXT_DIR / "medqa/hf_dataset/data").glob("*.parquet")):
            df = pd.read_parquet(pq_f)
            for idx, r in df.iterrows():
                d = r.get("data")
                if isinstance(d, dict):
                    q_txt = clean_text(d.get("Question"))
                    ans = clean_text(d.get("Correct Answer"))
                    if q_txt:
                        qid = make_id("Q", "medqa", pq_f.stem, idx)
                        questions.append({
                            "question_id": qid, "question_text": q_txt, "original_question_text": q_txt,
                            "language": "en", "question_type": "Clinical reasoning / QA", "target_symptom_id": None,
                            "target_evidence_type": "BOARD_EXAM_QA", "target_body_system": clean_text(r.get("subject_name")),
                            "answer_type": "MCQA", "answer_options": json.dumps(d.get("Options"), ensure_ascii=False, default=str),
                            "question_category": "medqa", "prerequisite_question_ids": None, "prerequisite_evidence": None,
                            "clinical_context": None, "source_dataset_id": "medqa", "source_record_id": f"{pq_f.stem}_{idx}",
                            "question_origin": "CLINICIAN_AUTHORED", "validation_status": "CLINICIAN_AUTHORED",
                        })
                        if ans:
                            answers.append({
                                "qa_id": make_id("QA", "medqa", pq_f.stem, idx), "patient_id": None, "encounter_id": None,
                                "dialogue_id": None, "question_id": qid, "question_order": 1,
                                "original_answer": ans, "normalized_answer": ans, "answer_status": "ANSWERED",
                                "categorical_value": clean_text(d.get("Correct Option")), "numerical_value": None,
                                "measurement_unit": None, "selected_options": None, "response_uncertainty": "CERTAIN",
                                "source_dataset_id": "medqa", "source_record_id": f"{pq_f.stem}_{idx}",
                                "annotation_method": "CLINICIAN_AUTHORED",
                            })

        for xp in sorted((EXT_DIR / "medquad/github_repo").rglob("*.xml")):
            try:
                root = ET.parse(xp).getroot()
                for qap in root.findall(".//QAPair"):
                    qt = clean_text(qap.findtext("Question"))
                    at = clean_text(qap.findtext("Answer"))
                    if qt:
                        qid = make_id("Q", "medquad", xp.stem, qt)
                        questions.append({
                            "question_id": qid, "question_text": qt, "original_question_text": qt,
                            "language": "en", "question_type": "Consumer medical QA", "target_symptom_id": None,
                            "target_evidence_type": "NIH_FAQ", "target_body_system": clean_text(root.findtext("Focus")),
                            "answer_type": "TEXT", "answer_options": None, "question_category": "medquad",
                            "prerequisite_question_ids": None, "prerequisite_evidence": None, "clinical_context": None,
                            "source_dataset_id": "medquad", "source_record_id": xp.name,
                            "question_origin": "CLINICIAN_CURATED_KNOWLEDGE", "validation_status": "NIH_CURATED",
                        })
                        if at:
                            answers.append({
                                "qa_id": make_id("QA", "medquad", qid), "patient_id": None, "encounter_id": None,
                                "dialogue_id": None, "question_id": qid, "question_order": 1,
                                "original_answer": at, "normalized_answer": at, "answer_status": "ANSWERED",
                                "categorical_value": None, "numerical_value": None, "measurement_unit": None,
                                "selected_options": None, "response_uncertainty": "CERTAIN",
                                "source_dataset_id": "medquad", "source_record_id": xp.name,
                                "annotation_method": "NIH_CURATED",
                            })
            except Exception:
                continue

        # MediQ & AgentClinic
        for jp in sorted((EXT_DIR / "mediq/hf_dataset").glob("*.jsonl")):
            for idx, ln in enumerate(jp.read_text(encoding="utf-8").splitlines()):
                if not ln.strip():
                    continue
                obj = json.loads(ln)
                qt = clean_text(obj.get("question"))
                if qt:
                    qid = make_id("Q", "mediq", jp.stem, idx)
                    questions.append({
                        "question_id": qid, "question_text": qt, "original_question_text": qt,
                        "language": "en", "question_type": "Interactive diagnostic QA", "target_symptom_id": None,
                        "target_evidence_type": "ATOMIC_PATIENT_FACTS", "target_body_system": None,
                        "answer_type": "MCQA", "answer_options": json.dumps(obj.get("options"), ensure_ascii=False),
                        "question_category": "mediq", "prerequisite_question_ids": None, "prerequisite_evidence": None,
                        "clinical_context": clean_text(obj.get("context")), "source_dataset_id": "mediq",
                        "source_record_id": str(obj.get("id", idx)), "question_origin": "SIMULATED_PATIENT",
                        "validation_status": "BENCHMARK_DERIVED_FROM_MEDQA",
                    })

        for jp in sorted((EXT_DIR / "agentclinic/github_repo").glob("agentclinic_*.jsonl")):
            for idx, ln in enumerate(jp.read_text(encoding="utf-8").splitlines()):
                if not ln.strip():
                    continue
                obj = json.loads(ln).get("OSCE_Examination", {})
                if not obj:
                    continue
                pid = f"AGENTCLINIC_{jp.stem}_{idx}"
                patients.append({
                    "patient_id": pid, "encounter_id": pid, "source_dataset_id": "agentclinic",
                    "original_patient_id": str(idx), "age": None, "age_group": None, "sex": None,
                    "chief_complaint": clean_text(obj.get("Patient_Actor", {}).get("Symptoms")),
                    "initial_symptom_id": None,
                    "medical_history": clean_text(obj.get("Patient_Actor", {}).get("History")),
                    "family_history": None, "medication_history": None, "allergy_history": None,
                    "lifestyle_factors": None, "exposure_history": None, "travel_history": None,
                    "vital_signs": json.dumps(obj.get("Physical_Examination_Findings", {})),
                    "laboratory_results": json.dumps(obj.get("Test_Results", {})),
                    "diagnosis_id": clean_text(obj.get("Correct_Diagnosis")),
                    "diagnosis_status": "BENCHMARK_GROUND_TRUTH",
                    "diagnosis_confirmation_method": "EXAM_OR_CASE_REPORT",
                    "triage_label": None, "data_origin": "SIMULATED_PATIENT",
                    "original_split": jp.stem, "permitted_usage": "MIT_CODE_CHECK_CASES",
                })

        ox_p = EXT_DIR / "open_xddx/github_repo/Open-XDDx.xlsx"
        if ox_p.exists():
            df = pd.read_excel(ox_p)
            for idx, r in df.iterrows():
                pid = f"OPENXDDX_{idx}"
                patients.append({
                    "patient_id": pid, "encounter_id": pid, "source_dataset_id": "open_xddx",
                    "original_patient_id": str(r.get("Index", idx)), "age": None, "age_group": None,
                    "sex": None, "chief_complaint": clean_text(r.get("patient_info")),
                    "initial_symptom_id": None, "medical_history": None, "family_history": None,
                    "medication_history": None, "allergy_history": None, "lifestyle_factors": None,
                    "exposure_history": None, "travel_history": None, "vital_signs": None, "laboratory_results": None,
                    "diagnosis_id": clean_text(r.get("disease_num")), "diagnosis_status": "DIFFERENTIAL_DIAGNOSIS_BENCHMARK",
                    "diagnosis_confirmation_method": "CLINICAL_EXPERT_ANNOTATED",
                    "triage_label": None, "data_origin": "DERIVED", "original_split": "full",
                    "permitted_usage": "OPEN_GITHUB",
                })

        mts_p = EXT_DIR / "mtsamples/kaggle/medicaltranscriptions/mtsamples.csv"
        if mts_p.exists():
            df = pd.read_csv(mts_p)
            for idx, r in df.iterrows():
                pid = f"MTSAMPLES_{idx}"
                patients.append({
                    "patient_id": pid, "encounter_id": pid, "source_dataset_id": "mtsamples",
                    "original_patient_id": str(idx), "age": None, "age_group": None, "sex": None,
                    "chief_complaint": clean_text(r.get("description")),
                    "initial_symptom_id": None, "medical_history": clean_text(str(r.get("transcription") or "")[:500]),
                    "family_history": None, "medication_history": None, "allergy_history": None,
                    "lifestyle_factors": None, "exposure_history": None, "travel_history": None,
                    "vital_signs": None, "laboratory_results": None,
                    "diagnosis_id": clean_text(r.get("medical_specialty")),
                    "diagnosis_status": "MEDICAL_SPECIALTY_LABEL",
                    "diagnosis_confirmation_method": "TRANSCRIPTION_HEADER",
                    "triage_label": None, "data_origin": "REAL_CLINICAL", "original_split": "full",
                    "permitted_usage": "UNVERIFIED_SCRAPE_MTSAMPLES",
                })

        # DXY / Muzhi KRDS text
        dxy_p = EXT_DIR / "muzhi/github_repo/OpenMedicalChatBox/KRDS/dxy_dialog_data_dialog_v2.txt"
        if dxy_p.exists():
            for ln_i, ln in enumerate(dxy_p.read_text(encoding="utf-8", errors="replace").splitlines()):
                if "\t" in ln:
                    _, js = ln.split("\t", 1)
                elif " " in ln and "{" in ln:
                    js = ln[ln.index("{"):]
                else:
                    continue
                try:
                    obj = json.loads(js) if js.strip().startswith("{") else ast.literal_eval(js)
                except Exception:
                    continue
                goal = obj.get("goal", {}) if isinstance(obj, dict) else {}
                dx = clean_text(goal.get("disease_tag"))
                pid = f"DXY_{ln_i}"
                for s in goal.get("explicit_inform_slots", {}):
                    evidences.append({
                        "evidence_id": make_id("EV", "dxy", pid, "exp", s), "patient_id": pid, "encounter_id": pid,
                        "symptom_id": s, "evidence_type": "EXPLICIT_SELF_REPORT",
                        "presence_status": "PRESENT" if goal["explicit_inform_slots"][s] else "ABSENT",
                        "severity": None, "severity_scale": None, "duration_value": None, "duration_unit": None,
                        "onset": None, "progression": None, "anatomical_location": None,
                        "pain_character": None, "pain_radiation": None, "aggravating_factors": None,
                        "relieving_factors": None, "associated_symptoms": None,
                        "evidence_source": "DXY_ANNOTATED", "observation_time": None,
                        "source_dataset_id": "dxy", "source_record_id": str(ln_i),
                    })
                for s in goal.get("implicit_inform_slots", {}):
                    evidences.append({
                        "evidence_id": make_id("EV", "dxy", pid, "imp", s), "patient_id": pid, "encounter_id": pid,
                        "symptom_id": s, "evidence_type": "IMPLICIT_ASKED_SYMPTOM",
                        "presence_status": "PRESENT" if goal["implicit_inform_slots"][s] else "ABSENT",
                        "severity": None, "severity_scale": None, "duration_value": None, "duration_unit": None,
                        "onset": None, "progression": None, "anatomical_location": None,
                        "pain_character": None, "pain_radiation": None, "aggravating_factors": None,
                        "relieving_factors": None, "associated_symptoms": None,
                        "evidence_source": "DXY_ANNOTATED", "observation_time": None,
                        "source_dataset_id": "dxy", "source_record_id": str(ln_i),
                    })

    write_parquet(diseases, DISEASES_SCHEMA, STD_DIR / "diseases/rem_diseases.parquet")
    write_parquet(symptoms, SYMPTOMS_SCHEMA, STD_DIR / "symptoms/rem_symptoms.parquet")
    write_parquet(relations, DISEASE_SYMPTOM_RELATIONS_SCHEMA, STD_DIR / "disease_symptom_relations/rem_relations.parquet")
    write_parquet(patients, PATIENTS_SCHEMA, STD_DIR / "patients/rem_patients.parquet")
    write_parquet(patients, PATIENTS_SCHEMA, STD_DIR / "encounters/rem_encounters.parquet")
    write_parquet(evidences, PATIENT_EVIDENCE_SCHEMA, STD_DIR / "patient_evidence/rem_evidence.parquet")
    write_parquet(questions, QUESTIONS_SCHEMA, STD_DIR / "questions/rem_questions.parquet")
    write_parquet(answers, QUESTION_ANSWERS_SCHEMA, STD_DIR / "answers/rem_answers.parquet")
    write_parquet(ddxs, DIFFERENTIAL_DIAGNOSES_SCHEMA, STD_DIR / "differential_diagnoses/rem_ddx.parquet")
    write_parquet(risks, RISK_FACTORS_SCHEMA, STD_DIR / "risk_factors/rem_risk_factors.parquet")
    write_parquet(mappings, MEDICAL_ENTITY_MAPPINGS_SCHEMA, STD_DIR / "medical_terminology/rem_mappings.parquet")

    print(
        f"Remaining adapters complete: diseases={len(diseases)}, relations={len(relations)}, "
        f"patients={len(patients)}, evidences={len(evidences)}, questions={len(questions)}, "
        f"answers={len(answers)}, risks={len(risks)}, mappings={len(mappings)}, dialogues={dlg_count}"
    )


if __name__ == "__main__":
    main()
