"""Standardization V2 adapters for all remaining public datasets and Task 3 acquisitions."""

from __future__ import annotations

import ast
import csv
import json
import re
import sys
import xml.etree.ElementTree as ET
import zipfile
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
import pymupdf

REPO_ROOT = Path(r"S:\SympAkin\medical_data_repository")
RAW_DIR = REPO_ROOT / "02_raw"
EXT_DIR = REPO_ROOT / "03_extracted"
STD_DIR = REPO_ROOT / "04_standardized"
SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))

from schema_definitions import (  # noqa: E402
    DISEASES_SCHEMA,
    DISEASE_SYMPTOM_RELATIONS_SCHEMA,
    MEDICAL_ENTITY_MAPPINGS_SCHEMA,
    PATIENTS_SCHEMA,
    PATIENT_EVIDENCE_SCHEMA,
    QUESTIONS_SCHEMA,
    QUESTION_ANSWERS_SCHEMA,
    RISK_FACTORS_SCHEMA,
    SYMPTOMS_SCHEMA,
    TRIAGE_EVIDENCE_SCHEMA,
)
from utils import EntityMapper, clean_text, make_id, norm_key  # noqa: E402


class ParquetStream:
    """Memory-safe streaming ParquetWriter enforcing an exact PyArrow schema."""

    def __init__(self, out_path: Path, schema: pa.Schema, flush_size: int = 100_000) -> None:
        self.out_path = out_path
        self.out_path.parent.mkdir(parents=True, exist_ok=True)
        self.schema = schema
        self.flush_size = flush_size
        self.cols = [f.name for f in schema]
        self.buf: list[dict[str, Any]] = []
        self.writer: pq.ParquetWriter | None = None
        self.total_rows = 0

    def add(self, row: dict[str, Any]) -> None:
        normalized = {c: row.get(c) for c in self.cols}
        self.buf.append(normalized)
        if len(self.buf) >= self.flush_size:
            self.flush()

    def flush(self) -> None:
        if not self.buf:
            return
        arrays = []
        for field in self.schema:
            vals = [r[field.name] for r in self.buf]
            arrays.append(pa.array(vals, type=field.type))
        tbl = pa.Table.from_arrays(arrays, schema=self.schema)
        if self.writer is None:
            self.writer = pq.ParquetWriter(self.out_path, self.schema, compression="snappy")
        self.writer.write_table(tbl)
        self.total_rows += len(self.buf)
        self.buf.clear()

    def close(self) -> int:
        self.flush()
        if self.writer is not None:
            self.writer.close()
        elif self.total_rows == 0:
            # Write valid empty schema parquet
            empty = pa.Table.from_arrays([pa.array([], type=f.type) for f in self.schema], schema=self.schema)
            pq.write_table(empty, self.out_path)
        return self.total_rows


