"""Standardize patient cases, clinical evidence, differentials, questions, answers, and dialogues into 04_standardized/."""

from __future__ import annotations

import ast
import csv
import json
import pickle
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
    PATIENTS_SCHEMA,
    PATIENT_EVIDENCE_SCHEMA,
    QUESTION_ANSWERS_SCHEMA,
    QUESTIONS_SCHEMA,
    RECORD_PROVENANCE_SCHEMA,
    TRIAGE_EVIDENCE_SCHEMA,
)
from utils import EntityMapper, clean_text, hash_record, make_id, utc_now  # noqa: E402

REPO_ROOT = Path(r"S:\SympAkin\medical_data_repository")
RAW_DIR = REPO_ROOT / "02_raw"
EXT_DIR = REPO_ROOT / "03_extracted"
STD_DIR = REPO_ROOT / "04_standardized"
REG_PATH = REPO_ROOT / "01_registry" / "master_dataset_registry.csv"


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
    tbl = pa.Table.from_pandas(df, schema=schema, preserve_index=False)
    pq.write_table(tbl, out_path)


def process_ddxplus_patients(mapper: EntityMapper, lic: str, origin: str) -> dict[str, int]:
    """Stream all ~1.29M DDXPlus synthetic patients cleanly using PyArrow ParquetWriter."""
    fig_dir = EXT_DIR / "ddxplus" / "figshare"
    ev_path = RAW_DIR / "adaptive_questioning/ddxplus/figshare/release_evidences.json"
    cond_path = RAW_DIR / "adaptive_questioning/ddxplus/figshare/release_conditions.json"
    if not ev_path.exists() or not cond_path.exists():
        return {}

    evids = json.loads(ev_path.read_text(encoding="utf-8"))
    conds = json.loads(cond_path.read_text(encoding="utf-8"))

    # Write DDXPlus questions table
    q_rows = []
    for eid, obj in evids.items():
        q_rows.append(
            {
                "question_id": f"Q_DDXPLUS_{eid}",
                "question_text": obj.get("question_en") or eid,
                "original_question_text": obj.get("question_fr") or obj.get("question_en"),
                "language": "en",
                "question_type": "Medical history" if obj.get("is_antecedent") else "Symptom presence",
                "target_symptom_id": eid,
                "target_evidence_type": "ANTECEDENT" if obj.get("is_antecedent") else "SYMPTOM",
                "target_body_system": None,
                "answer_type": str(obj.get("data_type") or "B"),
                "answer_options": json.dumps(obj.get("possible-values", [])),
                "question_category": "ANTECEDENT" if obj.get("is_antecedent") else "SYMPTOM",
                "prerequisite_question_ids": None,
                "prerequisite_evidence": None,
                "clinical_context": "DDXPlus Synthetic Clinical Questionnaire",
                "source_dataset_id": "ddxplus",
                "source_record_id": eid,
                "question_origin": "DDXPLUS_AUTHORED_QUESTIONNAIRE",
                "validation_status": "SYNTHETIC_GENERATOR_QUESTION",
            }
        )
    write_parquet(q_rows, QUESTIONS_SCHEMA, STD_DIR / "questions" / "ddxplus_questions.parquet")

    # Pre-map 49 pathologies
    cond_map: dict[str, str] = {}
    for cname, obj in conds.items():
        eng = obj.get("cond-name-eng") or cname
        m, _, _ = mapper.map_disease(eng, icd10=obj.get("icd10-id"))
        cond_map[cname] = m["disease_id"] if m else make_id("DIS", "ddxplus", eng)
        cond_map[eng] = cond_map[cname]

    p_writer = pq.ParquetWriter(STD_DIR / "patients" / "ddxplus_patients.parquet", PATIENTS_SCHEMA)
    e_writer = pq.ParquetWriter(STD_DIR / "encounters" / "ddxplus_encounters.parquet", PATIENTS_SCHEMA)
    ev_writer = pq.ParquetWriter(STD_DIR / "patient_evidence" / "ddxplus_evidence.parquet", PATIENT_EVIDENCE_SCHEMA)
    ddx_writer = pq.ParquetWriter(STD_DIR / "differential_diagnoses" / "ddxplus_ddx.parquet", DIFFERENTIAL_DIAGNOSES_SCHEMA)

    counts = {"patients": 0, "evidences": 0, "ddx": 0}
    splits = [
        ("train", fig_dir / "release_train_patients" / "release_train_patients"),
        ("validate", fig_dir / "release_validate_patients" / "release_validate_patients"),
        ("test", fig_dir / "release_test_patients" / "release_test_patients"),
    ]
    for split_name, csv_p in splits:
        if not csv_p.exists():
            continue
        print(f"  Streaming DDXPlus {split_name} ...", flush=True)
        for chunk_idx, chunk in enumerate(pd.read_csv(csv_p, chunksize=50_000)):
            p_rows = []
            ev_rows = []
            ddx_rows = []
            base_idx = chunk_idx * 50_000
            for i, r in enumerate(chunk.itertuples(index=False)):
                row_num = base_idx + i
                pid = f"DDXPLUS_{split_name}_{row_num}"
                patho = str(r.PATHOLOGY)
                diag_id = cond_map.get(patho, make_id("DIS", "ddxplus", patho))
                sev = conds.get(patho, {}).get("severity")
                p_rows.append(
                    {
                        "patient_id": pid,
                        "encounter_id": pid,
                        "source_dataset_id": "ddxplus",
                        "original_patient_id": f"{split_name}_{row_num}",
                        "age": float(r.AGE) if pd.notna(r.AGE) else None,
                        "age_group": None,
                        "sex": str(r.SEX) if pd.notna(r.SEX) else None,
                        "chief_complaint": str(r.INITIAL_EVIDENCE) if pd.notna(r.INITIAL_EVIDENCE) else None,
                        "initial_symptom_id": str(r.INITIAL_EVIDENCE) if pd.notna(r.INITIAL_EVIDENCE) else None,
                        "medical_history": None,
                        "family_history": None,
                        "medication_history": None,
                        "allergy_history": None,
                        "lifestyle_factors": None,
                        "exposure_history": None,
                        "travel_history": None,
                        "vital_signs": None,
                        "laboratory_results": None,
                        "diagnosis_id": diag_id,
                        "diagnosis_status": "SYNTHETIC_GROUND_TRUTH",
                        "diagnosis_confirmation_method": "SYNTHETIC_RULE_GENERATOR",
                        "triage_label": f"SEVERITY_{sev}" if sev is not None else None,
                        "data_origin": origin,
                        "original_split": split_name,
                        "permitted_usage": "OPEN_CC_BY_4.0",
                    }
                )
                try:
                    ev_list = ast.literal_eval(str(r.EVIDENCES))
                except Exception:
                    ev_list = []
                for ev_i, ev_token in enumerate(ev_list):
                    parts = str(ev_token).split("_@_", 1)
                    ecode = parts[0]
                    eval_str = parts[1] if len(parts) > 1 else None
                    is_ant = bool(evids.get(ecode, {}).get("is_antecedent", False))
                    ev_rows.append(
                        {
                            "evidence_id": f"{pid}_E{ev_i}",
                            "patient_id": pid,
                            "encounter_id": pid,
                            "symptom_id": ecode,
                            "evidence_type": "ANTECEDENT" if is_ant else "SYMPTOM",
                            "presence_status": "PRESENT",
                            "severity": eval_str if ecode == "E_56" else None,
                            "severity_scale": "0_TO_10" if ecode == "E_56" else None,
                            "duration_value": None,
                            "duration_unit": None,
                            "onset": None,
                            "progression": None,
                            "anatomical_location": eval_str if ecode in ("E_55", "E_57") else None,
                            "pain_character": eval_str if ecode == "E_54" else None,
                            "pain_radiation": eval_str if ecode == "E_57" else None,
                            "aggravating_factors": None,
                            "relieving_factors": None,
                            "associated_symptoms": None,
                            "evidence_source": "DDXPLUS_SIMULATOR",
                            "observation_time": None,
                            "source_dataset_id": "ddxplus",
                            "source_record_id": f"{split_name}_{row_num}_{ev_i}",
                        }
                    )

                try:
                    ddx_list = ast.literal_eval(str(r.DIFFERENTIAL_DIAGNOSIS))
                except Exception:
                    ddx_list = []
                for rank_i, pair in enumerate(ddx_list, start=1):
                    if not isinstance(pair, (list, tuple)) or len(pair) < 2:
                        continue
                    cand_name, cand_prob = str(pair[0]), float(pair[1])
                    cand_id = cond_map.get(cand_name, make_id("DIS", "ddxplus", cand_name))
                    ddx_rows.append(
                        {
                            "differential_id": f"{pid}_D{rank_i}",
                            "patient_id": pid,
                            "encounter_id": pid,
                            "disease_id": cand_id,
                            "rank": rank_i,
                            "original_score": cand_prob,
                            "score_type": "SYNTHETIC_GENERATOR_DIFFERENTIAL_PROBABILITY",
                            "probability": cand_prob,
                            "probability_origin": "SYNTHETIC_PROBABILISTIC",
                            "supporting_evidence_ids": None,
                            "contradictory_evidence_ids": None,
                            "unknown_evidence_ids": None,
                            "confirmed_diagnosis_flag": cand_name == patho,
                            "diagnosis_confirmation_method": "SYNTHETIC_GROUND_TRUTH",
                            "source_dataset_id": "ddxplus",
                            "source_record_id": f"{split_name}_{row_num}",
                        }
                    )

            pt_tbl = pa.Table.from_pandas(pd.DataFrame(p_rows), schema=PATIENTS_SCHEMA, preserve_index=False)
            p_writer.write_table(pt_tbl)
            e_writer.write_table(pt_tbl)
            if ev_rows:
                ev_writer.write_table(pa.Table.from_pandas(pd.DataFrame(ev_rows), schema=PATIENT_EVIDENCE_SCHEMA, preserve_index=False))
            if ddx_rows:
                ddx_writer.write_table(pa.Table.from_pandas(pd.DataFrame(ddx_rows), schema=DIFFERENTIAL_DIAGNOSES_SCHEMA, preserve_index=False))

            counts["patients"] += len(p_rows)
            counts["evidences"] += len(ev_rows)
            counts["ddx"] += len(ddx_rows)

    p_writer.close()
    e_writer.close()
    ev_writer.close()
    ddx_writer.close()
    return counts


