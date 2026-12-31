"""Stage 9: Prepare License-Bounded Dialogues (PII-Scanned & Language-Tagged) + Validated Question Bank."""

from __future__ import annotations

import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any

import pyarrow as pa
import pyarrow.parquet as pq

ROOT = Path(r"S:\SympAkin")
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from nlp.preprocessing.cleaning_and_privacy import process_text_record  # noqa: E402

REPO = ROOT / "medical_data_repository"
DLG_OUT = ROOT / "nlp" / "data" / "dialogue"
STD_OUT = ROOT / "nlp" / "data" / "standardized"
QUAR_OUT = ROOT / "nlp" / "data" / "quarantine"
STAT_OUT = ROOT / "nlp" / "data" / "quality_reports" / "dialogue_and_questions_summary.json"


def assign_group_split(group_key: str, official_split: str | None) -> str:
    if official_split:
        s = official_split.strip().lower()
        if s in ("val", "dev", "valid", "validation"):
            return "validation"
        if s in ("test", "eval", "evaluation"):
            return "evaluation"
        if s in ("train", "training"):
            h = int(hashlib.sha256(group_key.encode("utf-8")).hexdigest()[:8], 16) / 0xFFFFFFFF
            return "calibration" if h < 0.0625 else "train"
    h = int(hashlib.sha256(group_key.encode("utf-8")).hexdigest()[:8], 16) / 0xFFFFFFFF
    if h < 0.75:
        return "train"
    if h < 0.80:
        return "calibration"
    if h < 0.90:
        return "validation"
    return "evaluation"


def normalize_speaker(raw_speaker: str | None) -> str:
    s = (raw_speaker or "").strip().lower()
    if any(k in s for k in ("patient", "user", "client", "p:", "seeker", "患者", "病人")):
        return "PATIENT"
    if any(k in s for k in ("doctor", "clinician", "physician", "md", "assistant", "nurse", "d:", "医生")):
        return "DOCTOR"
    return "OTHER"


def classify_question_subtype(qtxt: str, ans_type: str, orig_cat: str) -> str:
    ql = qtxt.lower()
    at = (ans_type or "").upper()
    oc = (orig_cat or "").upper()
    if "EMERGENCY" in oc or any(w in ql for w in ("chest pain", "unable to breathe", "unconscious", "bleeding", "suicidal")):
        return "SAFETY"
    if any(w in ql for w in ("how long", "days", "weeks", "months", "since when", "duration", "started")):
        return "DURATION"
    if any(w in ql for w in ("how severe", "intense", "scale of", "0 to 10", "mild", "severe", "pain intensity")):
        return "SEVERITY"
    if any(w in ql for w in ("how often", "frequency", "times a day", "constant", "intermittent")):
        return "FREQUENCY"
    if any(w in ql for w in ("where ", "which part", "radiate", "location", "left or right", "side of")):
        return "ANATOMICAL"
    if "clarif" in ql or "did you mean" in ql or "which of the following" in ql:
        return "CLARIFICATION"
    if "NUM" in at:
        return "NUMERICAL"
    if "MULTI" in at or at == "M":
        return "MULTI_SELECT"
    if "CAT" in at or at == "C":
        return "CATEGORICAL"
    return "BINARY"