class V2Pipeline:
    def __init__(self) -> None:
        self.mapper = EntityMapper()
        self.stats: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))

        self.w_dis = ParquetStream(STD_DIR / "diseases" / "v2_diseases.parquet", DISEASES_SCHEMA)
        self.w_sym = ParquetStream(STD_DIR / "symptoms" / "v2_symptoms.parquet", SYMPTOMS_SCHEMA)
        self.w_rel = ParquetStream(STD_DIR / "disease_symptom_relations" / "v2_relations.parquet", DISEASE_SYMPTOM_RELATIONS_SCHEMA)
        self.w_pat = ParquetStream(STD_DIR / "patients" / "v2_patients.parquet", PATIENTS_SCHEMA)
        self.w_enc = ParquetStream(STD_DIR / "encounters" / "v2_encounters.parquet", PATIENTS_SCHEMA)
        self.w_evi = ParquetStream(STD_DIR / "patient_evidence" / "v2_evidence.parquet", PATIENT_EVIDENCE_SCHEMA)
        self.w_que = ParquetStream(STD_DIR / "questions" / "v2_questions.parquet", QUESTIONS_SCHEMA)
        self.w_ans = ParquetStream(STD_DIR / "answers" / "v2_answers.parquet", QUESTION_ANSWERS_SCHEMA)
        self.w_rsk = ParquetStream(STD_DIR / "risk_factors" / "v2_risk_factors.parquet", RISK_FACTORS_SCHEMA)
        self.w_tri = ParquetStream(STD_DIR / "triage" / "v2_triage.parquet", TRIAGE_EVIDENCE_SCHEMA)
        self.w_map = ParquetStream(STD_DIR / "medical_terminology" / "v2_mappings.parquet", MEDICAL_ENTITY_MAPPINGS_SCHEMA)

        dlg_path = STD_DIR / "dialogues" / "v2_dialogues.jsonl"
        dlg_path.parent.mkdir(parents=True, exist_ok=True)
        self.f_dlg = dlg_path.open("w", encoding="utf-8")

    def write_dialogue(self, did: str, obj: dict[str, Any]) -> None:
        self.f_dlg.write(json.dumps(obj, ensure_ascii=False) + "\n")
        self.stats[did]["dialogues"] += 1

    def resolve_disease_id(self, name: str | None, icd10: str | None = None) -> tuple[str, float, str]:
        m, conf, meth = self.mapper.map_disease(name, icd10=icd10, fuzzy=False)
        if m and m.get("disease_id"):
            return m["disease_id"], float(conf), meth
        if icd10:
            c = icd10.strip().upper().replace(".", "")
            return f"ICD10:{c}", 0.9, "RAW_ICD10_CODE"
        return make_id("dis_unres", norm_key(name or "unknown")), 0.0, "UNRESOLVED"

    def resolve_symptom_id(self, name: str | None) -> tuple[str, float, str]:
        m, conf, meth = self.mapper.map_symptom(name, fuzzy=False)
        if m and m.get("symptom_id"):
            return m["symptom_id"], float(conf), meth
        return make_id("sym_unres", norm_key(name or "unknown")), 0.0, "UNRESOLVED"

    # ------------------------------------------------------------------
    # 1. OpenMedicalChatBox family: Dxy, MZ-4, MZ-10
    # ------------------------------------------------------------------
    def _process_omc_matrix_and_goals(self, did: str, base_dir: Path, prefix: str) -> None:
        dis_file = base_dir / f"diseases_{prefix}.txt"
        sym_file = base_dir / f"symptoms_{prefix}.txt"
        ds_file = base_dir / f"dise_sym_pro_{prefix}.txt"
        sd_file = base_dir / f"sym_dise_pro_{prefix}.txt"

        if dis_file.exists() and sym_file.exists():
            diseases = [l.strip() for l in dis_file.read_text(encoding="utf-8", errors="replace").splitlines() if l.strip()]
            symptoms = [l.strip() for l in sym_file.read_text(encoding="utf-8", errors="replace").splitlines() if l.strip()]
            dis_ids = []
            for d in diseases:
                dis_id, conf, meth = self.resolve_disease_id(d)
                dis_ids.append(dis_id)
                self.w_dis.add({
                    "disease_id": dis_id, "canonical_name": d, "original_name": d,
                    "source_dataset_id": did, "source_record_id": f"{did}:{d}",
                    "mapping_confidence": conf, "mapping_method": meth, "validation_status": "CLINICALLY_CURATED_SOURCE",
                })
                self.stats[did]["diseases"] += 1
            sym_ids = []
            for s in symptoms:
                sym_id, conf, meth = self.resolve_symptom_id(s)
                sym_ids.append(sym_id)
                self.w_sym.add({
                    "symptom_id": sym_id, "canonical_name": s, "original_name": s,
                    "source_dataset_id": did, "source_record_id": f"{did}:{s}",
                    "mapping_confidence": conf, "validation_status": "CLINICALLY_CURATED_SOURCE",
                })
                self.stats[did]["symptoms"] += 1

            # P(symptom | disease)
            if ds_file.exists():
                rows_mat = [l.strip().split() for l in ds_file.read_text(encoding="utf-8").splitlines() if l.strip()]
                for i, rvals in enumerate(rows_mat):
                    if i >= len(dis_ids):
                        break
                    for j, vstr in enumerate(rvals):
                        if j >= len(sym_ids):
                            break
                        val = float(vstr)
                        if val > 0.0:
                            self.w_rel.add({
                                "relation_id": make_id("rel", did, "psd", i, j),
                                "disease_id": dis_ids[i], "symptom_id": sym_ids[j],
                                "relationship_type": "POSITIVE_SYMPTOM_ASSOCIATION",
                                "symptom_presence_status": "PRESENT",
                                "probability_symptom_given_disease": val,
                                "original_probability": val,
                                "probability_type": "EMPIRICAL_CONDITIONAL_P_SYMPTOM_GIVEN_DISEASE",
                                "source_dataset_id": did,
                                "source_record_id": f"{did}:psd:{i}:{j}",
                                "evidence_type": "REAL_ONLINE_CONSULTATION",
                                "medical_validation_status": "EMPIRICAL_CORPUS_DERIVED",
                                "calculation_method": f"dise_sym_pro_{prefix}.txt",
                            })
                            self.stats[did]["relations"] += 1

            # P(disease | symptom)
            if sd_file.exists():
                rows_mat = [l.strip().split() for l in sd_file.read_text(encoding="utf-8").splitlines() if l.strip()]
                for i, rvals in enumerate(rows_mat):
                    if i >= len(sym_ids):
                        break
                    for j, vstr in enumerate(rvals):
                        if j >= len(dis_ids):
                            break
                        val = float(vstr)
                        if val > 0.0:
                            self.w_rel.add({
                                "relation_id": make_id("rel", did, "pds", i, j),
                                "disease_id": dis_ids[j], "symptom_id": sym_ids[i],
                                "relationship_type": "POSTERIOR_DISEASE_ASSOCIATION",
                                "symptom_presence_status": "PRESENT",
                                "probability_disease_given_symptom": val,
                                "original_probability": val,
                                "probability_type": "EMPIRICAL_POSTERIOR_P_DISEASE_GIVEN_SYMPTOM",
                                "source_dataset_id": did,
                                "source_record_id": f"{did}:pds:{i}:{j}",
                                "evidence_type": "REAL_ONLINE_CONSULTATION",
                                "medical_validation_status": "EMPIRICAL_CORPUS_DERIVED",
                                "calculation_method": f"sym_dise_pro_{prefix}.txt",
                            })
                            self.stats[did]["relations"] += 1

        for split_name, fname in [("train", f"train_goal_dict_{prefix}.txt"), ("test", f"test_goal_dict_{prefix}.txt")]:
            gf = base_dir / fname
            if not gf.exists():
                continue
            raw_txt = gf.read_text(encoding="utf-8", errors="replace").strip()
            if not raw_txt:
                continue
            try:
                recs = json.loads(raw_txt)
            except Exception:
                recs = ast.literal_eval(raw_txt)
            for idx, rec in enumerate(recs):
                cid = str(rec.get("consult_id", f"{split_name}_{idx}"))
                dtag = clean_text(rec.get("disease_tag"))
                dis_id, _, _ = self.resolve_disease_id(dtag) if dtag else (None, 0.0, "NONE")
                pid = make_id("pat", did, cid)
                eid = make_id("enc", did, cid)
                pat_row = {
                    "patient_id": pid, "encounter_id": eid, "source_dataset_id": did,
                    "original_patient_id": cid, "diagnosis_id": dis_id,
                    "diagnosis_status": "ONLINE_CONSULTATION_DIAGNOSIS" if dtag else "UNCONFIRMED",
                    "data_origin": "REAL_ONLINE_CONSULTATION", "original_split": split_name,
                    "permitted_usage": "RESEARCH_ONLY_UNVERIFIED_LICENSE",
                }
                self.w_pat.add(pat_row)
                self.w_enc.add(pat_row)
                self.stats[did]["patients"] += 1
                for slot_group, src_lbl in [("explicit_inform_slots", "EXPLICIT_SELF_REPORT"), ("implicit_inform_slots", "ELICITED_BY_PHYSICIAN")]:
                    slots = rec.get(slot_group) or {}
                    for sym_name, flag in slots.items():
                        sym_id, _, _ = self.resolve_symptom_id(sym_name)
                        if flag is True or str(flag) == "1":
                            pst = "PRESENT"
                        elif flag is False or str(flag) == "0":
                            pst = "ABSENT"
                        else:
                            pst = "UNCERTAIN"
                        self.w_evi.add({
                            "evidence_id": make_id("evi", did, cid, slot_group, sym_name),
                            "patient_id": pid, "encounter_id": eid, "symptom_id": sym_id,
                            "evidence_type": "SYMPTOM", "presence_status": pst,
                            "evidence_source": src_lbl, "source_dataset_id": did,
                            "source_record_id": f"{cid}:{sym_name}",
                        })
                        self.stats[did]["evidence"] += 1

    def run_dxy(self) -> None:
        base = EXT_DIR / "muzhi" / "github_repo" / "OpenMedicalChatBox" / "KRDS" / "dataset_dxy"
        self._process_omc_matrix_and_goals("dxy", base, "dxy")
        v2_file = EXT_DIR / "muzhi" / "github_repo" / "OpenMedicalChatBox" / "KRDS" / "dxy_dialog_data_dialog_v2.txt"
        if v2_file.exists():
            for line in v2_file.read_text(encoding="utf-8", errors="replace").splitlines():
                if not line.strip():
                    continue
                parts = line.split(" ", 1)
                if len(parts) != 2:
                    continue
                split_name, payload = parts[0], parts[1]
                items = ast.literal_eval(payload)
                for idx, item in enumerate(items):
                    dlg_id = make_id("dlg", "dxy", split_name, idx)
                    goal = item.get("goal") or {}
                    turns = []
                    if item.get("self_repo"):
                        turns.append({"turn": 1, "role": "patient", "text": clean_text(item["self_repo"])})
                    for t_i, u in enumerate(item.get("utterances") or [], start=2):
                        turns.append({"turn": t_i, "role": u.get("role", "unknown"), "text": clean_text(u.get("sentence") or str(u))})
                    self.write_dialogue("dxy", {
                        "dialogue_id": dlg_id, "patient_id": make_id("pat", "dxy_v2", split_name, idx),
                        "encounter_id": make_id("enc", "dxy_v2", split_name, idx),
                        "source_dataset_id": "dxy", "language": "zh",
                        "data_origin": "REAL_ONLINE_CONSULTATION",
                        "chief_complaint": clean_text(item.get("self_repo")),
                        "turns": turns,
                        "diagnoses": [goal.get("disease_tag")] if goal.get("disease_tag") else [],
                        "medical_summary": None, "validation_status": "PUBLISHED_BENCHMARK",
                        "original_split": split_name,
                    })

    def run_mz4(self) -> None:
        base = EXT_DIR / "mz_4" / "github_repo" / "OpenMedicalChatBox" / "Data" / "mz4" / "dataset_dxy"
        self._process_omc_matrix_and_goals("mz_4", base, "dxy")

    def run_mz10(self) -> None:
        base = EXT_DIR / "mz_10" / "github_repo" / "OpenMedicalChatBox" / "Data" / "mz10"
        for split_name, fname in [("train", "train_set.json"), ("test", "test_set.json")]:
            fp = base / fname
            if not fp.exists():
                continue
            recs = json.loads(fp.read_text(encoding="utf-8"))
            for idx, rec in enumerate(recs):
                raw_pid = str(rec.get("pid", f"{split_name}_{idx}"))
                dtag = clean_text(rec.get("label"))
                dis_id, _, _ = self.resolve_disease_id(dtag) if dtag else (None, 0.0, "NONE")
                pid = make_id("pat", "mz_10", split_name, raw_pid)
                eid = make_id("enc", "mz_10", split_name, raw_pid)
                pat_row = {
                    "patient_id": pid, "encounter_id": eid, "source_dataset_id": "mz_10",
                    "original_patient_id": raw_pid, "diagnosis_id": dis_id,
                    "diagnosis_status": "ONLINE_CONSULTATION_DIAGNOSIS" if dtag else "UNCONFIRMED",
                    "data_origin": "REAL_ONLINE_CONSULTATION", "original_split": split_name,
                    "permitted_usage": "RESEARCH_ONLY_UNVERIFIED_LICENSE",
                }
                self.w_pat.add(pat_row)
                self.w_enc.add(pat_row)
                self.stats["mz_10"]["patients"] += 1
                for slot_group, src_lbl in [("exp_sxs", "EXPLICIT_SELF_REPORT"), ("imp_sxs", "ELICITED_BY_PHYSICIAN")]:
                    slots = rec.get(slot_group) or {}
                    for sym_name, code in slots.items():
                        cstr = str(code).strip()
                        pst = "PRESENT" if cstr == "1" else ("ABSENT" if cstr == "0" else "UNCERTAIN")
                        sym_id, _, _ = self.resolve_symptom_id(sym_name)
                        self.w_evi.add({
                            "evidence_id": make_id("evi", "mz_10", split_name, raw_pid, slot_group, sym_name),
                            "patient_id": pid, "encounter_id": eid, "symptom_id": sym_id,
                            "evidence_type": "SYMPTOM", "presence_status": pst,
                            "evidence_source": src_lbl, "source_dataset_id": "mz_10",
                            "source_record_id": f"{raw_pid}:{sym_name}",
                        })
                        self.stats["mz_10"]["evidence"] += 1

    # ------------------------------------------------------------------
    # 2. MDDial
    # ------------------------------------------------------------------
    def run_mddial(self) -> None:
        base = EXT_DIR / "mddial" / "github_repo" / "data"
        q_seen: dict[str, str] = {}
        for split_name, fname in [("train", "train.json"), ("test", "test.json")]:
            fp = base / fname
            if not fp.exists():
                continue
            obj = json.loads(fp.read_text(encoding="utf-8"))
            for dlg_key, raw_entry in obj.items():
                if isinstance(raw_entry, dict):
                    turns_raw = raw_entry.get("dialogs") or []
                    explicit_diag = clean_text(raw_entry.get("disease_tag"))
                elif isinstance(raw_entry, list):
                    turns_raw = raw_entry
                    explicit_diag = None
                else:
                    continue
                if not turns_raw:
                    continue
                pid = make_id("pat", "mddial", split_name, dlg_key)
                eid = make_id("enc", "mddial", split_name, dlg_key)
                dlg_id = make_id("dlg", "mddial", split_name, dlg_key)

                # Extract final diagnosis from explicit tag or last doctor utterance
                last_doc = ""
                for t in reversed(turns_raw):
                    if isinstance(t, dict) and t.get("doctor"):
                        last_doc = str(t["doctor"])
                        break
                diag = explicit_diag
                if not diag:
                    m = re.search(r"having\s+from\s+(.+?)\.?$", last_doc, flags=re.I)
                    if m:
                        diag = clean_text(m.group(1))
                dis_id, _, _ = self.resolve_disease_id(diag) if diag else (None, 0.0, "NONE")

                pat_row = {
                    "patient_id": pid, "encounter_id": eid, "source_dataset_id": "mddial",
                    "original_patient_id": f"{split_name}:{dlg_key}",
                    "chief_complaint": clean_text(turns_raw[0].get("patient")) if isinstance(turns_raw[0], dict) else None,
                    "diagnosis_id": dis_id,
                    "diagnosis_status": "SIMULATED_BENCHMARK_DIAGNOSIS" if diag else "UNCONFIRMED",
                    "data_origin": "SIMULATED_PATIENT", "original_split": split_name,
                    "permitted_usage": "RESEARCH_ONLY_UNVERIFIED_LICENSE",
                }
                self.w_pat.add(pat_row)
                self.w_enc.add(pat_row)
                self.stats["mddial"]["patients"] += 1

                dlg_turns = []
                t_num = 0
                for step_i, pair in enumerate(turns_raw):
                    if not isinstance(pair, dict):
                        continue
                    ptxt = clean_text(pair.get("patient"))
                    dtxt = clean_text(pair.get("doctor"))
                    if ptxt:
                        t_num += 1
                        dlg_turns.append({"turn": t_num, "role": "patient", "text": ptxt})
                    if dtxt:
                        t_num += 1
                        dlg_turns.append({"turn": t_num, "role": "doctor", "text": dtxt})

                        # Doctor symptom question + next patient answer
                        if "?" in dtxt:
                            sym_m = re.search(r"(?:have any|experience|feeling|suffering from)\s+(.+?)\?$", dtxt, flags=re.I)
                            sym_cand = clean_text(sym_m.group(1)) if sym_m else None
                            sym_id, _, _ = self.resolve_symptom_id(sym_cand) if sym_cand else (None, 0.0, "UNRESOLVED")
                            qk = dtxt.lower()
                            if qk not in q_seen:
                                qid = make_id("que", "mddial", qk)
                                q_seen[qk] = qid
                                self.w_que.add({
                                    "question_id": qid, "question_text": dtxt, "original_question_text": dtxt,
                                    "language": "en", "question_type": "Symptom presence",
                                    "target_symptom_id": sym_id, "target_evidence_type": "SYMPTOM",
                                    "answer_type": "binary", "answer_options": json.dumps(["Yes", "No"]),
                                    "question_category": "CLINICAL_HISTORY_TAKING",
                                    "source_dataset_id": "mddial", "source_record_id": f"{split_name}:{dlg_key}:{step_i}",
                                    "question_origin": "SOURCE_AUTHORED", "validation_status": "BENCHMARK_DIALOGUE_TEMPLATE",
                                })
                                self.stats["mddial"]["questions"] += 1
                            qid = q_seen[qk]

                            if step_i + 1 < len(turns_raw) and isinstance(turns_raw[step_i + 1], dict):
                                next_pt = clean_text(turns_raw[step_i + 1].get("patient"))
                                if next_pt:
                                    low_ans = next_pt.lower()
                                    if low_ans.startswith("yes"):
                                        pst = "PRESENT"
                                        ans_st = "YES"
                                    elif low_ans.startswith("no"):
                                        pst = "ABSENT"
                                        ans_st = "NO"
                                    else:
                                        pst = "UNCERTAIN"
                                        ans_st = "UNCERTAIN"
                                    self.w_ans.add({
                                        "qa_id": make_id("qa", "mddial", split_name, dlg_key, step_i),
                                        "patient_id": pid, "encounter_id": eid, "dialogue_id": dlg_id,
                                        "question_id": qid, "question_order": step_i + 1,
                                        "original_answer": next_pt, "normalized_answer": ans_st,
                                        "answer_status": pst, "source_dataset_id": "mddial",
                                        "source_record_id": f"{split_name}:{dlg_key}:{step_i+1}",
                                        "annotation_method": "RULE_PARSED_DIALOGUE_TURN",
                                    })
                                    self.stats["mddial"]["answers"] += 1
                                    if sym_id:
                                        self.w_evi.add({
                                            "evidence_id": make_id("evi", "mddial", split_name, dlg_key, step_i),
                                            "patient_id": pid, "encounter_id": eid, "symptom_id": sym_id,
                                            "evidence_type": "SYMPTOM", "presence_status": pst,
                                            "evidence_source": "SIMULATED_PATIENT_DIALOGUE",
                                            "source_dataset_id": "mddial",
                                            "source_record_id": f"{split_name}:{dlg_key}:{step_i}",
                                        })
                                        self.stats["mddial"]["evidence"] += 1

                self.write_dialogue("mddial", {
                    "dialogue_id": dlg_id, "patient_id": pid, "encounter_id": eid,
                    "source_dataset_id": "mddial", "language": "en",
                    "data_origin": "SIMULATED_PATIENT", "chief_complaint": pat_row["chief_complaint"],
                    "turns": dlg_turns, "diagnoses": [diag] if diag else [],
                    "medical_summary": None, "validation_status": "PUBLISHED_BENCHMARK",
                    "original_split": split_name,
                })

    # ------------------------------------------------------------------
    # 3. Semigran 45 NEJM Vignettes
    # ------------------------------------------------------------------
    def run_semigran45(self) -> None:
        fp = EXT_DIR / "semigran_45" / "github_repo" / "nejm45_eval.csv"
        if not fp.exists():
            return
        df = pd.read_csv(fp)
        for idx, row in df.iterrows():
            title = clean_text(row.get("Title")) or f"Vignette_{idx+1}"
            care = clean_text(row.get("ExpectedCareRecommendation"))
            vig = clean_text(row.get("CondensedFormVignette") or row.get("Vignette"))
            feats = clean_text(row.get("Features"))
            pid = make_id("pat", "semigran_45", idx)
            eid = make_id("enc", "semigran_45", idx)
            pat_row = {
                "patient_id": pid, "encounter_id": eid, "source_dataset_id": "semigran_45",
                "original_patient_id": title, "chief_complaint": vig[:400] if vig else title,
                "triage_label": care, "data_origin": "CLINICIAN_AUTHORED",
                "original_split": "eval", "permitted_usage": "PUBLIC_OPEN",
            }
            self.w_pat.add(pat_row)
            self.w_enc.add(pat_row)
            self.stats["semigran_45"]["patients"] += 1
            if care:
                low_c = care.lower()
                std_tri = "EMERGENCY" if "emergency" in low_c or "emergent" in low_c else ("NON_URGENT" if "self" in low_c else "URGENT_PRIMARY_CARE")
                self.w_tri.add({
                    "triage_id": make_id("tri", "semigran_45", idx),
                    "evidence_combination": feats or vig,
                    "original_triage_label": care, "standardized_triage_label": std_tri,
                    "source_guideline": "Semigran et al. NEJM / BMJ 2015 45 Standardized Vignettes",
                    "clinical_context": title, "medical_validation_status": "CLINICIAN_AUTHORED_GOLD",
                    "source_dataset_id": "semigran_45", "source_record_id": title,
                })
                self.stats["semigran_45"]["triage"] += 1

    # ------------------------------------------------------------------
    # 4. Postzeun Patient-Doctor (DERIVED OSCE transcripts)
    # ------------------------------------------------------------------
    def run_postzeun(self) -> None:
        base = EXT_DIR / "postzeun_patient_doctor" / "hf_dataset"
        for fp in sorted(base.glob("*.txt")):
            txt = fp.read_text(encoding="utf-8", errors="replace")
            turns = []
            for m_i, line in enumerate(txt.splitlines()):
                s = clean_text(line)
                if not s:
                    continue
                if s.lower().startswith("doctor:") or s.lower().startswith("d:"):
                    turns.append({"turn": len(turns) + 1, "role": "doctor", "text": s.split(":", 1)[1].strip()})
                elif s.lower().startswith("patient:") or s.lower().startswith("p:"):
                    turns.append({"turn": len(turns) + 1, "role": "patient", "text": s.split(":", 1)[1].strip()})
            if turns:
                self.write_dialogue("postzeun_patient_doctor", {
                    "dialogue_id": make_id("dlg", "postzeun", fp.stem),
                    "patient_id": make_id("pat", "postzeun", fp.stem),
                    "encounter_id": make_id("enc", "postzeun", fp.stem),
                    "source_dataset_id": "postzeun_patient_doctor", "language": "en",
                    "data_origin": "DERIVED",
                    "chief_complaint": None, "turns": turns, "diagnoses": [],
                    "medical_summary": txt.split("Doctor:", 1)[0][:500] if "Doctor:" in txt else None,
                    "validation_status": "DERIVED_FROM_FAREEZ_OSCE_LINEAGE_DUPLICATE",
                    "original_split": "train",
                })

    # ------------------------------------------------------------------
    # 5. Abhishekgodara Symptoms to Diseases (Synthetic Kaggle CSV)
    # ------------------------------------------------------------------
    def run_abhishekgodara(self) -> None:
        fp = EXT_DIR / "abhishekgodara_symptoms_to_diseases" / "kaggle" / "symptoms-to-diseases" / "final_symptoms_to_disease.csv"
        if not fp.exists():
            return
        dis_counts: Counter[str] = Counter()
        pair_counts: Counter[tuple[str, str]] = Counter()
        with fp.open("r", encoding="utf-8", errors="replace") as f:
            reader = csv.DictReader(f)
            for idx, row in enumerate(reader):
                d = clean_text(row.get("diseases"))
                stxt = clean_text(row.get("symptom_text"))
                if not d or not stxt:
                    continue
                dis_id, _, _ = self.resolve_disease_id(d)
                dis_counts[dis_id] += 1
                pid = make_id("pat", "abhishekgodara", idx)
                eid = make_id("enc", "abhishekgodara", idx)
                pat_row = {
                    "patient_id": pid, "encounter_id": eid,
                    "source_dataset_id": "abhishekgodara_symptoms_to_diseases",
                    "original_patient_id": str(idx), "diagnosis_id": dis_id,
                    "diagnosis_status": "SYNTHETIC_DATASET_LABEL",
                    "data_origin": "SYNTHETIC_PROBABILISTIC", "original_split": "full",
                    "permitted_usage": "UNVERIFIED_QUARANTINE",
                }
                self.w_pat.add(pat_row)
                self.w_enc.add(pat_row)
                self.stats["abhishekgodara_symptoms_to_diseases"]["patients"] += 1
                syms = [clean_text(s) for s in stxt.split(",") if clean_text(s)]
                for s in syms:
                    sym_id, _, _ = self.resolve_symptom_id(s)
                    pair_counts[(dis_id, sym_id)] += 1
                    self.w_evi.add({
                        "evidence_id": make_id("evi", "abhishekgodara", idx, s),
                        "patient_id": pid, "encounter_id": eid, "symptom_id": sym_id,
                        "evidence_type": "SYMPTOM", "presence_status": "PRESENT",
                        "evidence_source": "SYNTHETIC_CASE_LIST",
                        "source_dataset_id": "abhishekgodara_symptoms_to_diseases",
                        "source_record_id": f"{idx}:{s}",
                    })
                    self.stats["abhishekgodara_symptoms_to_diseases"]["evidence"] += 1

        for (dis_id, sym_id), cnt in pair_counts.items():
            denom = dis_counts[dis_id]
            self.w_rel.add({
                "relation_id": make_id("rel", "abhishekgodara", dis_id, sym_id),
                "disease_id": dis_id, "symptom_id": sym_id,
                "relationship_type": "POSITIVE_SYMPTOM_ASSOCIATION",
                "symptom_presence_status": "PRESENT",
                "original_probability": round(cnt / denom, 6),
                "probability_type": "SYNTHETIC_SAMPLE_PROPORTION",
                "numerator": float(cnt), "denominator": float(denom), "sample_size": int(denom),
                "source_dataset_id": "abhishekgodara_symptoms_to_diseases",
                "source_record_id": f"{dis_id}:{sym_id}",
                "evidence_type": "SYNTHETIC_PROBABILISTIC",
                "medical_validation_status": "UNVALIDATED_SYNTHETIC_KAGGLE",
                "calculation_method": "Empirical frequency within synthetic CSV",
            })
            self.stats["abhishekgodara_symptoms_to_diseases"]["relations"] += 1

    # ------------------------------------------------------------------
    # 6. iCliniq-10k, NoteChat, Omi-Health SOAP, Sully Open Clinical
    # ------------------------------------------------------------------
    def run_icliniq(self) -> None:
        base = EXT_DIR / "icliniq_10k" / "hf_dataset" / "data"
        for pqf in sorted(base.glob("*.parquet")):
            df = pd.read_parquet(pqf)
            for idx, row in df.iterrows():
                inp = clean_text(row.get("input"))
                ans_real = clean_text(row.get("answer_icliniq"))
                if not inp:
                    continue
                dlg_id = make_id("dlg", "icliniq_10k", pqf.stem, idx)
                pid = make_id("pat", "icliniq_10k", pqf.stem, idx)
                eid = make_id("enc", "icliniq_10k", pqf.stem, idx)
                turns = [{"turn": 1, "role": "patient", "text": inp}]
                if ans_real:
                    turns.append({"turn": 2, "role": "doctor", "text": ans_real, "origin": "REAL_ONLINE_CONSULTATION"})
                self.write_dialogue("icliniq_10k", {
                    "dialogue_id": dlg_id, "patient_id": pid, "encounter_id": eid,
                    "source_dataset_id": "icliniq_10k", "language": "en",
                    "data_origin": "REAL_ONLINE_CONSULTATION", "chief_complaint": inp[:300],
                    "turns": turns, "diagnoses": [],
                    "medical_summary": None,
                    "validation_status": "REAL_ONLINE_PATIENT_MD_QA",
                    "original_split": "train",
                })
                # Preserve patient inquiry & physician response (categorized cleanly in Task 5 as CONSUMER_MEDICAL_QUERY)
                qid = make_id("que", "icliniq_10k", pqf.stem, idx)
                self.w_que.add({
                    "question_id": qid, "question_text": inp, "original_question_text": inp,
                    "language": "en", "question_type": "Consumer patient inquiry",
                    "target_evidence_type": "CONSULTATION_QUERY", "answer_type": "free_text",
                    "question_category": "CONSUMER_MEDICAL_QUERY",
                    "source_dataset_id": "icliniq_10k", "source_record_id": f"{pqf.stem}:{idx}",
                    "question_origin": "REAL_PATIENT_INQUIRY", "validation_status": "REAL_ONLINE_UNVERIFIED",
                })
                self.stats["icliniq_10k"]["questions"] += 1
                if ans_real:
                    self.w_ans.add({
                        "qa_id": make_id("qa", "icliniq_10k", pqf.stem, idx),
                        "patient_id": pid, "encounter_id": eid, "dialogue_id": dlg_id,
                        "question_id": qid, "question_order": 1,
                        "original_answer": ans_real, "normalized_answer": ans_real[:500],
                        "answer_status": "PHYSICIAN_RESPONSE",
                        "source_dataset_id": "icliniq_10k", "source_record_id": f"{pqf.stem}:{idx}",
                        "annotation_method": "REAL_ONLINE_PHYSICIAN_ANSWER",
                    })
                    self.stats["icliniq_10k"]["answers"] += 1

    def run_notechat(self) -> None:
        base = EXT_DIR / "notechat" / "hf_dataset"
        csv.field_size_limit(10 * 1024 * 1024)
        for cf in sorted(base.glob("*.csv")):
            split_tag = cf.stem
            with cf.open("r", encoding="utf-8", errors="replace") as f:
                reader = csv.DictReader(f)
                for idx, row in enumerate(reader):
                    conv = clean_text(row.get("conversation"))
                    note = clean_text(row.get("data"))
                    if not conv:
                        continue
                    turns = []
                    for line in conv.splitlines():
                        s = clean_text(line)
                        if not s:
                            continue
                        low = s.lower()
                        if low.startswith("doctor:") or low.startswith("physician:"):
                            turns.append({"turn": len(turns) + 1, "role": "doctor", "text": s.split(":", 1)[1].strip()})
                        elif low.startswith("patient:"):
                            turns.append({"turn": len(turns) + 1, "role": "patient", "text": s.split(":", 1)[1].strip()})
                    if not turns:
                        turns = [{"turn": 1, "role": "conversation", "text": conv}]
                    self.write_dialogue("notechat", {
                        "dialogue_id": make_id("dlg", "notechat", split_tag, idx),
                        "patient_id": make_id("pat", "notechat", split_tag, idx),
                        "encounter_id": make_id("enc", "notechat", split_tag, idx),
                        "source_dataset_id": "notechat", "language": "en",
                        "data_origin": "LLM_GENERATED", "chief_complaint": None,
                        "turns": turns, "diagnoses": [],
                        "medical_summary": note[:2000] if note else None,
                        "validation_status": "LLM_GENERATED_FROM_PMC_PATIENTS",
                        "original_split": split_tag,
                    })

    def run_omi_health_soap(self) -> None:
        base = EXT_DIR / "omi_health_soap" / "hf_dataset"
        for split_name in ["train", "validation", "test"]:
            jf = base / f"{split_name}.json"
            if not jf.exists():
                continue
            with jf.open("r", encoding="utf-8", errors="replace") as f:
                for idx, line in enumerate(f):
                    if not line.strip():
                        continue
                    obj = json.loads(line)
                    dlg_txt = clean_text(obj.get("dialogue"))
                    soap_txt = clean_text(obj.get("soap"))
                    if not dlg_txt:
                        continue
                    turns = []
                    for l in dlg_txt.splitlines():
                        s = clean_text(l)
                        if not s:
                            continue
                        low = s.lower()
                        if low.startswith("doctor:"):
                            turns.append({"turn": len(turns) + 1, "role": "doctor", "text": s.split(":", 1)[1].strip()})
                        elif low.startswith("patient:"):
                            turns.append({"turn": len(turns) + 1, "role": "patient", "text": s.split(":", 1)[1].strip()})
                    if not turns:
                        turns = [{"turn": 1, "role": "conversation", "text": dlg_txt}]
                    self.write_dialogue("omi_health_soap", {
                        "dialogue_id": make_id("dlg", "omi_health_soap", split_name, idx),
                        "patient_id": make_id("pat", "omi_health_soap", split_name, idx),
                        "encounter_id": make_id("enc", "omi_health_soap", split_name, idx),
                        "source_dataset_id": "omi_health_soap", "language": "en",
                        "data_origin": "DERIVED", "chief_complaint": None,
                        "turns": turns, "diagnoses": [],
                        "medical_summary": soap_txt,
                        "validation_status": "DERIVED_MEDICAL_DIALOGUE_SOAP",
                        "original_split": split_name,
                    })

    def run_sully(self) -> None:
        base = EXT_DIR / "sully_open_clinical" / "github_repo" / "dataset"
        mts_fp = base / "mts-dialog.jsonl"
        if mts_fp.exists():
            with mts_fp.open("r", encoding="utf-8", errors="replace") as f:
                for idx, line in enumerate(f):
                    if not line.strip():
                        continue
                    obj = json.loads(line)
                    dlg = obj.get("dialogue") or ""
                    self.write_dialogue("sully_open_clinical", {
                        "dialogue_id": make_id("dlg", "sully_open_clinical", "mts", idx),
                        "patient_id": make_id("pat", "sully_open_clinical", "mts", idx),
                        "encounter_id": make_id("enc", "sully_open_clinical", "mts", idx),
                        "source_dataset_id": "sully_open_clinical", "language": "en",
                        "data_origin": "DERIVED", "chief_complaint": None,
                        "turns": [{"turn": 1, "role": "conversation", "text": dlg}],
                        "diagnoses": [],
                        "medical_summary": clean_text(obj.get("section_text") or obj.get("summary")),
                        "validation_status": "DERIVED_COMPILATION_MTS_DIALOG",
                        "original_split": obj.get("split", "train"),
                    })
        for tr in sorted((base / "encounters").rglob("transcript.json")) if (base / "encounters").exists() else []:
            try:
                obj = json.loads(tr.read_text(encoding="utf-8"))
            except Exception:
                continue
            utts = obj if isinstance(obj, list) else (obj.get("turns") or obj.get("transcript") or [])
            turns = []
            for ti, u in enumerate(utts, start=1):
                if isinstance(u, dict):
                    turns.append({"turn": ti, "role": u.get("speaker") or u.get("role") or "speaker", "text": clean_text(u.get("text") or u.get("utterance"))})
            if turns:
                self.write_dialogue("sully_open_clinical", {
                    "dialogue_id": make_id("dlg", "sully_open_clinical", tr.parent.name),
                    "patient_id": make_id("pat", "sully_open_clinical", tr.parent.name),
                    "encounter_id": make_id("enc", "sully_open_clinical", tr.parent.name),
                    "source_dataset_id": "sully_open_clinical", "language": "en",
                    "data_origin": "DERIVED", "chief_complaint": None, "turns": turns,
                    "diagnoses": [], "medical_summary": None,
                    "validation_status": "DERIVED_COMPILATION_OPEN_ENCOUNTERS",
                    "original_split": "train",
                })

    # ------------------------------------------------------------------
    # 7. Epidemiology / Real Clinical Surveys: NHAMCS, NAMCS, NHANES
    # ------------------------------------------------------------------
    def _clean_cdc_val(self, raw: str) -> str | None:
        s = raw.strip()
        if not s or s in ("-9", "-8", "-7", "-99", "-98", "-97", "-9.0"):
            return None
        return s

    def run_nhamcs(self) -> None:
        fp = EXT_DIR / "nhamcs" / "direct" / "ed2021" / "ed2021"
        if not fp.exists():
            return
        triage_map = {"1": "Immediate", "2": "Emergent", "3": "Urgent", "4": "Semi-urgent", "5": "Nonurgent"}
        triage_std = {"1": "RESUSCITATION_IMMEDIATE", "2": "EMERGENT", "3": "URGENT", "4": "LESS_URGENT", "5": "NON_URGENT"}
        with fp.open("r", encoding="utf-8", errors="replace") as f:
            for idx, line in enumerate(f):
                if len(line) < 200:
                    continue
                age_s = self._clean_cdc_val(line[15:18])
                age_val = float(age_s) if age_s and age_s.isdigit() else None
                sex_code = line[24:25].strip()
                sex = "F" if sex_code == "1" else ("M" if sex_code == "2" else None)
                temp_s = self._clean_cdc_val(line[47:51])
                temp_f = float(temp_s) / 10.0 if temp_s and temp_s.isdigit() else None
                pulse_s = self._clean_cdc_val(line[51:54])
                respr_s = self._clean_cdc_val(line[54:57])
                bpsys_s = self._clean_cdc_val(line[57:60])
                bpdias_s = self._clean_cdc_val(line[60:63])
                popct_s = self._clean_cdc_val(line[63:66])
                immedr = self._clean_cdc_val(line[66:68])
                pain = self._clean_cdc_val(line[68:70])
                rfvs = [self._clean_cdc_val(line[a:b]) for a, b in [(72, 77), (77, 82), (82, 87)]]
                rfvs = [r for r in rfvs if r and not r.startswith("-")]
                diag1 = self._clean_cdc_val(line[121:125])
                icd_code = diag1.rstrip("-") if diag1 and not diag1.startswith("-") else None
                dis_id, _, _ = self.resolve_disease_id(None, icd10=icd_code) if icd_code else (None, 0.0, "NONE")

                vitals = {}
                if temp_f is not None:
                    vitals["temp_f"] = temp_f
                if pulse_s and pulse_s.isdigit():
                    vitals["hr"] = int(pulse_s)
                if respr_s and respr_s.isdigit():
                    vitals["rr"] = int(respr_s)
                if bpsys_s and bpsys_s.isdigit():
                    vitals["sbp"] = int(bpsys_s)
                if bpdias_s and bpdias_s.isdigit():
                    vitals["dbp"] = int(bpdias_s)
                if popct_s and popct_s.isdigit():
                    vitals["spo2"] = int(popct_s)

                tri_lbl = triage_map.get(immedr.lstrip("0") if immedr else "", None)
                pid = make_id("pat", "nhamcs_ed2021", idx)
                eid = make_id("enc", "nhamcs_ed2021", idx)
                pat_row = {
                    "patient_id": pid, "encounter_id": eid, "source_dataset_id": "nhamcs",
                    "original_patient_id": f"ED2021_{idx}", "age": age_val, "sex": sex,
                    "chief_complaint": f"RFV:{','.join(rfvs)}" if rfvs else None,
                    "vital_signs": json.dumps(vitals) if vitals else None,
                    "diagnosis_id": dis_id,
                    "diagnosis_status": "CLINICAL_ED_DIAGNOSIS_ICD10" if icd_code else "UNCONFIRMED",
                    "diagnosis_confirmation_method": "CDC_NHAMCS_ED_RECORD" if icd_code else None,
                    "triage_label": tri_lbl, "data_origin": "REAL_CLINICAL",
                    "original_split": "ed2021", "permitted_usage": "PUBLIC_OPEN",
                }
                self.w_pat.add(pat_row)
                self.w_enc.add(pat_row)
                self.stats["nhamcs"]["patients"] += 1

                for r_i, rfv in enumerate(rfvs):
                    self.w_evi.add({
                        "evidence_id": make_id("evi", "nhamcs", idx, "rfv", r_i),
                        "patient_id": pid, "encounter_id": eid, "symptom_id": f"NAMCS_RFV:{rfv}",
                        "evidence_type": "REASON_FOR_VISIT", "presence_status": "PRESENT",
                        "evidence_source": "CDC_ED_TRIAGE_INTAKE",
                        "source_dataset_id": "nhamcs", "source_record_id": f"ED2021_{idx}:RFV{r_i+1}",
                    })
                    self.stats["nhamcs"]["evidence"] += 1
                if pain and pain.isdigit():
                    self.w_evi.add({
                        "evidence_id": make_id("evi", "nhamcs", idx, "pain"),
                        "patient_id": pid, "encounter_id": eid, "symptom_id": "CLINICAL:PAIN_SCORE",
                        "evidence_type": "PAIN_SEVERITY", "presence_status": "PRESENT" if int(pain) > 0 else "ABSENT",
                        "severity": pain, "severity_scale": "0-10",
                        "evidence_source": "CDC_ED_TRIAGE_INTAKE",
                        "source_dataset_id": "nhamcs", "source_record_id": f"ED2021_{idx}:PAINSCALE",
                    })
                    self.stats["nhamcs"]["evidence"] += 1
                if tri_lbl:
                    std_k = immedr.lstrip("0") if immedr else ""
                    self.w_tri.add({
                        "triage_id": make_id("tri", "nhamcs", idx),
                        "disease_id": dis_id, "evidence_combination": f"RFV:{','.join(rfvs)}" if rfvs else None,
                        "original_triage_label": tri_lbl,
                        "standardized_triage_label": triage_std.get(std_k, "UNKNOWN"),
                        "source_guideline": "CDC NHAMCS 2021 ED Public-Use File (IMMEDR)",
                        "source_version": "2021", "population_scope": "US Emergency Departments",
                        "medical_validation_status": "REAL_CLINICAL_ED_TRIAGE",
                        "source_dataset_id": "nhamcs", "source_record_id": f"ED2021_{idx}",
                    })
                    self.stats["nhamcs"]["triage"] += 1

    def run_namcs(self) -> None:
        fp = EXT_DIR / "namcs" / "direct" / "namcs2019" / "namcs2019"
        if not fp.exists():
            return
        with fp.open("r", encoding="utf-8", errors="replace") as f:
            for idx, line in enumerate(f):
                if len(line) < 200:
                    continue
                age_s = self._clean_cdc_val(line[3:6])
                age_val = float(age_s) if age_s and age_s.isdigit() else None
                sex_code = line[10:11].strip()
                sex = "F" if sex_code == "1" else ("M" if sex_code == "2" else None)
                rfvs = [self._clean_cdc_val(line[a:b]) for a, b in [(47, 52), (52, 57), (57, 62)]]
                rfvs = [r for r in rfvs if r and not r.startswith("-")]
                diag1 = self._clean_cdc_val(line[94:98])
                icd_code = diag1.rstrip("-") if diag1 and not diag1.startswith("-") else None
                dis_id, _, _ = self.resolve_disease_id(None, icd10=icd_code) if icd_code else (None, 0.0, "NONE")
                temp_s = self._clean_cdc_val(line[174:178])
                bps_s = self._clean_cdc_val(line[179:182])
                bpd_s = self._clean_cdc_val(line[182:185])
                vitals = {}
                if temp_s and temp_s.isdigit():
                    vitals["temp_f"] = int(temp_s) / 10.0
                if bps_s and bps_s.isdigit():
                    vitals["sbp"] = int(bps_s)
                if bpd_s and bpd_s.isdigit():
                    vitals["dbp"] = int(bpd_s)

                pid = make_id("pat", "namcs_2019", idx)
                eid = make_id("enc", "namcs_2019", idx)
                pat_row = {
                    "patient_id": pid, "encounter_id": eid, "source_dataset_id": "namcs",
                    "original_patient_id": f"NAMCS2019_{idx}", "age": age_val, "sex": sex,
                    "chief_complaint": f"RFV:{','.join(rfvs)}" if rfvs else None,
                    "vital_signs": json.dumps(vitals) if vitals else None,
                    "diagnosis_id": dis_id,
                    "diagnosis_status": "CLINICAL_AMBULATORY_DIAGNOSIS_ICD10" if icd_code else "UNCONFIRMED",
                    "diagnosis_confirmation_method": "CDC_NAMCS_PHYSICIAN_SURVEY" if icd_code else None,
                    "data_origin": "REAL_CLINICAL", "original_split": "2019",
                    "permitted_usage": "PUBLIC_OPEN",
                }
                self.w_pat.add(pat_row)
                self.w_enc.add(pat_row)
                self.stats["namcs"]["patients"] += 1
                for r_i, rfv in enumerate(rfvs):
                    self.w_evi.add({
                        "evidence_id": make_id("evi", "namcs", idx, "rfv", r_i),
                        "patient_id": pid, "encounter_id": eid, "symptom_id": f"NAMCS_RFV:{rfv}",
                        "evidence_type": "REASON_FOR_VISIT", "presence_status": "PRESENT",
                        "evidence_source": "CDC_NAMCS_VISIT_FORM",
                        "source_dataset_id": "namcs", "source_record_id": f"NAMCS2019_{idx}:RFV{r_i+1}",
                    })
                    self.stats["namcs"]["evidence"] += 1

    def run_nhanes(self) -> None:
        demo_fp = EXT_DIR / "nhanes" / "direct" / "DEMO_L.XPT"
        mcq_fp = EXT_DIR / "nhanes" / "direct" / "MCQ_L.XPT"
        if not demo_fp.exists() or not mcq_fp.exists():
            return
        demo = pd.read_sas(demo_fp, format="xport")[["SEQN", "RIAGENDR", "RIDAGEYR"]]
        mcq = pd.read_sas(mcq_fp, format="xport")
        merged = mcq.merge(demo, on="SEQN", how="left")
        cond_cols = {
            "MCQ010": "Asthma",
            "AGQ030": "Hay fever",
            "MCQ053": "Anemia",
            "MCQ160A": "Arthritis",
            "MCQ160B": "Congestive heart failure",
            "MCQ160C": "Coronary heart disease",
            "MCQ160D": "Angina pectoris",
            "MCQ160E": "Myocardial infarction",
            "MCQ160F": "Stroke",
            "MCQ160M": "Thyroid condition",
            "MCQ160P": "COPD / emphysema / chronic bronchitis",
            "MCQ500": "Liver condition",
            "MCQ550": "Gallstones",
            "MCQ220": "Cancer or malignancy",
        }
        for _, row in merged.iterrows():
            seqn = int(row["SEQN"])
            age = float(row["RIDAGEYR"]) if pd.notna(row.get("RIDAGEYR")) else None
            g = row.get("RIAGENDR")
            sex = "M" if g == 1.0 else ("F" if g == 2.0 else None)
            pid = make_id("pat", "nhanes_L", seqn)
            eid = make_id("enc", "nhanes_L", seqn)
            pat_row = {
                "patient_id": pid, "encounter_id": eid, "source_dataset_id": "nhanes",
                "original_patient_id": f"SEQN_{seqn}", "age": age, "sex": sex,
                "data_origin": "REAL_CLINICAL", "original_split": "2021_2023_L",
                "permitted_usage": "PUBLIC_OPEN",
            }
            self.w_pat.add(pat_row)
            self.w_enc.add(pat_row)
            self.stats["nhanes"]["patients"] += 1
            for col, cname in cond_cols.items():
                if col not in merged.columns:
                    continue
                val = row.get(col)
                if pd.isna(val):
                    continue
                if val == 1.0:
                    pst = "PRESENT"
                elif val == 2.0:
                    pst = "ABSENT"
                elif val in (7.0, 9.0):
                    pst = "UNKNOWN"
                else:
                    continue
                self.w_evi.add({
                    "evidence_id": make_id("evi", "nhanes_L", seqn, col),
                    "patient_id": pid, "encounter_id": eid,
                    "symptom_id": f"NHANES_MCQ:{col}:{cname}",
                    "evidence_type": "MEDICAL_HISTORY_CONDITION", "presence_status": pst,
                    "evidence_source": "CDC_NHANES_QUESTIONNAIRE_MCQ_L",
                    "source_dataset_id": "nhanes", "source_record_id": f"SEQN_{seqn}:{col}",
                })
                self.stats["nhanes"]["evidence"] += 1

    # ------------------------------------------------------------------
    # 8. openFDA Drug Labels (Adverse Reactions / Boxed Warnings)
    # ------------------------------------------------------------------
    def run_openfda(self) -> None:
        part_dir = RAW_DIR / "adverse_events" / "openfda_drug_labels" / "direct" / "partitions"
        if not part_dir.exists():
            return
        seen_drugs: set[str] = set()
        for zp in sorted(part_dir.glob("*.zip")):
            with zipfile.ZipFile(zp, "r") as zf:
                for member in zf.namelist():
                    if not member.endswith(".json"):
                        continue
                    data = json.loads(zf.read(member))
                    for item in data.get("results") or []:
                        ofda = item.get("openfda") or {}
                        gname = (ofda.get("generic_name") or ofda.get("brand_name") or [None])[0]
                        gclean = clean_text(gname)
                        if not gclean:
                            continue
                        adv = item.get("adverse_reactions")
                        box = item.get("boxed_warning")
                        if not adv and not box:
                            continue
                        set_id = (ofda.get("spl_set_id") or [make_id("fda", gclean)])[0]
                        dedup_key = f"{gclean.lower()}|{set_id}"
                        if dedup_key in seen_drugs:
                            continue
                        seen_drugs.add(dedup_key)
                        adv_txt = clean_text(adv[0] if isinstance(adv, list) and adv else adv)
                        box_txt = clean_text(box[0] if isinstance(box, list) and box else box)
                        exp_def = (f"BOXED WARNING: {box_txt[:220]} | " if box_txt else "") + (f"ADVERSE REACTIONS: {adv_txt[:350]}" if adv_txt else "")
                        self.w_rsk.add({
                            "risk_factor_id": make_id("rsk", "openfda", set_id, gclean),
                            "risk_factor_name": gclean[:180],
                            "risk_factor_type": "DRUG_ADVERSE_REACTION_LABEL" if not box_txt else "DRUG_BOXED_WARNING_ADVERSE_REACTION",
                            "exposure_definition": exp_def[:600],
                            "population": "FDA Labeled Drug Product Prescribing Information",
                            "source_dataset_id": "openfda_drug_labels",
                            "evidence_quality": "REGULATORY_FDA_SPL_LABEL",
                            "provenance_reference": f"{zp.name}:{set_id}",
                        })
                        self.stats["openfda_drug_labels"]["risk_factors"] += 1

    # ------------------------------------------------------------------
    # 9. Biomedical NER Corpora: NCBI Disease, MedMentions
    # ------------------------------------------------------------------
    def run_ncbi_disease(self) -> None:
        base = EXT_DIR / "ncbi_disease" / "github_repo" / "conll"
        seen: set[str] = set()
        for split in ["train", "devel", "test"]:
            fp = base / f"{split}.tsv"
            if not fp.exists():
                continue
            cur_tokens: list[str] = []
            for line in fp.read_text(encoding="utf-8", errors="replace").splitlines():
                line = line.strip()
                if not line:
                    if cur_tokens:
                        seen.add(" ".join(cur_tokens))
                        cur_tokens.clear()
                    continue
                parts = line.split("\t")
                if len(parts) < 2:
                    continue
                tok, tag = parts[0], parts[1]
                if tag == "B-Disease":
                    if cur_tokens:
                        seen.add(" ".join(cur_tokens))
                    cur_tokens = [tok]
                elif tag == "I-Disease" and cur_tokens:
                    cur_tokens.append(tok)
                else:
                    if cur_tokens:
                        seen.add(" ".join(cur_tokens))
                        cur_tokens.clear()
            if cur_tokens:
                seen.add(" ".join(cur_tokens))

        for term in sorted(seen):
            norm = clean_text(term)
            if not norm:
                continue
            dis_id, conf, meth = self.resolve_disease_id(norm)
            self.w_dis.add({
                "disease_id": dis_id, "canonical_name": norm, "original_name": norm,
                "source_dataset_id": "ncbi_disease", "source_record_id": f"ncbi:{norm_key(norm)}",
                "mapping_confidence": conf, "mapping_method": meth, "validation_status": "LITERATURE_NER_CORPUS",
            })
            self.w_map.add({
                "mapping_id": make_id("map", "ncbi_disease", norm), "entity_type": "disease",
                "original_term": norm, "normalized_term": norm_key(norm),
                "source_vocabulary": "NCBI_DISEASE_CORPUS", "source_code": norm_key(norm),
                "target_vocabulary": "MONDO_OR_ICD10" if conf > 0 else "UNRESOLVED",
                "target_code": dis_id, "mapping_method": meth,
                "mapping_confidence": conf, "mapping_status": "MAPPED" if conf > 0 else "UNRESOLVED",
                "source_dataset_id": "ncbi_disease", "reviewer_status": "AUTO_V2",
            })
            self.stats["ncbi_disease"]["diseases"] += 1
            self.stats["ncbi_disease"]["mappings"] += 1

    def run_medmentions(self) -> None:
        fp = EXT_DIR / "medmentions" / "github_repo" / "st21pv" / "data" / "corpus_pubtator.txt"
        if not fp.exists():
            return
        dis_stys = {"T047", "T048", "T049", "T190", "T191"}
        sym_stys = {"T184"}
        seen_maps: set[tuple[str, str, str]] = set()
        with fp.open("r", encoding="utf-8", errors="replace") as f:
            for line in f:
                if "\t" not in line:
                    continue
                parts = line.rstrip("\n").split("\t")
                if len(parts) < 6:
                    continue
                mention = clean_text(parts[3])
                sty = parts[4].strip()
                cui = parts[5].replace("UMLS:", "").strip()
                if not mention or not cui:
                    continue
                if sty in dis_stys:
                    etype = "disease"
                elif sty in sym_stys:
                    etype = "symptom"
                else:
                    etype = f"biomedical_{sty}"
                key = (etype, norm_key(mention), cui)
                if key in seen_maps:
                    continue
                seen_maps.add(key)
                self.w_map.add({
                    "mapping_id": make_id("map", "medmentions", etype, key[1], cui),
                    "entity_type": etype, "original_term": mention, "normalized_term": key[1],
                    "source_vocabulary": f"MEDMENTIONS_ST21PV_{sty}", "source_code": key[1],
                    "target_vocabulary": "UMLS", "target_code": cui,
                    "mapping_method": "EXPERT_ANNOTATED_PUBMED_CORPUS", "mapping_confidence": 1.0,
                    "mapping_status": "VERIFIED_GOLD_CORPUS", "source_dataset_id": "medmentions",
                    "reviewer_status": "CORPUS_GOLD",
                })
                self.stats["medmentions"]["mappings"] += 1

    # ------------------------------------------------------------------
    # 10. Ontologies & Terminologies: CHV, ICD10, ICD10-CM, DOID, ORDO, HOOM, MeSH, MedlinePlus
    # ------------------------------------------------------------------
    def run_chv(self) -> None:
        fp = EXT_DIR / "chv" / "github_repo" / "data" / "CHV_concepts_terms_flatfile_20110204.tsv"
        if not fp.exists():
            return
        with fp.open("r", encoding="utf-8", errors="replace") as f:
            for idx, line in enumerate(f):
                cols = line.rstrip("\n").split("\t")
                if len(cols) < 4:
                    continue
                cui, term, chv_pref, umls_pref = clean_text(cols[0]), clean_text(cols[1]), clean_text(cols[2]), clean_text(cols[3])
                if not cui or not term:
                    continue
                self.w_map.add({
                    "mapping_id": make_id("map", "chv", cui, term, idx),
                    "entity_type": "consumer_health_concept", "original_term": term,
                    "normalized_term": norm_key(term), "source_vocabulary": "CHV",
                    "source_code": chv_pref or term, "target_vocabulary": "UMLS",
                    "target_code": cui, "mapping_method": "OAC_CHV_CURATED_CROSSWALK",
                    "mapping_confidence": 1.0, "mapping_status": "VERIFIED_CROSSWALK",
                    "source_dataset_id": "chv", "reviewer_status": f"UMLS:{umls_pref or ''}",
                })
                self.stats["chv"]["mappings"] += 1

    def run_icd10(self) -> None:
        fp = EXT_DIR / "icd10" / "github_repo" / "codes.csv"
        if not fp.exists():
            return
        with fp.open("r", encoding="utf-8", errors="replace") as f:
            reader = csv.reader(f)
            for idx, cols in enumerate(reader):
                if len(cols) < 5:
                    continue
                cat, code, desc = clean_text(cols[0]), clean_text(cols[2]), clean_text(cols[4])
                if not code or not desc:
                    continue
                dis_id = f"ICD10:{code}"
                self.w_dis.add({
                    "disease_id": dis_id, "canonical_name": desc, "original_name": desc,
                    "disease_category": cat, "ICD10_code": code,
                    "source_dataset_id": "icd10", "source_record_id": code,
                    "mapping_confidence": 1.0, "mapping_method": "OFFICIAL_CODE_TABLE",
                    "validation_status": "STANDARD_TERMINOLOGY",
                })
                self.w_map.add({
                    "mapping_id": make_id("map", "icd10", code, idx), "entity_type": "disease",
                    "original_term": desc, "normalized_term": norm_key(desc),
                    "source_vocabulary": "ICD10", "source_code": code,
                    "target_vocabulary": "ICD10", "target_code": code,
                    "mapping_method": "SELF_CANONICAL", "mapping_confidence": 1.0,
                    "mapping_status": "STANDARD_CODE", "source_dataset_id": "icd10",
                    "reviewer_status": "WHO_ICD10",
                })
                self.stats["icd10"]["diseases"] += 1
                self.stats["icd10"]["mappings"] += 1

    def run_icd10_cm(self) -> None:
        fp = EXT_DIR / "icd10_cm" / "direct" / "icd10cm-Code_Descriptions-2026" / "icd10cm-codes-2026.txt"
        if not fp.exists():
            return
        with fp.open("r", encoding="utf-8", errors="replace") as f:
            for idx, line in enumerate(f):
                line = line.rstrip("\r\n")
                if len(line) < 9:
                    continue
                code = line[:8].strip()
                desc = clean_text(line[8:])
                if not code or not desc:
                    continue
                self.w_map.add({
                    "mapping_id": make_id("map", "icd10_cm", code), "entity_type": "disease",
                    "original_term": desc, "normalized_term": norm_key(desc),
                    "source_vocabulary": "ICD10CM_2026", "source_code": code,
                    "target_vocabulary": "ICD10CM_2026", "target_code": code,
                    "mapping_method": "CMS_CDC_FY2026_CODE_TABLE", "mapping_confidence": 1.0,
                    "mapping_status": "STANDARD_CODE", "source_dataset_id": "icd10_cm",
                    "reviewer_status": "CMS_2026",
                })
                self.stats["icd10_cm"]["mappings"] += 1

    def run_doid(self) -> None:
        fp = EXT_DIR / "disease_ontology" / "direct" / "doid.obo"
        if not fp.exists():
            return
        cur: dict[str, Any] = {}
        in_term = False

        def flush_term(t: dict[str, Any]) -> None:
            if not t.get("id") or not t.get("name") or t.get("obsolete"):
                return
            doid = t["id"]
            name = t["name"]
            syns = t.get("synonyms", [])
            xrefs = t.get("xrefs", [])
            icd10 = next((x.split(":", 1)[1] for x in xrefs if x.startswith("ICD10CM:")), None)
            snomed = next((x.split(":", 1)[1] for x in xrefs if x.startswith("SNOMEDCT_US")), None)
            umls = next((x.split(":", 1)[1] for x in xrefs if x.startswith("UMLS_CUI:")), None)
            orpha = next((x for x in xrefs if x.startswith("ORDO:") or x.startswith("ORPHA:")), None)
            self.w_dis.add({
                "disease_id": doid, "canonical_name": name, "original_name": name,
                "synonyms": json.dumps(syns, ensure_ascii=False) if syns else None,
                "description": clean_text(t.get("def")),
                "ICD10_code": icd10, "SNOMED_CT_code": snomed, "UMLS_CUI": umls,
                "DOID": doid, "ORPHA_code": orpha,
                "source_dataset_id": "disease_ontology", "source_record_id": doid,
                "mapping_confidence": 1.0, "mapping_method": "OFFICIAL_ONTOLOGY_TERM",
                "validation_status": "STANDARD_ONTOLOGY",
            })
            self.stats["disease_ontology"]["diseases"] += 1
            for xr in xrefs:
                if ":" in xr:
                    tv, tc = xr.split(":", 1)
                    self.w_map.add({
                        "mapping_id": make_id("map", "doid", doid, xr), "entity_type": "disease",
                        "original_term": name, "normalized_term": norm_key(name),
                        "source_vocabulary": "DOID", "source_code": doid,
                        "target_vocabulary": tv, "target_code": tc,
                        "mapping_method": "ONTOLOGY_XREF", "mapping_confidence": 1.0,
                        "mapping_status": "VERIFIED_XREF", "source_dataset_id": "disease_ontology",
                        "reviewer_status": "DOID_2026_11_30",
                    })
                    self.stats["disease_ontology"]["mappings"] += 1

        with fp.open("r", encoding="utf-8", errors="replace") as f:
            for line in f:
                s = line.strip()
                if s == "[Term]":
                    if in_term:
                        flush_term(cur)
                    cur = {"synonyms": [], "xrefs": []}
                    in_term = True
                elif s.startswith("[") and s.endswith("]"):
                    if in_term:
                        flush_term(cur)
                    in_term = False
                elif in_term:
                    if s.startswith("id: "):
                        cur["id"] = s[4:].strip()
                    elif s.startswith("name: "):
                        cur["name"] = s[6:].strip()
                    elif s.startswith("def: "):
                        cur["def"] = s[5:].split('"')[1] if '"' in s else s[5:]
                    elif s.startswith("synonym: "):
                        m = re.search(r'"([^"]+)"', s)
                        if m:
                            cur["synonyms"].append(m.group(1))
                    elif s.startswith("xref: "):
                        cur["xrefs"].append(s[6:].strip().split(" ")[0])
                    elif s == "is_obsolete: true":
                        cur["obsolete"] = True
        if in_term:
            flush_term(cur)

    def run_ordo(self) -> None:
        fp = EXT_DIR / "ordo" / "direct" / "ORDO_en_4.9.owl"
        if not fp.exists():
            return
        about_key = "{http://www.w3.org/1999/02/22-rdf-syntax-ns#}about"
        for _, elem in ET.iterparse(str(fp), events=("end",)):
            if elem.tag.endswith("Class"):
                about = elem.attrib.get(about_key, "")
                if "Orphanet_" in about and about.rsplit("_", 1)[-1].isdigit():
                    num = about.rsplit("_", 1)[-1]
                    orpha = f"ORPHA:{num}"
                    lbl = None
                    syns = []
                    xrefs = []
                    for ch in elem:
                        t = ch.tag.split("}")[-1]
                        if t == "label" and ch.text:
                            lbl = clean_text(ch.text)
                        elif t == "altLabel" and ch.text:
                            syns.append(clean_text(ch.text))
                        elif t == "hasDbXref" and ch.text:
                            xrefs.append(ch.text.strip())
                    if lbl:
                        icd10 = next((x.split(":", 1)[1] for x in xrefs if x.startswith("ICD-10:")), None)
                        umls = next((x.split(":", 1)[1] for x in xrefs if x.startswith("UMLS:")), None)
                        self.w_dis.add({
                            "disease_id": orpha, "canonical_name": lbl, "original_name": lbl,
                            "synonyms": json.dumps([s for s in syns if s], ensure_ascii=False) if syns else None,
                            "ICD10_code": icd10, "UMLS_CUI": umls, "ORPHA_code": orpha,
                            "source_dataset_id": "ordo", "source_record_id": orpha,
                            "mapping_confidence": 1.0, "mapping_method": "OFFICIAL_ORDO_OWL",
                            "validation_status": "STANDARD_ONTOLOGY",
                        })
                        self.stats["ordo"]["diseases"] += 1
                        for xr in xrefs:
                            if ":" in xr:
                                tv, tc = xr.split(":", 1)
                                self.w_map.add({
                                    "mapping_id": make_id("map", "ordo", orpha, xr), "entity_type": "disease",
                                    "original_term": lbl, "normalized_term": norm_key(lbl),
                                    "source_vocabulary": "ORDO_4_9", "source_code": orpha,
                                    "target_vocabulary": tv, "target_code": tc,
                                    "mapping_method": "ORDO_DBXREF", "mapping_confidence": 1.0,
                                    "mapping_status": "VERIFIED_XREF", "source_dataset_id": "ordo",
                                    "reviewer_status": "ORDO_4.9",
                                })
                                self.stats["ordo"]["mappings"] += 1
                elem.clear()

    def run_hoom(self) -> None:
        fp = EXT_DIR / "hoom" / "direct" / "hoom_orphanet_3.1" / "hoom_orphanet_3.1.owl"
        if not fp.exists():
            return
        about_key = "{http://www.w3.org/1999/02/22-rdf-syntax-ns#}about"
        res_key = "{http://www.w3.org/1999/02/22-rdf-syntax-ns#}resource"
        freq_bounds = {
            "Obligate": (1.0, 1.0),
            "VeryFrequent": (0.80, 0.99),
            "Frequent": (0.30, 0.79),
            "Occasional": (0.05, 0.29),
            "VeryRare": (0.01, 0.04),
            "Excluded": (0.0, 0.0),
        }
        for _, elem in ET.iterparse(str(fp), events=("end",)):
            if elem.tag.endswith("Class"):
                about = elem.attrib.get(about_key, "")
                if "Orphanet_" in about and about.rsplit("_", 1)[-1].isdigit():
                    orpha = f"ORPHA:{about.rsplit('_', 1)[-1]}"
                    for ch in elem:
                        if ch.tag.endswith("hasHPOannotation"):
                            hp_id = None
                            fcat = None
                            for sub in ch:
                                st = sub.tag.split("}")[-1]
                                if st == "hasHPOId" and sub.text:
                                    hp_id = sub.text.strip()
                                elif st == "type":
                                    r = sub.attrib.get(res_key, "")
                                    if "HOOM/" in r:
                                        cand = r.rsplit("/", 1)[-1]
                                        if cand in freq_bounds or cand in ("PathognomonicSign", "PublishedDiagnosticCriterion"):
                                            if cand in freq_bounds:
                                                fcat = cand
                            if hp_id:
                                lo, hi = freq_bounds.get(fcat, (None, None))
                                is_excl = fcat == "Excluded"
                                self.w_rel.add({
                                    "relation_id": make_id("rel", "hoom", orpha, hp_id, fcat or "UNK"),
                                    "disease_id": orpha, "symptom_id": hp_id,
                                    "relationship_type": "EXCLUDED_PHENOTYPE" if is_excl else "POSITIVE_SYMPTOM_ASSOCIATION",
                                    "symptom_presence_status": "ABSENT" if is_excl else "PRESENT",
                                    "frequency_category": fcat,
                                    "frequency_lower_bound": lo, "frequency_upper_bound": hi,
                                    "source_dataset_id": "hoom", "source_record_id": f"{orpha}:{hp_id}",
                                    "evidence_type": "CLINICIAN_CURATED_KNOWLEDGE",
                                    "medical_validation_status": "ORPHANET_HOOM_3_1",
                                    "calculation_method": "HOOM OWL Orphanet-HPO annotation",
                                })
                                self.stats["hoom"]["relations"] += 1
                elem.clear()

    def run_mesh(self) -> None:
        fp = EXT_DIR / "mesh" / "direct" / "desc2026.xml"
        if not fp.exists():
            return
        for _, elem in ET.iterparse(str(fp), events=("end",)):
            if elem.tag == "DescriptorRecord":
                dui = elem.findtext("DescriptorUI")
                dname = elem.findtext("DescriptorName/String")
                trees = [t.text for t in elem.findall("TreeNumberList/TreeNumber") if t.text]
                is_sym = any(t.startswith("C23.888") for t in trees)
                is_dis = any(t.startswith("C") for t in trees)
                if dui and dname and (is_sym or is_dis):
                    syns = list({clean_text(s.text) for s in elem.findall("ConceptList/Concept/TermList/Term/String") if clean_text(s.text) and clean_text(s.text) != dname})
                    mesh_id = f"MESH:{dui}"
                    if is_sym:
                        self.w_sym.add({
                            "symptom_id": mesh_id, "canonical_name": dname, "original_name": dname,
                            "synonyms": json.dumps(syns[:20], ensure_ascii=False) if syns else None,
                            "MeSH_id": dui, "source_dataset_id": "mesh", "source_record_id": dui,
                            "mapping_confidence": 1.0, "validation_status": "NLM_MESH_2026",
                        })
                        self.stats["mesh"]["symptoms"] += 1
                    if is_dis:
                        self.w_dis.add({
                            "disease_id": mesh_id, "canonical_name": dname, "original_name": dname,
                            "synonyms": json.dumps(syns[:20], ensure_ascii=False) if syns else None,
                            "disease_category": trees[0] if trees else None,
                            "source_dataset_id": "mesh", "source_record_id": dui,
                            "mapping_confidence": 1.0, "mapping_method": "NLM_MESH_2026",
                            "validation_status": "NLM_MESH_2026",
                        })
                        self.stats["mesh"]["diseases"] += 1
                    self.w_map.add({
                        "mapping_id": make_id("map", "mesh", dui),
                        "entity_type": "symptom" if is_sym else "disease",
                        "original_term": dname, "normalized_term": norm_key(dname),
                        "source_vocabulary": "MESH_2026", "source_code": dui,
                        "target_vocabulary": "MESH_2026", "target_code": dui,
                        "mapping_method": "OFFICIAL_NLM_MESH", "mapping_confidence": 1.0,
                        "mapping_status": "STANDARD_CODE", "source_dataset_id": "mesh",
                        "reviewer_status": "NLM_2026",
                    })
                    self.stats["mesh"]["mappings"] += 1
                elem.clear()

    def run_medlineplus_topics(self) -> None:
        fp = EXT_DIR / "medlineplus_topics" / "direct" / "mplus_topics_2026-12-17.xml"
        if not fp.exists():
            return
        for _, elem in ET.iterparse(str(fp), events=("end",)):
            if elem.tag == "health-topic":
                if elem.attrib.get("language") == "English":
                    tid = elem.attrib.get("id")
                    title = clean_text(elem.attrib.get("title"))
                    syns = [clean_text(a.text) for a in elem.findall("also-called") if clean_text(a.text)]
                    desc = clean_text(elem.attrib.get("meta-desc"))
                    if tid and title:
                        dis_id, conf, meth = self.resolve_disease_id(title)
                        self.w_dis.add({
                            "disease_id": dis_id, "canonical_name": title, "original_name": title,
                            "synonyms": json.dumps(syns, ensure_ascii=False) if syns else None,
                            "description": desc, "source_dataset_id": "medlineplus_topics",
                            "source_record_id": f"MPLUS:{tid}", "mapping_confidence": conf,
                            "mapping_method": meth, "validation_status": "NLM_CONSUMER_HEALTH_CURATED",
                        })
                        self.stats["medlineplus_topics"]["diseases"] += 1
                        for syn in syns:
                            self.w_map.add({
                                "mapping_id": make_id("map", "mplus_topics", tid, syn),
                                "entity_type": "disease_or_topic", "original_term": syn,
                                "normalized_term": norm_key(syn), "source_vocabulary": "MEDLINEPLUS_TOPICS",
                                "source_code": tid, "target_vocabulary": "MONDO_OR_UNRESOLVED",
                                "target_code": dis_id, "mapping_method": "CONSUMER_SYNONYM_LIST",
                                "mapping_confidence": conf, "mapping_status": "VERIFIED_CONSUMER_SYNONYM",
                                "source_dataset_id": "medlineplus_topics", "reviewer_status": "NLM_2026",
                            })
                            self.stats["medlineplus_topics"]["mappings"] += 1
                elem.clear()

    def run_medlineplus_genetics(self) -> None:
        fp = EXT_DIR / "medlineplus_genetics" / "direct" / "ghr-summaries.xml"
        if not fp.exists():
            return
        tree = ET.parse(fp)
        for cond in tree.getroot().iter():
            if not cond.tag.endswith("health-condition-summary"):
                continue
            name = None
            syns = []
            dbkeys = []
            texts = []
            for ch in cond:
                ct = ch.tag.split("}")[-1]
                if ct == "name":
                    name = clean_text(ch.text)
                elif ct == "synonym-list":
                    syns = [clean_text(s.text) for s in ch if clean_text(s.text)]
                elif ct == "db-key-list":
                    for dk in ch:
                        db = None
                        key = None
                        for dch in dk:
                            if dch.tag.endswith("db"):
                                db = clean_text(dch.text)
                            elif dch.tag.endswith("key"):
                                key = clean_text(dch.text)
                        if db and key:
                            dbkeys.append((db, key))
                elif ct == "text-list":
                    for t in ch:
                        if t.text:
                            texts.append(t.text.strip())
            if not name:
                continue
            icd10 = next((k for d, k in dbkeys if d == "ICD-10"), None)
            snomed = next((k for d, k in dbkeys if d == "SNOMED CT"), None)
            mesh = next((k for d, k in dbkeys if d == "MeSH"), None)
            dis_id, conf, meth = self.resolve_disease_id(name, icd10=icd10)
            self.w_dis.add({
                "disease_id": dis_id, "canonical_name": name, "original_name": name,
                "synonyms": json.dumps(syns, ensure_ascii=False) if syns else None,
                "description": clean_text(" ".join(texts))[:1000] if texts else None,
                "ICD10_code": icd10, "SNOMED_CT_code": snomed,
                "source_dataset_id": "medlineplus_genetics", "source_record_id": name,
                "mapping_confidence": conf, "mapping_method": meth,
                "validation_status": "NLM_MEDLINEPLUS_GENETICS",
            })
            self.stats["medlineplus_genetics"]["diseases"] += 1
            for db, key in dbkeys:
                self.w_map.add({
                    "mapping_id": make_id("map", "mplus_gen", name, db, key),
                    "entity_type": "disease", "original_term": name, "normalized_term": norm_key(name),
                    "source_vocabulary": "MEDLINEPLUS_GENETICS", "source_code": name,
                    "target_vocabulary": db, "target_code": key,
                    "mapping_method": "NLM_GHR_XREF", "mapping_confidence": 1.0,
                    "mapping_status": "VERIFIED_XREF", "source_dataset_id": "medlineplus_genetics",
                    "reviewer_status": "NLM_XML",
                })
                self.stats["medlineplus_genetics"]["mappings"] += 1

    def run_pro_ctcae(self) -> None:
        fp = EXT_DIR / "pro_ctcae" / "direct" / "item-library.pdf"
        if not fp.exists():
            return
        doc = pymupdf.open(fp)
        txt = "\n".join(p.get_text() for p in doc)
        lines = [clean_text(l) for l in txt.splitlines()]
        lines = [l for l in lines if l]
        attr_map = {
            "F": ("Frequency", "In the last 7 days, how OFTEN did you have {sym}?", "categorical", ["Never", "Rarely", "Occasionally", "Frequently", "Almost constantly"]),
            "S": ("Severity", "In the last 7 days, what was the SEVERITY of your {sym} at its WORST?", "categorical", ["None", "Mild", "Moderate", "Severe", "Very severe"]),
            "I": ("Interference", "In the last 7 days, how much did {sym} INTERFERE with your usual or daily activities?", "categorical", ["Not at all", "A little bit", "Somewhat", "Quite a bit", "Very much"]),
            "P": ("Presence", "In the last 7 days, did you have any {sym}?", "binary", ["Yes", "No"]),
            "A": ("Amount", "In the last 7 days, did you have any {sym} (amount)?", "categorical", ["Not at all", "A little bit", "Somewhat", "Quite a bit", "Very much"]),
        }
        q_type_map = {
            "F": "Symptom progression",
            "S": "Pain severity",
            "I": "Other clinically relevant questions",
            "P": "Symptom presence",
            "A": "Pain severity",
        }
        cur_label_parts: list[str] = []
        skip_prefixes = ("patient-reported outcomes", "for adverse events", "quick guide", "*", "attributes:")
        for line in lines:
            low = line.lower()
            if any(low.startswith(sp) for sp in skip_prefixes):
                continue
            if re.fullmatch(r"[FSIPA]{1,3}", line):
                if cur_label_parts:
                    sym_name = " ".join(cur_label_parts).strip()
                    cur_label_parts.clear()
                    # Heuristic: skip section headers like single-word preceding headers? Wait - we concatenated until attribute!
                    # Actually section headers precede items without attributes, so take last meaningful phrase or full phrase cleanly
                    sym_id, conf, _ = self.resolve_symptom_id(sym_name)
                    self.w_sym.add({
                        "symptom_id": sym_id, "canonical_name": sym_name, "original_name": sym_name,
                        "severity_scale": line, "source_dataset_id": "pro_ctcae",
                        "source_record_id": sym_name, "mapping_confidence": conf,
                        "validation_status": "NCI_PRO_CTCAE_VALIDATED",
                    })
                    self.stats["pro_ctcae"]["symptoms"] += 1
                    for ch in line:
                        aname, tmpl, atype, opts = attr_map[ch]
                        qtxt = tmpl.format(sym=sym_name.lower())
                        self.w_que.add({
                            "question_id": make_id("que", "pro_ctcae", sym_name, ch),
                            "question_text": qtxt, "original_question_text": f"PRO-CTCAE {sym_name} [{aname}]",
                            "language": "en", "question_type": q_type_map[ch],
                            "target_symptom_id": sym_id, "target_evidence_type": f"PRO_CTCAE_{aname.upper()}",
                            "answer_type": atype, "answer_options": json.dumps(opts),
                            "question_category": "CLINICAL_HISTORY_TAKING",
                            "source_dataset_id": "pro_ctcae", "source_record_id": f"{sym_name}:{ch}",
                            "question_origin": "SOURCE_AUTHORED", "validation_status": "NCI_PRO_CTCAE_VALIDATED",
                        })
                        self.stats["pro_ctcae"]["questions"] += 1
            else:
                # Section headers inside the 1-page quick guide typically stand on their own before items
                if line in {"Attention/Memory", "Cardio/Circulatory", "Sleep/Wake", "Neurological", "Sexual", "Cutaneous", "Pain", "Gastrointestinal", "Oral", "Respiratory", "Mood", "Miscellaneous"}:
                    cur_label_parts.clear()
                else:
                    cur_label_parts.append(line)

    def run_all(self) -> None:
        steps = [
            ("dxy", self.run_dxy),
            ("mz_4", self.run_mz4),
            ("mz_10", self.run_mz10),
            ("mddial", self.run_mddial),
            ("semigran_45", self.run_semigran45),
            ("postzeun_patient_doctor", self.run_postzeun),
            ("abhishekgodara_symptoms_to_diseases", self.run_abhishekgodara),
            ("icliniq_10k", self.run_icliniq),
            ("notechat", self.run_notechat),
            ("omi_health_soap", self.run_omi_health_soap),
            ("sully_open_clinical", self.run_sully),
            ("nhamcs", self.run_nhamcs),
            ("namcs", self.run_namcs),
            ("nhanes", self.run_nhanes),
            ("openfda_drug_labels", self.run_openfda),
            ("ncbi_disease", self.run_ncbi_disease),
            ("medmentions", self.run_medmentions),
            ("chv", self.run_chv),
            ("icd10", self.run_icd10),
            ("icd10_cm", self.run_icd10_cm),
            ("disease_ontology", self.run_doid),
            ("ordo", self.run_ordo),
            ("hoom", self.run_hoom),
            ("mesh", self.run_mesh),
            ("medlineplus_topics", self.run_medlineplus_topics),
            ("medlineplus_genetics", self.run_medlineplus_genetics),
            ("pro_ctcae", self.run_pro_ctcae),
        ]
        for name, fn in steps:
            print(f"[V2_ADAPTER] Running {name} ...", flush=True)
            fn()
            print(f"  done {name}: {dict(self.stats[name])}", flush=True)

        self.f_dlg.close()
        totals = {
            "v2_diseases": self.w_dis.close(),
            "v2_symptoms": self.w_sym.close(),
            "v2_relations": self.w_rel.close(),
            "v2_patients": self.w_pat.close(),
            "v2_encounters": self.w_enc.close(),
            "v2_evidence": self.w_evi.close(),
            "v2_questions": self.w_que.close(),
            "v2_answers": self.w_ans.close(),
            "v2_risk_factors": self.w_rsk.close(),
            "v2_triage": self.w_tri.close(),
            "v2_mappings": self.w_map.close(),
        }
        summary = {"per_dataset": {k: dict(v) for k, v in self.stats.items()}, "table_totals": totals}
        out_meta = REPO_ROOT / "06_quality_reports" / "schema_validation" / "v2_adapters_summary.json"
        out_meta.write_text(json.dumps(summary, indent=2), encoding="utf-8")
        print("V2_ADAPTERS_TABLE_TOTALS:", json.dumps(totals, indent=2))


if __name__ == "__main__":
    V2Pipeline().run_all()
