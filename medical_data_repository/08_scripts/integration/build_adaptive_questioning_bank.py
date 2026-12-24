"""Task 5: Build the dedicated patient-facing adaptive medical questioning bank."""

from __future__ import annotations

import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

REPO_ROOT = Path(r"S:\SympAkin\medical_data_repository")
INT_DIR = REPO_ROOT / "05_integrated"
OUT_DIR = INT_DIR / "adaptive_questioning_research"
SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(REPO_ROOT / "08_scripts" / "normalization"))

from utils import EntityMapper, clean_text, make_id, norm_key  # noqa: E402

ALLOWED_20_CATEGORIES = [
    "Chief complaint",
    "Symptom presence",
    "Symptom absence",
    "Symptom location",
    "Pain severity",
    "Pain characteristics",
    "Symptom duration",
    "Symptom onset",
    "Symptom progression",
    "Associated symptoms",
    "Medical history",
    "Family history",
    "Medication history",
    "Allergies",
    "Risk factors",
    "Exposure history",
    "Travel history",
    "Emergency warning signs",
    "Demographics",
    "Other clinically relevant questions",
]

BANK_SCHEMA = pa.schema(
    [
        ("question_id", pa.string()),
        ("original_question", pa.string()),
        ("normalized_question", pa.string()),
        ("language", pa.string()),
        ("question_type", pa.string()),
        ("target_clinical_evidence", pa.string()),
        ("associated_symptom_id", pa.string()),
        ("answer_type", pa.string()),
        ("permitted_answer_options", pa.string()),
        ("prerequisite_evidence", pa.string()),
        ("source_dataset", pa.string()),
        ("original_source_record", pa.string()),
        ("clinical_validation_status", pa.string()),
        ("question_origin", pa.string()),
        ("license_tier", pa.string()),
    ]
)

EXCLUDED_SCHEMA = pa.schema(
    [
        ("question_id", pa.string()),
        ("original_question", pa.string()),
        ("language", pa.string()),
        ("original_question_type", pa.string()),
        ("source_dataset", pa.string()),
        ("original_source_record", pa.string()),
        ("question_origin", pa.string()),
        ("exclusion_reason", pa.string()),
        ("license_tier", pa.string()),
    ]
)

PATIENT_FACING_QUESTION_SOURCES = {"ddxplus", "scin", "pro_ctcae", "mddial"}

EXCLUDED_REASONS = {
    "medqa": "MEDICAL_EXAM_QUESTION",
    "medmcqa": "MEDICAL_EXAM_QUESTION",
    "medxpertqa": "MEDICAL_EXAM_QUESTION",
    "medreason": "MEDICAL_EXAM_QUESTION",
    "medcasereasoning": "MEDICAL_CASE_REASONING_VIGNETTE",
    "mediq": "MEDICAL_EXAM_STIMULUS_VIGNETTE",
    "cmb_clin": "MEDICAL_CASE_REASONING_VIGNETTE",
    "open_xddx": "MEDICAL_CASE_REASONING_VIGNETTE",
    "pubmedqa": "BIOMEDICAL_LITERATURE_QA",
    "medquad": "CONSUMER_MEDICAL_INFORMATION_QUERY",
    "liveqa_medical": "CONSUMER_MEDICAL_INFORMATION_QUERY",
    "healthsearchqa": "CONSUMER_MEDICAL_INFORMATION_QUERY",
    "icliniq_10k": "CONSUMER_MEDICAL_CONSULTATION_NARRATIVE",
    "gretelai_symptom_to_diagnosis": "PATIENT_CHIEF_COMPLAINT_NARRATIVE",
    "symptom2disease": "PATIENT_CHIEF_COMPLAINT_NARRATIVE",
    "sajjadhadi_disease_diagnosis": "SYNTHETIC_CASE_NARRATIVE",
    "medqa_cs": "OSCE_CASE_SCENARIO_STEM",
}

DIALOGUE_QUESTION_SOURCES = {
    "aci_bench": ("en", "unrestricted"),
    "mts_dialog": ("en", "unrestricted"),
    "fareez_osce": ("en", "unrestricted"),
    "primock57": ("en", "research_only"),
    "meditod": ("en", "research_only"),
    "imcs_21": ("zh", "research_only"),
    "meddg": ("zh", "research_only"),
}