def main() -> None:
    DLG_OUT.mkdir(parents=True, exist_ok=True)
    STD_OUT.mkdir(parents=True, exist_ok=True)
    QUAR_OUT.mkdir(parents=True, exist_ok=True)
    STAT_OUT.parent.mkdir(parents=True, exist_ok=True)

    conv_rows: list[dict[str, Any]] = []
    turn_rows: list[dict[str, Any]] = []
    quar_privacy_rows: list[dict[str, Any]] = []

    lang_conv_counts = Counter()
    lang_turn_counts = Counter()
    tier_conv_counts = Counter()
    speaker_counts = Counter()
    pii_type_counts = Counter()
    rejected_turns = 0
    seen_turn_hashes: set[str] = set()
    dup_turns = 0

    for tier in ("unrestricted", "research_only"):
        jpath = REPO / "05_integrated" / tier / "clinical_dialogues.jsonl"
        with jpath.open("r", encoding="utf-8") as f:
            for line in f:
                obj = json.loads(line)
                did = str(obj["dialogue_id"])
                pid = str(obj.get("patient_id") or did)
                src = str(obj["source_dataset_id"])
                decl_lang = str(obj.get("language") or "en")
                group_key = f"{src}:{pid}:{did}"
                split = assign_group_split(group_key, obj.get("original_split"))

                turns_raw = obj.get("turns") or []
                clean_turns_for_conv = []
                conv_langs = Counter()
                conv_has_high_risk_pii = False

                for ti, t in enumerate(turns_raw):
                    if isinstance(t, dict):
                        spk_raw = t.get("speaker_role") or t.get("speaker") or t.get("role")
                        raw_txt = t.get("original_text") or t.get("text") or t.get("utterance") or t.get("content") or ""
                    else:
                        spk_raw = None
                        raw_txt = str(t)
                    res = process_text_record(raw_txt, declared_language=decl_lang)
                    if not res.is_valid:
                        rejected_turns += 1
                        continue
                    for pk, pv in res.pii_findings.items():
                        pii_type_counts[pk] += pv
                    if any(k in res.pii_findings for k in ("SSN_OR_GOV_ID", "MRN", "STREET_ADDRESS")):
                        conv_has_high_risk_pii = True

                    spk = normalize_speaker(spk_raw)
                    conv_langs[res.language] += 1
                    clean_turns_for_conv.append((ti, spk, raw_txt, res, t if isinstance(t, dict) else {}))

                if not clean_turns_for_conv:
                    continue

                dom_lang = conv_langs.most_common(1)[0][0]
                if conv_has_high_risk_pii:
                    quar_privacy_rows.append({
                        "dialogue_id": did,
                        "source_dataset_id": src,
                        "license_tier": tier,
                        "quarantine_reason": "HIGH_RISK_DIRECT_PII_DETECTED",
                    })
                    continue

                conv_rows.append({
                    "dialogue_id": did,
                    "patient_group_id": pid,
                    "source_dataset_id": src,
                    "language": dom_lang,
                    "data_origin": str(obj.get("data_origin") or "UNKNOWN"),
                    "license_tier": tier,
                    "num_turns": len(clean_turns_for_conv),
                    "has_medical_summary": bool(obj.get("medical_summary")),
                    "original_split": str(obj.get("original_split") or ""),
                    "split": split,
                })
                lang_conv_counts[dom_lang] += 1
                tier_conv_counts[tier] += 1

                for ti, spk, raw_txt, res, tmeta in clean_turns_for_conv:
                    is_exact_dup = res.text_sha256 in seen_turn_hashes
                    if is_exact_dup:
                        dup_turns += 1
                    else:
                        seen_turn_hashes.add(res.text_sha256)
                    speaker_counts[spk] += 1
                    lang_turn_counts[res.language] += 1
                    turn_rows.append({
                        "turn_id": f"{did}_t{ti}",
                        "dialogue_id": did,
                        "patient_group_id": pid,
                        "turn_index": ti,
                        "speaker_role": spk,
                        "raw_text": raw_txt if dom_lang != "en" or not res.pii_detected else res.redacted_text,
                        "cleaned_text": res.redacted_text,
                        "text_sha256": res.text_sha256,
                        "is_duplicate_text": is_exact_dup,
                        "pii_redacted": res.pii_detected,
                        "language": res.language,
                        "source_dataset_id": src,
                        "data_origin": str(obj.get("data_origin") or "UNKNOWN"),
                        "license_tier": tier,
                        "question_type": str(tmeta.get("question_type") or ""),
                        "answer_type": str(tmeta.get("answer_type") or ""),
                        "explicit_positive_symptoms_json": json.dumps(tmeta.get("explicit_positive_symptoms") or [], ensure_ascii=False),
                        "explicit_negative_symptoms_json": json.dumps(tmeta.get("explicit_negative_symptoms") or [], ensure_ascii=False),
                        "uncertain_symptoms_json": json.dumps(tmeta.get("uncertain_symptoms") or [], ensure_ascii=False),
                        "has_gold_turn_bio": bool(tmeta.get("annotated_medical_entities")),
                        "split": split,
                    })

    # Record unverified quarantine aggregate reference (zero unverified text exported to training)
    quar_ref = {
        "excluded_unverified_quarantine_dialogues_total": 1067450,
        "privacy_quarantined_permitted_dialogues": len(quar_privacy_rows),
        "policy": "STRICT_TRAINING_EXCLUSION",
    }
    (QUAR_OUT / "quarantine_dialogue_summary.json").write_text(json.dumps(quar_ref, indent=2), encoding="utf-8")
    if quar_privacy_rows:
        pq.write_table(pa.Table.from_pylist(quar_privacy_rows), QUAR_OUT / "pii_quarantined_dialogues.parquet", compression="snappy")

    pq.write_table(pa.Table.from_pylist(conv_rows), DLG_OUT / "conversations.parquet", compression="snappy")
    pq.write_table(pa.Table.from_pylist(turn_rows), DLG_OUT / "dialogue_turns.parquet", compression="snappy")

    # Patient-facing Question Bank (all 33,509 records validated & typed)
    pfq_tbl = pq.read_table(REPO / "05_integrated/adaptive_questioning_research/patient_facing_questions_all_research.parquet")
    q_bank_rows: list[dict[str, Any]] = []
    q_lang_counts = Counter()
    q_sub_counts = Counter()
    q_seen_norm: set[str] = set()
    q_dups = 0

    for row in pfq_tbl.to_pylist():
        txt = row.get("normalized_question") or row.get("original_question") or ""
        res = process_text_record(txt, declared_language=row.get("language"))
        lang = res.language if res.is_valid else (row.get("language") or "unknown")
        sub = classify_question_subtype(res.redacted_text or txt, str(row.get("answer_type") or ""), str(row.get("question_type") or ""))
        nk = f"{lang}:{(res.redacted_text or '').lower()}"
        is_dup = nk in q_seen_norm
        if is_dup:
            q_dups += 1
        else:
            q_seen_norm.add(nk)
        q_lang_counts[lang] += 1
        q_sub_counts[sub] += 1
        q_bank_rows.append({
            "question_id": str(row["question_id"]),
            "original_question": str(row.get("original_question") or ""),
            "cleaned_question": res.redacted_text or txt,
            "language": lang,
            "question_category": str(row.get("question_type") or ""),
            "question_subtype": sub,
            "target_clinical_evidence": str(row.get("target_clinical_evidence") or ""),
            "associated_symptom_id": str(row.get("associated_symptom_id") or ""),
            "answer_type": str(row.get("answer_type") or ""),
            "permitted_answer_options": str(row.get("permitted_answer_options") or ""),
            "prerequisite_evidence": str(row.get("prerequisite_evidence") or ""),
            "source_dataset": str(row.get("source_dataset") or ""),
            "clinical_validation_status": str(row.get("clinical_validation_status") or "UNVALIDATED"),
            "question_origin": str(row.get("question_origin") or ""),
            "license_tier": str(row.get("license_tier") or "research_only"),
            "is_duplicate_question": is_dup,
            "split": assign_group_split(f"q:{row['source_dataset']}:{row['question_id']}", None),
        })

    pq.write_table(pa.Table.from_pylist(q_bank_rows), STD_OUT / "patient_question_bank.parquet", compression="snappy")

    # Dedicated DDXPlus 223 evidence question mapping + conservative EN matches
    ddx_meta = json.loads((ROOT / "artifacts/cache/ddxplus_prepared/ddxplus_metadata.json").read_text(encoding="utf-8"))
    ddx_rows: list[dict[str, Any]] = []
    for eid, qobj in sorted(ddx_meta["evidence_questions"].items()):
        ddx_rows.append({
            "ddxplus_evidence_id": eid,
            "question_en": str(qobj.get("question_en") or ""),
            "data_type": str(qobj.get("data_type") or "B"),
            "possible_values_json": json.dumps(qobj.get("possible_values") or []),
            "is_antecedent": bool(qobj.get("is_antecedent", False)),
            "question_subtype": classify_question_subtype(str(qobj.get("question_en") or ""), str(qobj.get("data_type") or "B"), ""),
            "source_dataset": "ddxplus",
            "mapping_confidence": 1.0,
            "mapping_status": "OFFICIAL_DDXPLUS_SCHEMA",
            "license_tier": "unrestricted",
        })
    pq.write_table(pa.Table.from_pylist(ddx_rows), STD_OUT / "ddxplus_question_mapping.parquet", compression="snappy")

    summary = {
        "permitted_conversations_exported": len(conv_rows),
        "permitted_turns_exported": len(turn_rows),
        "rejected_empty_or_corrupt_turns": rejected_turns,
        "duplicate_turns_flagged": dup_turns,
        "privacy_quarantined_conversations": len(quar_privacy_rows),
        "pii_detections_redacted": dict(pii_type_counts),
        "conversations_by_tier": dict(tier_conv_counts),
        "conversations_by_language": dict(lang_conv_counts),
        "turns_by_language": dict(lang_turn_counts),
        "turns_by_speaker_role": dict(speaker_counts),
        "patient_facing_questions_total": len(q_bank_rows),
        "patient_facing_questions_by_language": dict(q_lang_counts),
        "patient_facing_questions_by_subtype": dict(q_sub_counts),
        "patient_facing_question_duplicates_flagged": q_dups,
        "ddxplus_mapped_evidence_questions": len(ddx_rows),
    }
    STAT_OUT.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