def process_clinical_and_patient_sets(mapper: EntityMapper) -> dict[str, int]:
    patients: list[dict[str, Any]] = []
    evidences: list[dict[str, Any]] = []
    ddxs: list[dict[str, Any]] = []
    triage_rows: list[dict[str, Any]] = []
    questions: list[dict[str, Any]] = []

    # 1. MIMIC-IV-ED Demo (REAL_CLINICAL, ODbL 1.0)
    md_dir = RAW_DIR / "clinical_records/mimic_iv_ed_demo/direct"
    if (md_dir / "edstays.csv.gz").exists():
        stays = pd.read_csv(md_dir / "edstays.csv.gz")
        tri = pd.read_csv(md_dir / "triage.csv.gz")
        dx = pd.read_csv(md_dir / "diagnosis.csv.gz")
        med = pd.read_csv(md_dir / "medrecon.csv.gz")
        tri_map = tri.set_index("stay_id").to_dict("index")
        dx_grp = dx.groupby("stay_id")
        med_grp = med.groupby("stay_id")["name"].apply(lambda x: " | ".join(x.dropna().astype(str).unique()[:10])).to_dict()

        for _, r in stays.iterrows():
            sid = str(r["stay_id"])
            subj = str(r["subject_id"])
            pid = f"MIMIC_DEMO_{subj}"
            enc_id = f"MIMIC_DEMO_STAY_{sid}"
            tinfo = tri_map.get(r["stay_id"], {})
            dx_sub = dx_grp.get_group(r["stay_id"]) if r["stay_id"] in dx_grp.groups else pd.DataFrame()
            primary_icd = str(dx_sub.iloc[0]["icd_code"]) if len(dx_sub) else None
            primary_title = str(dx_sub.iloc[0]["icd_title"]) if len(dx_sub) else None
            mapped, _, _ = mapper.map_disease(primary_title, icd10=primary_icd)
            diag_id = mapped["disease_id"] if mapped else (f"ICD:{primary_icd}" if primary_icd else None)

            vitals = {k: tinfo.get(k) for k in ("temperature", "heartrate", "resprate", "o2sat", "sbp", "dbp") if pd.notna(tinfo.get(k))}
            patients.append(
                {
                    "patient_id": pid,
                    "encounter_id": enc_id,
                    "source_dataset_id": "mimic_iv_ed_demo",
                    "original_patient_id": subj,
                    "age": None,
                    "age_group": "ADULT_DEIDENTIFIED",
                    "sex": clean_text(r.get("gender")),
                    "chief_complaint": clean_text(tinfo.get("chiefcomplaint")),
                    "initial_symptom_id": None,
                    "medical_history": None,
                    "family_history": None,
                    "medication_history": med_grp.get(r["stay_id"]),
                    "allergy_history": None,
                    "lifestyle_factors": None,
                    "exposure_history": None,
                    "travel_history": None,
                    "vital_signs": json.dumps(vitals) if vitals else None,
                    "laboratory_results": None,
                    "diagnosis_id": diag_id,
                    "diagnosis_status": "DISCHARGE_BILLING_ICD",
                    "diagnosis_confirmation_method": "HOSPITAL_DISCHARGE_CODING",
                    "triage_label": f"ESI_{int(tinfo['acuity'])}" if pd.notna(tinfo.get("acuity")) else None,
                    "data_origin": "REAL_CLINICAL",
                    "original_split": "demo",
                    "permitted_usage": "ODbL_1.0_RESEARCH_SHARE_ALIKE",
                }
            )
            cc = clean_text(tinfo.get("chiefcomplaint"))
            if cc:
                evidences.append(
                    {
                        "evidence_id": make_id("EV", "mimic_demo", enc_id, "cc"),
                        "patient_id": pid,
                        "encounter_id": enc_id,
                        "symptom_id": cc,
                        "evidence_type": "CHIEF_COMPLAINT",
                        "presence_status": "PRESENT",
                        "severity": clean_text(tinfo.get("pain")),
                        "severity_scale": "PAIN_0_TO_10" if pd.notna(tinfo.get("pain")) else None,
                        "duration_value": None,
                        "duration_unit": None,
                        "onset": None,
                        "progression": None,
                        "anatomical_location": None,
                        "pain_character": None,
                        "pain_radiation": None,
                        "aggravating_factors": None,
                        "relieving_factors": None,
                        "associated_symptoms": None,
                        "evidence_source": "ED_TRIAGE_NURSE",
                        "observation_time": str(r.get("intime")),
                        "source_dataset_id": "mimic_iv_ed_demo",
                        "source_record_id": sid,
                    }
                )
            if pd.notna(tinfo.get("acuity")):
                triage_rows.append(
                    {
                        "triage_id": make_id("TRI", "mimic_demo", enc_id),
                        "disease_id": diag_id,
                        "symptom_id": cc,
                        "evidence_combination": json.dumps(vitals),
                        "original_triage_label": str(tinfo["acuity"]),
                        "standardized_triage_label": f"ESI_LEVEL_{int(tinfo['acuity'])}",
                        "source_guideline": "Emergency Severity Index (ESI)",
                        "source_version": "MIMIC-IV-ED Demo 2.2",
                        "population_scope": "BIDMC ED Demo (100 patients)",
                        "clinical_context": str(r.get("disposition") or ""),
                        "medical_validation_status": "REAL_CLINICAL_TRIAGE",
                        "source_dataset_id": "mimic_iv_ed_demo",
                        "source_record_id": sid,
                    }
                )
            for _, dr in dx_sub.iterrows():
                ddxs.append(
                    {
                        "differential_id": make_id("DDX", "mimic_demo", enc_id, dr["seq_num"]),
                        "patient_id": pid,
                        "encounter_id": enc_id,
                        "disease_id": str(dr["icd_code"]),
                        "rank": int(dr["seq_num"]),
                        "original_score": None,
                        "score_type": "BILLING_SEQUENCE_ORDER",
                        "probability": None,
                        "probability_origin": "NONE",
                        "supporting_evidence_ids": None,
                        "contradictory_evidence_ids": None,
                        "unknown_evidence_ids": None,
                        "confirmed_diagnosis_flag": int(dr["seq_num"]) == 1,
                        "diagnosis_confirmation_method": "DISCHARGE_ICD_BILLING",
                        "source_dataset_id": "mimic_iv_ed_demo",
                        "source_record_id": f"{sid}_{dr['seq_num']}",
                    }
                )

    # 2. SCIN Dermatology (CROWDSOURCED, SCIN Data Use License)
    sc_dir = RAW_DIR / "clinical_records/scin/direct"
    if (sc_dir / "scin_cases.csv").exists() and (sc_dir / "scin_labels.csv").exists():
        sc_cases = pd.read_csv(sc_dir / "scin_cases.csv", low_memory=False)
        sc_labels = pd.read_csv(sc_dir / "scin_labels.csv", low_memory=False).set_index("case_id").to_dict("index")
        if (sc_dir / "scin_app_questions.csv").exists():
            sc_q = pd.read_csv(sc_dir / "scin_app_questions.csv")
            for _, qr in sc_q.iterrows():
                questions.append(
                    {
                        "question_id": f"Q_SCIN_{qr.get('Column Name')}",
                        "question_text": clean_text(qr.get("Question Content")) or str(qr.get("Column Name")),
                        "original_question_text": clean_text(qr.get("Question Content")),
                        "language": "en",
                        "question_type": "Symptom presence",
                        "target_symptom_id": str(qr.get("Column Name")),
                        "target_evidence_type": "SELF_REPORTED_SYMPTOM",
                        "target_body_system": "Dermatology",
                        "answer_type": "C",
                        "answer_options": "YES / NO",
                        "question_category": "DERMATOLOGY_INTAKE",
                        "prerequisite_question_ids": None,
                        "prerequisite_evidence": None,
                        "clinical_context": clean_text(qr.get("Comments")),
                        "source_dataset_id": "scin",
                        "source_record_id": str(qr.get("Column Name")),
                        "question_origin": "CLINICIAN_AUTHORED_APP_INTAKE",
                        "validation_status": "CLINICIAN_AUTHORED",
                    }
                )
        sym_cols = [c for c in sc_cases.columns if c.startswith(("condition_symptoms_", "other_symptoms_", "textures_", "body_parts_"))]
        for _, r in sc_cases.iterrows():
            cid = str(r["case_id"])
            lbl = sc_labels.get(r["case_id"], {})
            w_lbl = clean_text(lbl.get("weighted_skin_condition_label"))
            top_dx = None
            if w_lbl:
                try:
                    d_dict = ast.literal_eval(w_lbl)
                    for rank_i, (dx_name, wt) in enumerate(sorted(d_dict.items(), key=lambda x: -x[1]), start=1):
                        if rank_i == 1:
                            top_dx = dx_name
                        ddxs.append(
                            {
                                "differential_id": make_id("DDX", "scin", cid, dx_name),
                                "patient_id": f"SCIN_{cid}",
                                "encounter_id": f"SCIN_{cid}",
                                "disease_id": dx_name,
                                "rank": rank_i,
                                "original_score": float(wt),
                                "score_type": "DERMATOLOGIST_CONFIDENCE_WEIGHT",
                                "probability": float(wt),
                                "probability_origin": "CLINICIAN_ESTIMATED_CONFIDENCE",
                                "supporting_evidence_ids": None,
                                "contradictory_evidence_ids": None,
                                "unknown_evidence_ids": None,
                                "confirmed_diagnosis_flag": False,
                                "diagnosis_confirmation_method": "TELE_DERMATOLOGIST_PANEL_NOT_EXAM",
                                "source_dataset_id": "scin",
                                "source_record_id": cid,
                            }
                        )
                except Exception:
                    pass
            patients.append(
                {
                    "patient_id": f"SCIN_{cid}",
                    "encounter_id": f"SCIN_{cid}",
                    "source_dataset_id": "scin",
                    "original_patient_id": cid,
                    "age": None,
                    "age_group": clean_text(r.get("age_group")),
                    "sex": clean_text(r.get("sex_at_birth")),
                    "chief_complaint": "Skin condition self-report",
                    "initial_symptom_id": None,
                    "medical_history": None,
                    "family_history": None,
                    "medication_history": None,
                    "allergy_history": None,
                    "lifestyle_factors": None,
                    "exposure_history": None,
                    "travel_history": None,
                    "vital_signs": None,
                    "laboratory_results": None,
                    "diagnosis_id": top_dx,
                    "diagnosis_status": "TELE_DERMATOLOGIST_DIFFERENTIAL",
                    "diagnosis_confirmation_method": "IMAGE_ONLY_CONFIDENCE_WEIGHTED",
                    "triage_label": None,
                    "data_origin": "CROWDSOURCED",
                    "original_split": clean_text(r.get("release")) or "full",
                    "permitted_usage": "SCIN_DATA_USE_LICENSE_NO_REID",
                }
            )
            for sc in sym_cols:
                val = str(r.get(sc, "")).strip().upper()
                if val in ("YES", "TRUE", "1", "1.0"):
                    pres = "PRESENT"
                elif val in ("NO", "FALSE", "0", "0.0"):
                    pres = "ABSENT"
                else:
                    continue
                evidences.append(
                    {
                        "evidence_id": make_id("EV", "scin", cid, sc),
                        "patient_id": f"SCIN_{cid}",
                        "encounter_id": f"SCIN_{cid}",
                        "symptom_id": sc,
                        "evidence_type": "SELF_REPORTED_SYMPTOM",
                        "presence_status": pres,
                        "severity": None,
                        "severity_scale": None,
                        "duration_value": None,
                        "duration_unit": clean_text(r.get("condition_duration")),
                        "onset": None,
                        "progression": None,
                        "anatomical_location": None,
                        "pain_character": None,
                        "pain_radiation": None,
                        "aggravating_factors": None,
                        "relieving_factors": None,
                        "associated_symptoms": None,
                        "evidence_source": "PATIENT_APP_SELF_REPORT",
                        "observation_time": None,
                        "source_dataset_id": "scin",
                        "source_record_id": cid,
                    }
                )

    # 3. Phenopacket Store (BSD-3, explicit PRESENT and ABSENT HPO terms)
    pp_dir = RAW_DIR / "clinical_records/phenopacket_store/github_repo"
    if pp_dir.exists():
        for jp in pp_dir.rglob("*.json"):
            if jp.name.startswith((".", "package")) or "schema" in jp.name.lower():
                continue
            try:
                obj = json.loads(jp.read_text(encoding="utf-8"))
            except Exception:
                continue
            if not isinstance(obj, dict) or "phenotypicFeatures" not in obj:
                continue
            pid_raw = str(obj.get("id") or jp.stem)
            pid = f"PP_{pid_raw}"
            subj = obj.get("subject", {})
            sex = clean_text(subj.get("sex"))
            dx_list = obj.get("diseases", [])
            top_dx = None
            if dx_list and isinstance(dx_list[0], dict):
                term = dx_list[0].get("term", {})
                top_dx = term.get("id") or term.get("label")
            patients.append(
                {
                    "patient_id": pid,
                    "encounter_id": pid,
                    "source_dataset_id": "phenopacket_store",
                    "original_patient_id": pid_raw,
                    "age": None,
                    "age_group": None,
                    "sex": sex,
                    "chief_complaint": None,
                    "initial_symptom_id": None,
                    "medical_history": None,
                    "family_history": None,
                    "medication_history": None,
                    "allergy_history": None,
                    "lifestyle_factors": None,
                    "exposure_history": None,
                    "travel_history": None,
                    "vital_signs": None,
                    "laboratory_results": None,
                    "diagnosis_id": top_dx,
                    "diagnosis_status": "CURATED_CASE_REPORT_DIAGNOSIS",
                    "diagnosis_confirmation_method": "PUBLISHED_CASE_REPORT",
                    "triage_label": None,
                    "data_origin": "CLINICIAN_CURATED_KNOWLEDGE",
                    "original_split": "full",
                    "permitted_usage": "OPEN_BSD_3",
                }
            )
            for f_i, pf in enumerate(obj.get("phenotypicFeatures", [])):
                t = pf.get("type", {})
                hpo_id = t.get("id") or t.get("label")
                if not hpo_id:
                    continue
                pres = "ABSENT" if pf.get("excluded") is True else "PRESENT"
                evidences.append(
                    {
                        "evidence_id": make_id("EV", "phenopacket", pid, f_i, hpo_id),
                        "patient_id": pid,
                        "encounter_id": pid,
                        "symptom_id": hpo_id,
                        "evidence_type": "HPO_PHENOTYPE",
                        "presence_status": pres,
                        "severity": None,
                        "severity_scale": None,
                        "duration_value": None,
                        "duration_unit": None,
                        "onset": clean_text((pf.get("onset") or {}).get("label") if isinstance(pf.get("onset"), dict) else None),
                        "progression": None,
                        "anatomical_location": None,
                        "pain_character": None,
                        "pain_radiation": None,
                        "aggravating_factors": None,
                        "relieving_factors": None,
                        "associated_symptoms": None,
                        "evidence_source": "CURATED_PHENOPACKET",
                        "observation_time": None,
                        "source_dataset_id": "phenopacket_store",
                        "source_record_id": pid_raw,
                    }
                )

    # 4. SYNAPSE triage dataset (Figshare)
    syn_p = RAW_DIR / "triage/synapse_csympdata/figshare/SYNAPSE_An Expert Annotated Dataset of Patient symptoms and Demographics.csv"
    if syn_p.exists():
        df = pd.read_csv(syn_p)
        for idx, r in df.iterrows():
            pid = f"SYNAPSE_{idx}"
            rec_lbl = clean_text(r.get("Final Recommendation"))
            patients.append(
                {
                    "patient_id": pid,
                    "encounter_id": pid,
                    "source_dataset_id": "synapse_csympdata",
                    "original_patient_id": str(idx),
                    "age": float(r["Age"]) if pd.notna(r.get("Age")) and str(r.get("Age")).replace(".", "", 1).isdigit() else None,
                    "age_group": None,
                    "sex": clean_text(r.get("Gender")),
                    "chief_complaint": clean_text(r.get("Symptoms")),
                    "initial_symptom_id": None,
                    "medical_history": None,
                    "family_history": None,
                    "medication_history": None,
                    "allergy_history": None,
                    "lifestyle_factors": None,
                    "exposure_history": None,
                    "travel_history": None,
                    "vital_signs": None,
                    "laboratory_results": None,
                    "diagnosis_id": None,
                    "diagnosis_status": "TRIAGE_RECOMMENDATION_ONLY",
                    "diagnosis_confirmation_method": "EXPERT_ANNOTATION",
                    "triage_label": rec_lbl,
                    "data_origin": "CLINICIAN_AUTHORED",
                    "original_split": "full",
                    "permitted_usage": "OPEN_FIGSHARE_CHECK_TERMS",
                }
            )
            if rec_lbl:
                triage_rows.append(
                    {
                        "triage_id": make_id("TRI", "synapse", idx),
                        "disease_id": None,
                        "symptom_id": clean_text(r.get("Symptoms")),
                        "evidence_combination": f"Age={r.get('Age')}, Sex={r.get('Gender')}, Dur={r.get('Duration')}, Sev={r.get('Severity')}",
                        "original_triage_label": rec_lbl,
                        "standardized_triage_label": rec_lbl.upper().replace(" ", "_"),
                        "source_guideline": "SYNAPSE Expert Annotation",
                        "source_version": "1.0",
                        "population_scope": "Adult/Pediatric general triage",
                        "clinical_context": None,
                        "medical_validation_status": "CLINICIAN_AUTHORED",
                        "source_dataset_id": "synapse_csympdata",
                        "source_record_id": str(idx),
                    }
                )

    # 5. Semigran 45 vignettes
    sem_p = RAW_DIR / "adaptive_questioning/semigran_45/github_repo"
    for f in sem_p.rglob("*.json"):
        try:
            obj = json.loads(f.read_text(encoding="utf-8"))
        except Exception:
            continue
        items = obj if isinstance(obj, list) else (obj.get("vignettes") if isinstance(obj, dict) else None)
        if isinstance(items, list) and len(items) in (45, 46):
            for idx, v in enumerate(items):
                if not isinstance(v, dict):
                    continue
                t_lbl = clean_text(v.get("triage") or v.get("triage_level") or v.get("category") or v.get("urgency"))
                dx = clean_text(v.get("diagnosis") or v.get("condition") or v.get("title"))
                triage_rows.append(
                    {
                        "triage_id": make_id("TRI", "semigran", idx, f.name),
                        "disease_id": dx,
                        "symptom_id": None,
                        "evidence_combination": clean_text(v.get("vignette") or v.get("description") or v.get("text") or json.dumps(v)[:300]),
                        "original_triage_label": t_lbl,
                        "standardized_triage_label": (t_lbl or "UNSPECIFIED").upper().replace(" ", "_"),
                        "source_guideline": "Semigran et al. BMJ 2015",
                        "source_version": "2015",
                        "population_scope": "45 standardized evaluation vignettes",
                        "clinical_context": None,
                        "medical_validation_status": "CLINICIAN_AUTHORED",
                        "source_dataset_id": "semigran_45",
                        "source_record_id": str(idx),
                    }
                )
            break

    # 6. PMC-Patients (CSV)
    pmc_p = RAW_DIR / "clinical_records/pmc_patients/hf_dataset"
    for cp in pmc_p.rglob("*.csv"):
        df = pd.read_csv(cp, low_memory=False)
        for idx, r in df.iterrows():
            pid = f"PMCP_{r.get('patient_uid', idx)}"
            patients.append(
                {
                    "patient_id": pid,
                    "encounter_id": pid,
                    "source_dataset_id": "pmc_patients",
                    "original_patient_id": str(r.get("patient_uid", idx)),
                    "age": None,
                    "age_group": None,
                    "sex": clean_text(r.get("gender")),
                    "chief_complaint": clean_text(str(r.get("patient") or "")[:300]),
                    "initial_symptom_id": None,
                    "medical_history": None,
                    "family_history": None,
                    "medication_history": None,
                    "allergy_history": None,
                    "lifestyle_factors": None,
                    "exposure_history": None,
                    "travel_history": None,
                    "vital_signs": None,
                    "laboratory_results": None,
                    "diagnosis_id": None,
                    "diagnosis_status": "CASE_REPORT_TEXT",
                    "diagnosis_confirmation_method": "PUBLISHED_CASE_REPORT",
                    "triage_label": None,
                    "data_origin": "LITERATURE_MINED",
                    "original_split": "full",
                    "permitted_usage": "OPEN_CC_BY_SA_4.0",
                }
            )
        break

    write_parquet(patients, PATIENTS_SCHEMA, STD_DIR / "patients" / "clinical_patients.parquet")
    write_parquet(patients, PATIENTS_SCHEMA, STD_DIR / "encounters" / "clinical_encounters.parquet")
    write_parquet(evidences, PATIENT_EVIDENCE_SCHEMA, STD_DIR / "patient_evidence" / "clinical_evidence.parquet")
    write_parquet(ddxs, DIFFERENTIAL_DIAGNOSES_SCHEMA, STD_DIR / "differential_diagnoses" / "clinical_ddx.parquet")
    write_parquet(triage_rows, TRIAGE_EVIDENCE_SCHEMA, STD_DIR / "triage" / "clinical_triage.parquet")
    write_parquet(questions, QUESTIONS_SCHEMA, STD_DIR / "questions" / "clinical_questions.parquet")
    return {
        "clinical_patients": len(patients),
        "clinical_evidences": len(evidences),
        "clinical_ddx": len(ddxs),
        "clinical_triage": len(triage_rows),
        "clinical_questions": len(questions),
    }


