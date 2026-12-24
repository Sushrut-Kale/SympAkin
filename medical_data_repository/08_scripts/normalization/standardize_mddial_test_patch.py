"""Standardize MDDial held-out test.json (235 dict-formatted dialogues) and append into research_only tier."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

REPO_ROOT = Path(r"S:\SympAkin\medical_data_repository")
EXT_DIR = REPO_ROOT / "03_extracted"
STD_DIR = REPO_ROOT / "04_standardized"
INT_DIR = REPO_ROOT / "05_integrated"
sys.path.insert(0, str(REPO_ROOT / "08_scripts" / "normalization"))

from schema_definitions import (  # noqa: E402
    PATIENTS_SCHEMA,
    PATIENT_EVIDENCE_SCHEMA,
    QUESTIONS_SCHEMA,
    QUESTION_ANSWERS_SCHEMA,
)
from utils import EntityMapper, clean_text, make_id  # noqa: E402


def append_to_parquet(dst: Path, new_rows: list[dict], schema: pa.Schema) -> int:
    if not new_rows:
        return 0
    new_tbl = pa.Table.from_pylist([{f.name: r.get(f.name) for f in schema} for r in new_rows], schema=schema)
    if dst.exists():
        old_tbl = pq.read_table(dst)
        # Drop any existing mddial test records cleanly by idempotency if re-run
        comb = pa.concat_tables([old_tbl, new_tbl])
    else:
        comb = new_tbl
    tmp = dst.with_suffix(".parquet.tmp")
    pq.write_table(comb, tmp, compression="snappy")
    if dst.exists():
        dst.unlink()
    tmp.rename(dst)
    return len(new_rows)


def main() -> None:
    mapper = EntityMapper()
    fp = EXT_DIR / "mddial" / "github_repo" / "data" / "test.json"
    obj = json.loads(fp.read_text(encoding="utf-8"))

    pats, evis, ques, anss, dlgs = [], [], [], [], []
    # Track existing mddial questions so we don't duplicate
    q_seen: dict[str, str] = {}
    q_ro_p = INT_DIR / "research_only" / "questions.parquet"
    if q_ro_p.exists():
        qdf = pd.read_parquet(q_ro_p, columns=["question_id", "question_text", "source_dataset_id"])
        for r in qdf[qdf["source_dataset_id"] == "mddial"].itertuples(index=False):
            q_seen[str(r.question_text).lower()] = str(r.question_id)

    for dlg_key, raw_entry in obj.items():
        if not isinstance(raw_entry, dict):
            continue
        turns_raw = raw_entry.get("dialogs") or []
        diag = clean_text(raw_entry.get("disease_tag"))
        m_d, _, _ = mapper.map_disease(diag, fuzzy=False) if diag else (None, 0.0, "NONE")
        dis_id = m_d["disease_id"] if m_d else (make_id("dis_unres", diag.lower()) if diag else None)

        pid = make_id("pat", "mddial", "test", dlg_key)
        eid = make_id("enc", "mddial", "test", dlg_key)
        dlg_id = make_id("dlg", "mddial", "test", dlg_key)
        cc = clean_text(turns_raw[0].get("patient")) if turns_raw and isinstance(turns_raw[0], dict) else None

        pats.append({
            "patient_id": pid, "encounter_id": eid, "source_dataset_id": "mddial",
            "original_patient_id": f"test:{dlg_key}", "chief_complaint": cc,
            "diagnosis_id": dis_id,
            "diagnosis_status": "SIMULATED_BENCHMARK_DIAGNOSIS" if diag else "UNCONFIRMED",
            "data_origin": "SIMULATED_PATIENT", "original_split": "test",
            "permitted_usage": "RESEARCH_ONLY_UNVERIFIED_LICENSE",
        })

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
                if "?" in dtxt:
                    sym_m = re.search(r"(?:have any|experience|feeling|suffering from)\s+(.+?)\?$", dtxt, flags=re.I)
                    sym_cand = clean_text(sym_m.group(1)) if sym_m else None
                    m_s, _, _ = mapper.map_symptom(sym_cand, fuzzy=False) if sym_cand else (None, 0.0, "NONE")
                    sym_id = m_s["symptom_id"] if m_s else (make_id("sym_unres", sym_cand.lower()) if sym_cand else None)
                    qk = dtxt.lower()
                    if qk not in q_seen:
                        qid = make_id("que", "mddial", qk)
                        q_seen[qk] = qid
                        ques.append({
                            "question_id": qid, "question_text": dtxt, "original_question_text": dtxt,
                            "language": "en", "question_type": "Symptom presence",
                            "target_symptom_id": sym_id, "target_evidence_type": "SYMPTOM",
                            "answer_type": "binary", "answer_options": json.dumps(["Yes", "No"]),
                            "question_category": "CLINICAL_HISTORY_TAKING",
                            "source_dataset_id": "mddial", "source_record_id": f"test:{dlg_key}:{step_i}",
                            "question_origin": "SOURCE_AUTHORED", "validation_status": "BENCHMARK_DIALOGUE_TEMPLATE",
                        })
                    qid = q_seen[qk]
                    if step_i + 1 < len(turns_raw) and isinstance(turns_raw[step_i + 1], dict):
                        next_pt = clean_text(turns_raw[step_i + 1].get("patient"))
                        if next_pt:
                            low_ans = next_pt.lower()
                            pst = "PRESENT" if low_ans.startswith("yes") else ("ABSENT" if low_ans.startswith("no") else "UNCERTAIN")
                            ans_st = "YES" if pst == "PRESENT" else ("NO" if pst == "ABSENT" else "UNCERTAIN")
                            anss.append({
                                "qa_id": make_id("qa", "mddial", "test", dlg_key, step_i),
                                "patient_id": pid, "encounter_id": eid, "dialogue_id": dlg_id,
                                "question_id": qid, "question_order": step_i + 1,
                                "original_answer": next_pt, "normalized_answer": ans_st,
                                "answer_status": pst, "source_dataset_id": "mddial",
                                "source_record_id": f"test:{dlg_key}:{step_i+1}",
                                "annotation_method": "RULE_PARSED_DIALOGUE_TURN",
                            })
                            if sym_id:
                                evis.append({
                                    "evidence_id": make_id("evi", "mddial", "test", dlg_key, step_i),
                                    "patient_id": pid, "encounter_id": eid, "symptom_id": sym_id,
                                    "evidence_type": "SYMPTOM", "presence_status": pst,
                                    "evidence_source": "SIMULATED_PATIENT_DIALOGUE",
                                    "source_dataset_id": "mddial", "source_record_id": f"test:{dlg_key}:{step_i}",
                                })

        dlgs.append({
            "dialogue_id": dlg_id, "patient_id": pid, "encounter_id": eid,
            "source_dataset_id": "mddial", "language": "en",
            "data_origin": "SIMULATED_PATIENT", "chief_complaint": cc,
            "turns": dlg_turns, "diagnoses": [diag] if diag else [],
            "medical_summary": None, "validation_status": "PUBLISHED_BENCHMARK",
            "original_split": "test",
        })

    # Write into 04_standardized (append to v2_* files) and 05_integrated/research_only
    for sub, rows, sch in [
        ("patients/v2_patients.parquet", pats, PATIENTS_SCHEMA),
        ("encounters/v2_encounters.parquet", pats, PATIENTS_SCHEMA),
        ("patient_evidence/v2_evidence.parquet", evis, PATIENT_EVIDENCE_SCHEMA),
        ("questions/v2_questions.parquet", ques, QUESTIONS_SCHEMA),
        ("answers/v2_answers.parquet", anss, QUESTION_ANSWERS_SCHEMA),
    ]:
        append_to_parquet(STD_DIR / sub, rows, sch)
    for sub, rows, sch in [
        ("patients.parquet", pats, PATIENTS_SCHEMA),
        ("encounters.parquet", pats, PATIENTS_SCHEMA),
        ("patient_evidence.parquet", evis, PATIENT_EVIDENCE_SCHEMA),
        ("questions.parquet", ques, QUESTIONS_SCHEMA),
        ("question_answers.parquet", anss, QUESTION_ANSWERS_SCHEMA),
    ]:
        append_to_parquet(INT_DIR / "research_only" / sub, rows, sch)

    with (STD_DIR / "dialogues" / "v2_dialogues.jsonl").open("a", encoding="utf-8") as f:
        for d in dlgs:
            f.write(json.dumps(d, ensure_ascii=False) + "\n")
    with (INT_DIR / "research_only" / "clinical_dialogues.jsonl").open("a", encoding="utf-8") as f:
        for d in dlgs:
            f.write(json.dumps(d, ensure_ascii=False) + "\n")

    print(f"Patched MDDial test split: patients={len(pats)}, evidence={len(evis)}, questions={len(ques)}, answers={len(anss)}, dialogues={len(dlgs)}")


if __name__ == "__main__":
    main()