def classify_patient_question(q_text: str, orig_qtype: str | None = None, target_evi: str | None = None) -> str:
    low = (q_text or "").lower()
    # Explicit non-English checks (Chinese history-taking turns)
    if any(k in q_text for k in ["主诉", "哪里不舒服", "怎么不舒服", "什么不舒服", "哪里不适"]):
        return "Chief complaint"
    if any(k in q_text for k in ["多久", "几天", "多长时间", "什么时候开始", "几周", "几个月"]):
        return "Symptom duration" if ("多久" in q_text or "多长时间" in q_text or "几天" in q_text) else "Symptom onset"
    if any(k in q_text for k in ["严重", "厉害", "几分", "疼得怎么样"]):
        return "Pain severity"
    if any(k in q_text for k in ["既往史", "病史", "慢性病", "高血压", "糖尿病", "得过什么病", "以前有没有"]):
        return "Medical history"
    if any(k in q_text for k in ["家族", "遗传", "家里人", "父母"]):
        return "Family history"
    if any(k in q_text for k in ["吃过什么药", "用药", "吃药", "药物", "正在服"]):
        return "Medication history"
    if any(k in q_text for k in ["过敏"]):
        return "Allergies"
    if any(k in q_text for k in ["抽烟", "吸烟", "喝酒", "饮酒", "熬夜"]):
        return "Risk factors"
    if any(k in q_text for k in ["旅游", "去过", "出差"]):
        return "Travel history"
    if any(k in q_text for k in ["接触过", "传染", "身边有人"]):
        return "Exposure history"
    if any(k in q_text for k in ["加重", "缓解", "好转", "变化"]):
        return "Symptom progression"
    if any(k in q_text for k in ["什么部位", "哪个部位", "哪里疼", "什么位置"]):
        return "Symptom location"
    if any(k in q_text for k in ["伴随", "还有其他", "有没有其他", "还伴有"]):
        return "Associated symptoms"
    if any(k in q_text for k in ["多大", "年龄", "几岁", "性别", "男还是女"]):
        return "Demographics"

    # English rules
    if target_evi and "DURATION" in str(target_evi).upper():
        return "Symptom duration"
    if any(k in low for k in ["what brings you", "main concern", "chief complaint", "what seems to be the problem", "how can i help you today"]):
        return "Chief complaint"
    if any(k in low for k in ["allergic", "allergy", "allergies"]):
        return "Allergies"
    if any(k in low for k in ["travel", "visited another country", "outside the country", "out of the country"]):
        return "Travel history"
    if any(k in low for k in ["in contact with someone", "exposed to", "exposure", "sick contacts", "around anyone sick"]):
        return "Exposure history"
    if any(k in low for k in ["family history", "anyone in your family", "parents have", "run in your family"]):
        return "Family history"
    if any(k in low for k in ["medication", "medications", "taking any", "meds", "pills", "drugs do you take", "prescribed"]):
        return "Medication history"
    if any(k in low for k in ["smoke", "alcohol", "drink", "diet", "exercise", "occupation", "risk factor", "pregnancy", "pregnant"]):
        return "Risk factors"
    if any(k in low for k in ["age", "old are you", "gender", "biological sex", "race", "ethnicity", "pregnant"]):
        return "Demographics"
    if any(k in low for k in ["medical history", "past conditions", "ever been diagnosed", "diagnosed with", "past medical", "surgeries", "chronic"]):
        return "Medical history"
    if any(k in low for k in ["where is the pain", "where does it hurt", "feel pain somewhere", "pain radiate", "radiate to", "location", "part of your body", "affected"]):
        return "Symptom location"
    if any(k in low for k in ["how intense", "severity of", "pain scale", "on a scale", "how severe", "at its worst"]):
        return "Pain severity"
    if any(k in low for k in ["describe the pain", "feel like", "sharp", "dull", "burning", "throbbing", "aching", "characterize the pain", "quality of the pain"]):
        return "Pain characteristics"
    if any(k in low for k in ["how fast did", "suddenly", "when did", "start", "onset", "begin"]):
        return "Symptom onset"
    if any(k in low for k in ["how long", "for how many", "duration", "days have you"]):
        return "Symptom duration"
    if any(k in low for k in ["getting worse", "getting better", "often did you have", "progression", "worsened", "improved", "intermittent", "constant"]):
        return "Symptom progression"
    if any(k in low for k in ["loss of consciousness", "unable to breathe", "suicidal", "crushing chest", "emergency", "warning sign", "red flag", "fainting"]):
        return "Emergency warning signs"
    if any(k in low for k in ["other symptoms", "anything else bothering", "associated with", "along with that"]):
        return "Associated symptoms"
    if any(k in low for k in ["do you not have", "deny", "never had", "without"]):
        return "Symptom absence"
    if any(k in low for k in ["do you have", "did you have", "are you having", "experiencing", "feel ", "notice any", "have you noticed", "symptoms", "fever", "cough", "rash", "itch", "nausea"]):
        return "Symptom presence"
    if orig_qtype in ALLOWED_20_CATEGORIES:
        return orig_qtype
    return "Other clinically relevant questions"


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    mapper = EntityMapper()

    patient_rows_by_tier: dict[str, list[dict[str, Any]]] = defaultdict(list)
    excluded_rows: list[dict[str, Any]] = []
    seen_bank_keys: set[tuple[str, str]] = set()

    # 1. Process standardized questions from each license tier
    for tier in ("unrestricted", "research_only", "unverified_quarantine"):
        qf = INT_DIR / tier / "questions.parquet"
        if not qf.exists():
            continue
        df = pd.read_parquet(qf)
        for _, row in df.iterrows():
            did = str(row.get("source_dataset_id") or "")
            qtxt = clean_text(row.get("question_text"))
            if not qtxt:
                continue
            if did in PATIENT_FACING_QUESTION_SOURCES:
                cat = classify_patient_question(qtxt, clean_text(row.get("question_type")), clean_text(row.get("target_evidence_type")))
                norm_q = norm_key(qtxt) or qtxt.lower()
                if (did, norm_q) in seen_bank_keys:
                    continue
                seen_bank_keys.add((did, norm_q))
                val_st = "CLINICALLY_VALIDATED_SOURCE_AUTHORED" if did in ("ddxplus", "scin", "pro_ctcae") else "BENCHMARK_DIALOGUE_AUTHORED"
                patient_rows_by_tier[tier].append(
                    {
                        "question_id": str(row.get("question_id")),
                        "original_question": clean_text(row.get("original_question_text")) or qtxt,
                        "normalized_question": qtxt,
                        "language": clean_text(row.get("language")) or "en",
                        "question_type": cat,
                        "target_clinical_evidence": clean_text(row.get("target_evidence_type")) or "SYMPTOM_OR_HISTORY",
                        "associated_symptom_id": clean_text(row.get("target_symptom_id")),
                        "answer_type": clean_text(row.get("answer_type")) or "binary",
                        "permitted_answer_options": clean_text(row.get("answer_options")),
                        "prerequisite_evidence": clean_text(row.get("prerequisite_evidence")),
                        "source_dataset": did,
                        "original_source_record": clean_text(row.get("source_record_id")),
                        "clinical_validation_status": val_st,
                        "question_origin": "SOURCE_AUTHORED",
                        "license_tier": tier,
                    }
                )
            else:
                reason = EXCLUDED_REASONS.get(did, "NON_PATIENT_FACING_OR_UNVERIFIED")
                excluded_rows.append(
                    {
                        "question_id": str(row.get("question_id")),
                        "original_question": qtxt[:1000],
                        "language": clean_text(row.get("language")) or "en",
                        "original_question_type": clean_text(row.get("question_type")),
                        "source_dataset": did,
                        "original_source_record": clean_text(row.get("source_record_id")),
                        "question_origin": clean_text(row.get("question_origin")) or "UNKNOWN",
                        "exclusion_reason": reason,
                        "license_tier": tier,
                    }
                )

    # 2. Extract genuine clinician history-taking questions from clinical dialogue turns
    doc_roles = {"doctor", "clinician", "physician", "interviewer", "医生", "d"}
    trivial_greetings = {
        "how are you", "how are you doing", "how are you today", "can you hear me",
        "is that ok", "anything else", "thank you", "okay", "right", "got it",
        "你好", "在吗", "听得到吗",
    }
    for tier in ("unrestricted", "research_only"):
        df_path = INT_DIR / tier / "clinical_dialogues.jsonl"
        if not df_path.exists():
            continue
        with df_path.open("r", encoding="utf-8", errors="replace") as f:
            for line in f:
                if not line.strip():
                    continue
                obj = json.loads(line)
                did = obj.get("source_dataset_id")
                if did not in DIALOGUE_QUESTION_SOURCES:
                    continue
                lang, expected_tier = DIALOGUE_QUESTION_SOURCES[did]
                dlg_id = obj.get("dialogue_id", "")
                for t in obj.get("turns") or []:
                    role = str(t.get("speaker_role") or t.get("role") or "").strip().lower()
                    txt = clean_text(t.get("original_text") or t.get("text"))
                    if not txt:
                        continue
                    # Handle '[doctor] ...' prefixes in ACI-Bench
                    if role == "unknown" and txt.lower().startswith("[doctor]"):
                        txt = clean_text(txt[8:])
                        role = "doctor"
                    elif role == "turn" and txt.lower().startswith("doctor:"):
                        txt = clean_text(txt[7:])
                        role = "doctor"
                    if not txt or role not in doc_roles:
                        continue
                    if "?" not in txt and "？" not in txt:
                        continue
                    if len(txt) < 12 or len(txt) > 220:
                        continue
                    # Split multi-sentence utterance to isolate interrogative sentence
                    for sent in re.split(r"(?<=[?？])\s*", txt):
                        s = clean_text(sent)
                        if not s or ("?" not in s and "？" not in s) or len(s) < 10:
                            continue
                        snorm = norm_key(s) or s.lower()
                        if snorm in trivial_greetings or snorm in ("", "what", "why", "really"):
                            continue
                        dedup_key = (did, snorm if lang == "en" else s)
                        if dedup_key in seen_bank_keys:
                            continue
                        seen_bank_keys.add(dedup_key)
                        cat = classify_patient_question(s)
                        if cat == "Other clinically relevant questions" and lang == "en" and not any(
                            k in s.lower() for k in ["pain", "symptom", "fever", "cough", "ache", "feel", "hurt", "history", "med", "allerg", "smoke", "drink", "family", "long", "start", "worse", "better", "breathe", "dizzy", "nausea", "vomit", "rash", "swelling", "bleed"]
                        ):
                            continue
                        m_sym, _, _ = mapper.map_symptom(s, fuzzy=False)
                        patient_rows_by_tier[expected_tier].append(
                            {
                                "question_id": make_id("aqb", did, dedup_key[1]),
                                "original_question": s,
                                "normalized_question": s,
                                "language": lang,
                                "question_type": cat,
                                "target_clinical_evidence": "DIALOGUE_CLINICAL_INQUIRY",
                                "associated_symptom_id": m_sym["symptom_id"] if m_sym else None,
                                "answer_type": "free_text_or_binary",
                                "permitted_answer_options": None,
                                "prerequisite_evidence": None,
                                "source_dataset": did,
                                "original_source_record": f"{dlg_id}:turn_{t.get('turn_number', t.get('turn'))}",
                                "clinical_validation_status": "CONVERSATION_DERIVED_UNVALIDATED",
                                "question_origin": "EXTRACTED_CLINICAL_DIALOGUE_TURN",
                                "license_tier": expected_tier,
                            }
                        )

    def write_pq(rows: list[dict[str, Any]], out_p: Path, schema: pa.Schema) -> int:
        if rows:
            tbl = pa.Table.from_pylist(rows, schema=schema)
        else:
            tbl = pa.Table.from_arrays([pa.array([], type=f.type) for f in schema], schema=schema)
        pq.write_table(tbl, out_p, compression="snappy")
        return len(rows)

    unr = patient_rows_by_tier["unrestricted"]
    res = patient_rows_by_tier["research_only"]
    all_nc = unr + res

    n_unr = write_pq(unr, OUT_DIR / "patient_facing_questions_unrestricted.parquet", BANK_SCHEMA)
    n_res = write_pq(res, OUT_DIR / "patient_facing_questions_research_only.parquet", BANK_SCHEMA)
    n_all = write_pq(all_nc, OUT_DIR / "patient_facing_questions_all_research.parquet", BANK_SCHEMA)
    n_exc = write_pq(excluded_rows, OUT_DIR / "excluded_non_patient_facing_questions.parquet", EXCLUDED_SCHEMA)

    cat_counts = Counter(r["question_type"] for r in all_nc)
    src_counts = Counter(r["source_dataset"] for r in all_nc)
    ori_counts = Counter(r["question_origin"] for r in all_nc)
    val_counts = Counter(r["clinical_validation_status"] for r in all_nc)
    exc_counts = Counter(r["exclusion_reason"] for r in excluded_rows)

    summary = {
        "total_patient_facing_questions": n_all,
        "unrestricted_count": n_unr,
        "research_only_count": n_res,
        "excluded_non_patient_facing_count": n_exc,
        "by_20_clinical_categories": {c: int(cat_counts.get(c, 0)) for c in ALLOWED_20_CATEGORIES},
        "by_source_dataset": dict(src_counts),
        "by_question_origin": dict(ori_counts),
        "by_clinical_validation_status": dict(val_counts),
        "excluded_by_reason": dict(exc_counts),
    }
    (OUT_DIR / "adaptive_questioning_bank_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print("ADAPTIVE_QUESTIONING_BANK:", json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