def process_dialogues_and_qa() -> dict[str, int]:
    """Stream all dialogue, consultation, and medical QA datasets into clinical_dialogues.jsonl + questions/answers Parquet."""
    dlg_path = STD_DIR / "dialogues" / "clinical_dialogues.jsonl"
    dlg_path.parent.mkdir(parents=True, exist_ok=True)

    q_rows: list[dict[str, Any]] = []
    qa_rows: list[dict[str, Any]] = []
    dlg_count = 0

    with dlg_path.open("w", encoding="utf-8") as df_out:
        def emit_dialogue(did: str, lang: str, origin: str, split: str, turns: list[dict], dx: list[str] | None = None, summary: str | None = None, cc: str | None = None, val: str = "UNVERIFIED", idx: int = 0) -> None:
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
            df_out.write(json.dumps(rec, ensure_ascii=False) + "\n")
            dlg_count += 1

        # 1. IMCS-21 (real online Chinese pediatric consultations with symptom status)
        imcs_dir = RAW_DIR / "adaptive_questioning/imcs_21/github_repo"
        for jp in imcs_dir.rglob("*.json"):
            if not any(s in jp.name.lower() for s in ("train", "dev", "test")):
                continue
            try:
                data = json.loads(jp.read_text(encoding="utf-8"))
            except Exception:
                continue
            if not isinstance(data, dict):
                continue
            split = "train" if "train" in jp.name.lower() else ("dev" if "dev" in jp.name.lower() else "test")
            for idx, (cid, obj) in enumerate(data.items()):
                if not isinstance(obj, dict):
                    continue
                turns = []
                for t_i, utt in enumerate(obj.get("dialogue", [])):
                    sym_norm = utt.get("symptom_norm")
                    sym_type = utt.get("symptom_type")
                    pos, neg, unc = [], [], []
                    if isinstance(sym_norm, dict):
                        pos = [k for k, v in sym_norm.items() if str(v) in ("1", "True", "true", "pos")]
                        neg = [k for k, v in sym_norm.items() if str(v) in ("0", "False", "false", "neg")]
                        unc = [k for k, v in sym_norm.items() if str(v) in ("2", "uncertain", "unk")]
                    elif isinstance(sym_norm, list):
                        types = sym_type if isinstance(sym_type, list) else ["1"] * len(sym_norm)
                        for sn, st in zip(sym_norm, types):
                            if str(st) == "1":
                                pos.append(sn)
                            elif str(st) == "0":
                                neg.append(sn)
                            else:
                                unc.append(sn)
                    turns.append(
                        {
                            "turn_number": t_i + 1,
                            "speaker_role": utt.get("speaker"),
                            "original_text": utt.get("sentence"),
                            "question_type": utt.get("dialogue_act"),
                            "answer_type": None,
                            "annotated_medical_entities": utt.get("BIO_label"),
                            "explicit_positive_symptoms": pos,
                            "explicit_negative_symptoms": neg,
                            "uncertain_symptoms": unc,
                            "source_reference": cid,
                        }
                    )
                emit_dialogue(
                    "imcs_21",
                    "zh",
                    "REAL_ONLINE_CONSULTATION",
                    split,
                    turns,
                    dx=[obj.get("diagnosis")] if obj.get("diagnosis") else [],
                    cc=obj.get("self_report"),
                    val="HUMAN_ANNOTATED_KAPPA_92.7",
                    idx=idx,
                )

        # 2. MDDial (English multi-turn DDx dialogues)
        md_dir = RAW_DIR / "adaptive_questioning/mddial/github_repo"
        for jp in md_dir.rglob("*.json"):
            try:
                data = json.loads(jp.read_text(encoding="utf-8"))
            except Exception:
                continue
            if isinstance(data, list) and data and isinstance(data[0], dict):
                split = "test" if "test" in jp.name.lower() else ("val" if "val" in jp.name.lower() else "train")
                for idx, obj in enumerate(data):
                    utts = obj.get("utterances") or obj.get("dialogue") or []
                    turns = [
                        {
                            "turn_number": i + 1,
                            "speaker_role": "speaker" if isinstance(u, str) else u.get("speaker"),
                            "original_text": u if isinstance(u, str) else u.get("text"),
                            "question_type": None,
                            "answer_type": None,
                            "annotated_medical_entities": None,
                            "explicit_positive_symptoms": [],
                            "explicit_negative_symptoms": [],
                            "uncertain_symptoms": [],
                            "source_reference": str(idx),
                        }
                        for i, u in enumerate(utts)
                    ]
                    if turns:
                        emit_dialogue("mddial", "en", "SYNTHETIC_PROBABILISTIC", split, turns, dx=[obj.get("disease")] if obj.get("disease") else [], val="SYNTHETIC_DIALOGUE", idx=idx)

        # 3. MTS-Dialog & ACI-Bench (CSV pairs)
        for did, glob_dir in [
            ("mts_dialog", RAW_DIR / "clinical_dialogues/mts_dialog/github_repo"),
            ("aci_bench", RAW_DIR / "clinical_dialogues/aci_bench/github_repo"),
        ]:
            for cp in glob_dir.rglob("*.csv"):
                if "test" in cp.name.lower() or "train" in cp.name.lower() or "val" in cp.name.lower():
                    try:
                        df = pd.read_csv(cp)
                    except Exception:
                        continue
                    if "dialogue" not in df.columns:
                        continue
                    split = "test" if "test" in cp.name.lower() else ("valid" if "valid" in cp.name.lower() else "train")
                    for idx, r in df.iterrows():
                        txt = str(r["dialogue"])
                        turns = [
                            {
                                "turn_number": i + 1,
                                "speaker_role": line.split(":", 1)[0].strip() if ":" in line else "unknown",
                                "original_text": line.split(":", 1)[1].strip() if ":" in line else line,
                                "question_type": None,
                                "answer_type": None,
                                "annotated_medical_entities": None,
                                "explicit_positive_symptoms": [],
                                "explicit_negative_symptoms": [],
                                "uncertain_symptoms": [],
                                "source_reference": str(idx),
                            }
                            for i, line in enumerate(txt.splitlines()) if line.strip()
                        ]
                        note = clean_text(r.get("section_text") or r.get("note"))
                        emit_dialogue(did, "en", "SIMULATED_PATIENT", split, turns, summary=note, val="ROLEPLAYED_SIMULATED", idx=int(idx))

        # 4. HealthCareMagic-100k, iCliniq-10k, GenMedGPT, NoteChat, AGBonnet, Omi-Health SOAP, Postzeun (HF JSON/Parquet)
        hf_dialogue_specs = [
            ("healthcaremagic_100k", RAW_DIR / "clinical_dialogues/healthcaremagic_100k/hf_dataset", "en", "REAL_ONLINE_CONSULTATION", "UNVERIFIED_ONLINE_CONSULTATION"),
            ("icliniq_10k", RAW_DIR / "clinical_dialogues/icliniq_10k/hf_dataset", "en", "REAL_ONLINE_CONSULTATION", "UNVERIFIED_ONLINE_CONSULTATION"),
            ("genmedgpt", RAW_DIR / "clinical_dialogues/genmedgpt/hf_dataset", "en", "LLM_GENERATED", "LLM_GENERATED"),
            ("notechat", RAW_DIR / "clinical_dialogues/notechat/hf_dataset", "en", "LLM_GENERATED", "LLM_GENERATED"),
            ("agbonnet_augmented_clinical_notes", RAW_DIR / "clinical_dialogues/agbonnet_augmented_clinical_notes/hf_dataset", "en", "DERIVED", "LLM_AUGMENTED_PMC_PATIENTS"),
            ("omi_health_soap", RAW_DIR / "clinical_dialogues/omi_health_soap/hf_dataset", "en", "LLM_GENERATED", "LLM_GENERATED"),
            ("postzeun_patient_doctor", RAW_DIR / "adaptive_questioning/postzeun_patient_doctor/hf_dataset", "en", "LLM_GENERATED", "LLM_GENERATED"),
        ]
        for did, dpath, lang, origin, val in hf_dialogue_specs:
            if not dpath.exists():
                continue
            for fp in sorted(dpath.rglob("*")):
                if fp.suffix.lower() not in (".parquet", ".json", ".jsonl"):
                    continue
                if fp.name.startswith((".", "dataset_infos")):
                    continue
                try:
                    if fp.suffix.lower() == ".parquet":
                        df = pd.read_parquet(fp)
                        records = df.to_dict("records")
                    elif fp.suffix.lower() == ".jsonl":
                        records = [json.loads(l) for l in fp.read_text(encoding="utf-8", errors="replace").splitlines() if l.strip()]
                    else:
                        obj = json.loads(fp.read_text(encoding="utf-8", errors="replace"))
                        records = obj if isinstance(obj, list) else []
                except Exception:
                    continue
                split = "test" if "test" in fp.name.lower() else ("val" if "val" in fp.name.lower() else "train")
                for idx, rec in enumerate(records):
                    if not isinstance(rec, dict):
                        continue
                    turns = []
                    if "input" in rec and "output" in rec:
                        turns = [
                            {"turn_number": 1, "speaker_role": "patient", "original_text": str(rec["input"]), "question_type": "Initial complaint", "answer_type": None, "annotated_medical_entities": None, "explicit_positive_symptoms": [], "explicit_negative_symptoms": [], "uncertain_symptoms": [], "source_reference": str(idx)},
                            {"turn_number": 2, "speaker_role": "doctor", "original_text": str(rec["output"]), "question_type": "Response", "answer_type": None, "annotated_medical_entities": None, "explicit_positive_symptoms": [], "explicit_negative_symptoms": [], "uncertain_symptoms": [], "source_reference": str(idx)},
                        ]
                    elif "conversation" in rec or "dialogue" in rec or "messages" in rec:
                        conv = rec.get("conversation") or rec.get("dialogue") or rec.get("messages")
                        if isinstance(conv, str):
                            turns = [{"turn_number": i + 1, "speaker_role": "turn", "original_text": ln, "question_type": None, "answer_type": None, "annotated_medical_entities": None, "explicit_positive_symptoms": [], "explicit_negative_symptoms": [], "uncertain_symptoms": [], "source_reference": str(idx)} for i, ln in enumerate(conv.splitlines()) if ln.strip()]
                        elif isinstance(conv, list):
                            turns = [{"turn_number": i + 1, "speaker_role": str(m.get("role") or m.get("speaker") or "turn"), "original_text": str(m.get("content") or m.get("text") or m), "question_type": None, "answer_type": None, "annotated_medical_entities": None, "explicit_positive_symptoms": [], "explicit_negative_symptoms": [], "uncertain_symptoms": [], "source_reference": str(idx)} for i, m in enumerate(conv)]
                    if turns:
                        emit_dialogue(did, lang, origin, split, turns, summary=clean_text(rec.get("note") or rec.get("soap") or rec.get("summary")), val=val, idx=idx)

        # 5. MedDialog EN (Google Drive JSONs)
        mden_dir = RAW_DIR / "clinical_dialogues/meddialog_en/gdrive"
        for jp in sorted(mden_dir.glob("*.json")):
            try:
                arr = json.loads(jp.read_text(encoding="utf-8"))
            except Exception:
                continue
            split = "test" if "test" in jp.name else ("dev" if "dev" in jp.name else "train")
            for idx, item in enumerate(arr):
                utts = item.get("utterances", []) if isinstance(item, dict) else []
                turns = [{"turn_number": i + 1, "speaker_role": "patient" if i % 2 == 0 else "doctor", "original_text": u, "question_type": None, "answer_type": None, "annotated_medical_entities": None, "explicit_positive_symptoms": [], "explicit_negative_symptoms": [], "uncertain_symptoms": [], "source_reference": str(idx)} for i, u in enumerate(utts)]
                if turns:
                    emit_dialogue("meddialog_en", "en", "REAL_ONLINE_CONSULTATION", split, turns, val="UNVERIFIED_ONLINE_CONSULTATION", idx=idx)

        # 6. Medical QA datasets -> questions & question_answers Parquet
        qa_hf_specs = [
            ("medmcqa", RAW_DIR / "medical_qa/medmcqa/hf_dataset", "en", "CLINICIAN_AUTHORED"),
            ("pubmedqa", RAW_DIR / "medical_qa/pubmedqa/hf_dataset", "en", "LITERATURE_MINED"),
            ("medxpertqa", RAW_DIR / "medical_qa/medxpertqa/hf_dataset", "en", "CLINICIAN_AUTHORED"),
            ("healthsearchqa", RAW_DIR / "clinical_dialogues/healthsearchqa/hf_dataset", "en", "REAL_ONLINE_CONSULTATION"),
            ("medcasereasoning", RAW_DIR / "adaptive_questioning/medcasereasoning/hf_dataset", "en", "LITERATURE_MINED"),
            ("medreason", RAW_DIR / "adaptive_questioning/medreason/hf_dataset", "en", "LLM_GENERATED"),
            ("gretelai_symptom_to_diagnosis", RAW_DIR / "disease_symptom/gretelai_symptom_to_diagnosis/hf_dataset", "en", "SYNTHETIC_PROBABILISTIC"),
            ("symptom2disease", RAW_DIR / "disease_symptom/symptom2disease/hf_dataset", "en", "UNKNOWN"),
        ]
        for did, dpath, lang, origin in qa_hf_specs:
            if not dpath.exists():
                continue
            for fp in sorted(dpath.rglob("*.parquet")):
                try:
                    df = pd.read_parquet(fp)
                except Exception:
                    continue
                for idx, r in df.head(50_000).iterrows():
                    q_txt = clean_text(r.get("question") or r.get("input_text") or r.get("text") or r.get("case_prompt") or r.get("QUESTION"))
                    ans_txt = clean_text(r.get("answer") or r.get("cop") or r.get("output_text") or r.get("label") or r.get("final_decision") or r.get("ANSWER"))
                    if not q_txt:
                        continue
                    qid = make_id("Q", did, fp.name, idx)
                    q_rows.append(
                        {
                            "question_id": qid,
                            "question_text": q_txt,
                            "original_question_text": q_txt,
                            "language": lang,
                            "question_type": "Clinical reasoning / QA",
                            "target_symptom_id": None,
                            "target_evidence_type": "QA_BENCHMARK",
                            "target_body_system": clean_text(r.get("subject_name") or r.get("medical_task")),
                            "answer_type": "MCQA" if "opa" in df.columns else "TEXT",
                            "answer_options": None,
                            "question_category": did,
                            "prerequisite_question_ids": None,
                            "prerequisite_evidence": None,
                            "clinical_context": None,
                            "source_dataset_id": did,
                            "source_record_id": f"{fp.name}_{idx}",
                            "question_origin": origin,
                            "validation_status": origin,
                        }
                    )
                    if ans_txt:
                        qa_rows.append(
                            {
                                "qa_id": make_id("QA", did, fp.name, idx),
                                "patient_id": None,
                                "encounter_id": None,
                                "dialogue_id": None,
                                "question_id": qid,
                                "question_order": 1,
                                "original_answer": ans_txt,
                                "normalized_answer": ans_txt,
                                "answer_status": "ANSWERED",
                                "categorical_value": ans_txt if len(ans_txt) < 40 else None,
                                "numerical_value": None,
                                "measurement_unit": None,
                                "selected_options": None,
                                "response_uncertainty": "CERTAIN",
                                "source_dataset_id": did,
                                "source_record_id": f"{fp.name}_{idx}",
                                "annotation_method": origin,
                            }
                        )

    write_parquet(q_rows, QUESTIONS_SCHEMA, STD_DIR / "questions" / "qa_questions.parquet")
    write_parquet(qa_rows, QUESTION_ANSWERS_SCHEMA, STD_DIR / "answers" / "qa_answers.parquet")
    return {"dialogues": dlg_count, "qa_questions": len(q_rows), "qa_answers": len(qa_rows)}


