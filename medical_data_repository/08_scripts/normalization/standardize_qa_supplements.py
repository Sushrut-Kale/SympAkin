"""Standardize remaining QA, clinical-case reasoning, and symptom-text datasets (MedCaseReasoning answers, MedXpertQA, MedReason, HealthSearchQA, CMB-Clin, MedQA-CS, LiveQA, GretelAI, Symptom2Disease)."""

from __future__ import annotations

import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

sys.path.insert(0, str(Path(__file__).resolve().parent))
from schema_definitions import QUESTION_ANSWERS_SCHEMA, QUESTIONS_SCHEMA  # noqa: E402
from utils import clean_text, make_id  # noqa: E402

REPO_ROOT = Path(r"S:\SympAkin\medical_data_repository")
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
    q_rows: list[dict[str, Any]] = []
    a_rows: list[dict[str, Any]] = []

    def add_qa(did: str, q_txt: str | None, a_txt: str | None, q_type: str, ans_type: str, q_orig: str, val: str, srid: str, body: str | None = None, opts: str | None = None) -> None:
        if not q_txt:
            return
        qid = make_id("Q", did, srid, q_txt[:80])
        q_rows.append({
            "question_id": qid,
            "question_text": q_txt,
            "original_question_text": q_txt,
            "language": "zh" if did == "cmb_clin" else "en",
            "question_type": q_type,
            "target_symptom_id": None,
            "target_evidence_type": q_type,
            "target_body_system": body,
            "answer_type": ans_type,
            "answer_options": opts,
            "question_category": did,
            "prerequisite_question_ids": None,
            "prerequisite_evidence": None,
            "clinical_context": None,
            "source_dataset_id": did,
            "source_record_id": srid,
            "question_origin": q_orig,
            "validation_status": val,
        })
        if a_txt:
            a_rows.append({
                "qa_id": make_id("QA", did, srid, qid),
                "patient_id": None,
                "encounter_id": None,
                "dialogue_id": None,
                "question_id": qid,
                "question_order": 1,
                "original_answer": a_txt,
                "normalized_answer": a_txt,
                "answer_status": "ANSWERED",
                "categorical_value": a_txt if len(a_txt) < 60 else None,
                "numerical_value": None,
                "measurement_unit": None,
                "selected_options": None,
                "response_uncertainty": "CERTAIN",
                "source_dataset_id": did,
                "source_record_id": srid,
                "annotation_method": q_orig,
            })

    # 1. MedCaseReasoning answers (questions already in qa_questions.parquet; emit matching QA answers cleanly!)
    mcr_dir = EXT_DIR / "medcasereasoning/hf_dataset/data"
    for pf in sorted(mcr_dir.glob("*.parquet")):
        df = pd.read_parquet(pf)
        for idx, r in df.iterrows():
            q_txt = clean_text(r.get("case_prompt"))
            ans_txt = clean_text(r.get("final_diagnosis"))
            if q_txt and ans_txt:
                qid = make_id("Q", "medcasereasoning", pf.name, idx)
                a_rows.append({
                    "qa_id": make_id("QA", "medcasereasoning", pf.name, idx),
                    "patient_id": None, "encounter_id": None, "dialogue_id": None,
                    "question_id": qid, "question_order": 1,
                    "original_answer": ans_txt, "normalized_answer": ans_txt,
                    "answer_status": "ANSWERED", "categorical_value": ans_txt if len(ans_txt) < 60 else None,
                    "numerical_value": None, "measurement_unit": None, "selected_options": None,
                    "response_uncertainty": "CERTAIN", "source_dataset_id": "medcasereasoning",
                    "source_record_id": f"{pf.name}_{idx}", "annotation_method": "LITERATURE_MINED",
                })

    # 2. MedXpertQA (JSONL)
    seen_mx: set[str] = set()
    for jp in sorted((EXT_DIR / "medxpertqa").rglob("*.jsonl")):
        if "mm" in str(jp).lower() and jp.name in seen_mx:
            continue
        for idx, ln in enumerate(jp.read_text(encoding="utf-8", errors="replace").splitlines()):
            if not ln.strip():
                continue
            obj = json.loads(ln)
            rid = str(obj.get("id", f"{jp.stem}_{idx}"))
            if rid in seen_mx:
                continue
            seen_mx.add(rid)
            add_qa(
                "medxpertqa",
                clean_text(obj.get("question")),
                clean_text(obj.get("label")),
                "Clinical reasoning / QA",
                "MCQA",
                "CLINICIAN_AUTHORED",
                "CLINICIAN_AUTHORED",
                rid,
                body=clean_text(obj.get("body_system")),
                opts=json.dumps(obj.get("options"), ensure_ascii=False),
            )

    # 3. MedReason (JSONL)
    mr_p = next((EXT_DIR / "medreason").rglob("ours_quality_33000.jsonl"), None)
    if mr_p:
        with mr_p.open("r", encoding="utf-8") as f:
            for idx, ln in enumerate(f):
                if not ln.strip():
                    continue
                obj = json.loads(ln)
                add_qa(
                    "medreason",
                    clean_text(obj.get("question")),
                    clean_text(obj.get("answer")),
                    "Clinical reasoning / QA",
                    "MCQA" if obj.get("options") else "TEXT",
                    "LLM_GENERATED",
                    "LLM_GENERATED_KG_PATH",
                    f"mr_{idx}",
                    opts=json.dumps(obj.get("options"), ensure_ascii=False) if obj.get("options") else None,
                )

    # 4. HealthSearchQA (CSV - consumer search queries without answers)
    hsq_p = next((EXT_DIR / "healthsearchqa").rglob("all.csv"), None)
    if hsq_p:
        df = pd.read_csv(hsq_p)
        for idx, r in df.iterrows():
            add_qa(
                "healthsearchqa",
                clean_text(r.get("question")),
                None,
                "Consumer search query",
                "TEXT",
                "REAL_ONLINE_CONSULTATION",
                "REAL_CONSUMER_SEARCH_QUERIES",
                str(r.get("id", idx)),
            )

    # 5. LiveQA Medical (XML)
    lq_p = next((EXT_DIR / "liveqa_medical").rglob("TREC-2017-LiveQA-Medical-Test.xml"), None)
    if lq_p:
        root = ET.parse(lq_p).getroot()
        for idx, nlm_q in enumerate(root.findall(".//NLM-QUESTION")):
            qid_attr = nlm_q.attrib.get("questionid", str(idx))
            qt = clean_text(nlm_q.findtext(".//Original-Question/MESSAGE")) or clean_text(nlm_q.findtext(".//MESSAGE"))
            at = clean_text(nlm_q.findtext(".//ReferenceAnswers/ReferenceAnswer/ANSWER"))
            add_qa(
                "liveqa_medical",
                qt,
                at,
                "Consumer medical QA",
                "TEXT",
                "REAL_ONLINE_CONSULTATION",
                "TREC_LIVEQA_EXPERT_ANSWERED",
                qid_attr,
            )

    # 6. GretelAI symptom_to_diagnosis (JSONL)
    for jp in sorted((EXT_DIR / "gretelai_symptom_to_diagnosis").rglob("*.jsonl")):
        for idx, ln in enumerate(jp.read_text(encoding="utf-8").splitlines()):
            if not ln.strip():
                continue
            obj = json.loads(ln)
            add_qa(
                "gretelai_symptom_to_diagnosis",
                clean_text(obj.get("input_text")),
                clean_text(obj.get("output_text")),
                "Initial complaint",
                "DISEASE_LABEL",
                "SYNTHETIC_PROBABILISTIC",
                "SYNTHETIC_GRETELAI",
                f"{jp.stem}_{idx}",
            )

    # 7. Symptom2Disease (CSV)
    s2d_p = next((EXT_DIR / "symptom2disease").rglob("Symptom2Disease.csv"), None)
    if s2d_p:
        df = pd.read_csv(s2d_p)
        for idx, r in df.iterrows():
            add_qa(
                "symptom2disease",
                clean_text(r.get("text")),
                clean_text(r.get("label")),
                "Initial complaint",
                "DISEASE_LABEL",
                "UNKNOWN",
                "UNVERIFIED_QUARANTINE",
                str(idx),
            )

    # 8. CMB-Clin (JSON)
    cmb_p = next((EXT_DIR / "cmb_clin").rglob("CMB-Clin-qa.json"), None)
    if cmb_p:
        arr = json.loads(cmb_p.read_text(encoding="utf-8"))
        for idx, item in enumerate(arr):
            desc = clean_text(item.get("description")) or ""
            for p_i, qa in enumerate(item.get("QA_pairs", [])):
                qt = clean_text(qa.get("question"))
                at = clean_text(qa.get("answer"))
                add_qa(
                    "cmb_clin",
                    f"{desc} | {qt}" if desc else qt,
                    at,
                    "Clinical case reasoning",
                    "TEXT",
                    "CLINICIAN_AUTHORED",
                    "CMB_CLIN_CHINESE",
                    f"{item.get('id', idx)}_{p_i}",
                )

    # 9. MedQA-CS (JSON)
    mcs_p = next((EXT_DIR / "medqa_cs").rglob("med-student.json"), None)
    if mcs_p:
        arr = json.loads(mcs_p.read_text(encoding="utf-8"))
        for idx, item in enumerate(arr[:20_000]):
            add_qa(
                "medqa_cs",
                clean_text(item.get("input")),
                clean_text(item.get("ground_truth_output")),
                "OSCE clinical skill evaluation",
                "TEXT",
                "SIMULATED_PATIENT",
                "MEDQA_CS_OSCE",
                str(item.get("unique_id", idx)),
                body=clean_text(item.get("section")),
            )

    write_parquet(q_rows, QUESTIONS_SCHEMA, STD_DIR / "questions/qa_supplements_questions.parquet")
    write_parquet(a_rows, QUESTION_ANSWERS_SCHEMA, STD_DIR / "answers/qa_supplements_answers.parquet")
    print(f"QA supplements complete: questions={len(q_rows)}, answers={len(a_rows)}")


if __name__ == "__main__":
    main()