def main() -> None:
    with REG_PATH.open("r", encoding="utf-8") as f:
        reg_rows = list(csv.DictReader(f))
    reg_map = {r["dataset_id"]: r for r in reg_rows}
    mapper = EntityMapper()

    only_dialogues = "--only-dialogues" in sys.argv
    if not only_dialogues:
        print("1/3 Standardizing DDXPlus ~1.29M patients ...", flush=True)
        ddx_counts = process_ddxplus_patients(
            mapper,
            reg_map["ddxplus"]["license"],
            reg_map["ddxplus"]["data_origin"],
        )
        print("  DDXPlus:", ddx_counts)

        print("2/3 Standardizing clinical/patient datasets (MIMIC Demo, SCIN, Phenopackets, SYNAPSE, Semigran, PMC-Patients) ...", flush=True)
        clin_counts = process_clinical_and_patient_sets(mapper)
        print("  Clinical:", clin_counts)
    else:
        print("Skipping 1/3 and 2/3 (--only-dialogues) — preserving existing Parquet outputs.", flush=True)

    print("3/3 Standardizing clinical dialogues and QA benchmarks ...", flush=True)
    dlg_counts = process_dialogues_and_qa()
    print("  Dialogues/QA:", dlg_counts)


if __name__ == "__main__":
    main()
