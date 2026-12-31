"""Stage 8 & 10 Execution: Weakly Annotate Dialogues/Questions, Measure Gold Agreement, Write Context & Attribute Corpora."""

from __future__ import annotations

import hashlib
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any

import pyarrow.parquet as pq

ROOT = Path(r"S:\SympAkin")
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from nlp.annotation.annotation_validator import validate_annotated_record  # noqa: E402
from nlp.annotation.labeling_functions import LF_VERSION  # noqa: E402
from nlp.annotation.weak_supervision import annotate_text_locally, load_permitted_lexicon_automaton  # noqa: E402

STD_DIR = ROOT / "nlp" / "data" / "standardized"
DLG_DIR = ROOT / "nlp" / "data" / "dialogue"
STAT_PATH = ROOT / "nlp" / "data" / "quality_reports" / "weak_supervision_summary.json"

# Clean illustrative unit-challenge corpus strictly tagged SYNTHETIC_CHALLENGE_UNIT (never gold human truth)
CLINICAL_CONTEXT_CHALLENGE_SEEDS: list[tuple[str, str]] = [
    ("I have a fever.", "POSITIVE_CURRENT"),
    ("I do not have a fever.", "DIRECT_NEGATION"),
    ("No fever or vomiting.", "COORDINATED_NEGATION"),
    ("I deny chest pain.", "DIRECT_NEGATION"),
    ("I might have a fever.", "UNCERTAIN_CURRENT"),
    ("I am not sure whether I have a fever.", "UNCERTAIN_CURRENT"),
    ("I had a fever last year.", "HISTORICAL_ASSERTION"),
    ("I had a cough, but it is gone now.", "HISTORICAL_RESOLVED_NEGATION"),
    ("I don't think the pain is severe.", "NEGATED_SEVERITY_MODIFIER"),
    ("My father has diabetes.", "FAMILY_HISTORY"),
    ("My mother has asthma, not me.", "FAMILY_HISTORY_WITH_SELF_NEGATION"),
    ("If I develop a fever, what should I do?", "HYPOTHETICAL"),
    ("I have no fever, but I do have chills.", "CONTRASTIVE_CLAUSE_NEGATION"),
    ("I cannot rule out that I don't have a fever, actually I do have shortness of breath.", "DOUBLE_NEGATION_AND_CONJUNCTION"),
    ("I have had a headache for 3 days and a cough since yesterday.", "MULTI_SYMPTOM_SEPARATE_DURATIONS"),
    ("My temperature is 102 F with severe crushing chest pain.", "MEASUREMENT_AND_SEVERITY"),
    ("Sharp right-sided chest pain worse when breathing deeply.", "LATERALITY_AND_TRIGGER"),
    ("Mild intermittent dizziness, better with rest.", "SEVERITY_FREQUENCY_RELIEF"),
    ("Sudden nausea without vomiting twice a day for 2 weeks.", "ONSET_NEGATION_FREQ_DURATION"),
    ("Earlier I said no rash, actually I do have a rash on my chest.", "PATIENT_CORRECTION"),
]


def _split_for_id(k: str) -> str:
    h = int(hashlib.sha256(k.encode("utf-8")).hexdigest()[:8], 16) / 0xFFFFFFFF
    if h < 0.75:
        return "train"
    if h < 0.80:
        return "calibration"
    if h < 0.90:
        return "validation"
    return "evaluation"


def evaluate_lf_vs_gold_sample(word_index, max_docs: int = 300) -> dict[str, Any]:
    """Compare dictionary LF spans strictly against MedMentions Gold train/val abstracts."""
    gold_p = STD_DIR / "ner_gold.jsonl"
    tp, fp, fn = 0, 0, 0
    checked = 0
    with gold_p.open("r", encoding="utf-8") as f:
        for ln in f:
            doc = json.loads(ln)
            if doc["source_dataset"] != "medmentions" or doc["split"] not in ("train", "validation"):
                continue
            gold_spans = {(e["start"], e["end"]) for e in doc["entities"] if e["label"] in ("SYMPTOM", "DISEASE")}
            rec, _ = annotate_text_locally(
                doc["text"], word_index, "probe", "probe", "probe", None, None,
                "unrestricted", "BIOMEDICAL", "LF_PROBE", doc["split"]
            )
            pred_spans = {(e["start"], e["end"]) for e in rec["entities"] if e["label"] in ("SYMPTOM", "DISEASE")}
            tp += len(gold_spans & pred_spans)
            fp += len(pred_spans - gold_spans)
            fn += len(gold_spans - pred_spans)
            checked += 1
            if checked >= max_docs:
                break
    prec = tp / max(1, tp + fp)
    rec_v = tp / max(1, tp + fn)
    f1 = 2 * prec * rec_v / max(1e-9, prec + rec_v) if (prec + rec_v) > 0 else 0.0
    return {
        "docs_checked": checked,
        "exact_span_tp": tp,
        "exact_span_fp": fp,
        "exact_span_fn": fn,
        "precision": round(prec, 4),
        "recall": round(rec_v, 4),
        "f1": round(f1, 4),
    }


def main() -> None:
    word_index = load_permitted_lexicon_automaton()
    gold_agreement = evaluate_lf_vs_gold_sample(word_index, max_docs=300)

    turns_tbl = pq.read_table(
        DLG_DIR / "dialogue_turns.parquet",
        columns=["turn_id", "dialogue_id", "patient_group_id", "turn_index", "speaker_role", "cleaned_text", "is_duplicate_text", "language", "source_dataset_id", "data_origin", "license_tier", "split"],
    )

    weak_ner_p = STD_DIR / "ner_weak.jsonl"
    ctx_p = STD_DIR / "clinical_context_annotations.jsonl"
    attr_p = STD_DIR / "clinical_attribute_annotations.jsonl"
    dlg_ctx_p = DLG_DIR / "context_examples.jsonl"
    ans_und_p = DLG_DIR / "answer_understanding_examples.jsonl"

    weak_cnt = 0
    ctx_cnt = 0
    attr_cnt = 0
    dlg_ctx_cnt = 0
    ans_und_cnt = 0
    abstentions = 0
    conflict_total = 0
    validation_errors = 0

    label_dist = Counter()
    assertion_dist = Counter()
    temporality_dist = Counter()
    experiencer_dist = Counter()
    attr_dist = Counter()
    split_dist = Counter()

    # Track per-dialogue previous turns strictly WITHOUT exposing future turns
    prev_doctor_q_by_dlg: dict[str, dict[str, Any]] = {}
    conv_history_by_dlg: dict[str, list[dict[str, Any]]] = {}

    # Stream turns ordered by conversation + turn_index
    rows_all = turns_tbl.to_pylist()
    en_turns = [r for r in rows_all if r["language"] == "en"]
    en_turns.sort(key=lambda r: (r["dialogue_id"], int(r["turn_index"])))

    with weak_ner_p.open("w", encoding="utf-8") as f_ner, \
         ctx_p.open("w", encoding="utf-8") as f_ctx, \
         attr_p.open("w", encoding="utf-8") as f_attr, \
         dlg_ctx_p.open("w", encoding="utf-8") as f_dctx, \
         ans_und_p.open("w", encoding="utf-8") as f_ans:

        for r in en_turns:
            did = str(r["dialogue_id"])
            spk = str(r["speaker_role"])
            txt = str(r["cleaned_text"])
            ti = int(r["turn_index"])
            split = str(r["split"])
            hist = conv_history_by_dlg.setdefault(did, [])

            if spk == "DOCTOR":
                prev_doctor_q_by_dlg[did] = {"turn_index": ti, "doctor_question": txt}
                hist.append({"speaker_role": "DOCTOR", "turn_index": ti, "text": txt})
                continue

            if spk == "PATIENT":
                # Build conversation context record strictly up to current turn (ZERO future turns)
                if ti == 0 or (len(hist) > 0 and dlg_ctx_cnt < 12000):
                    if ti == 0 or hist[-1]["speaker_role"] == "DOCTOR":
                        dctx = {
                            "record_id": f"dlgctx_{r['turn_id']}",
                            "dialogue_id": did,
                            "patient_group_id": r["patient_group_id"],
                            "turn_index": ti,
                            "prior_turns_only": hist[-4:],  # strictly past context only
                            "current_patient_utterance": txt,
                            "utterance_role": "INITIAL_COMPLAINT" if ti == 0 else "RESPONSE_TO_QUESTION",
                            "source_dataset": r["source_dataset_id"],
                            "license_tier": r["license_tier"],
                            "language": "en",
                            "split": split,
                        }
                        f_dctx.write(json.dumps(dctx, ensure_ascii=False) + "\n")
                        dlg_ctx_cnt += 1

                # Pair doctor question -> patient answer for answer understanding
                prev_doc = prev_doctor_q_by_dlg.get(did)
                if prev_doc and ans_und_cnt < 15000 and not r["is_duplicate_text"]:
                    txt_l = txt.lower()
                    ans_cat = "UNCERTAIN" if any(w in txt_l for w in ("not sure", "maybe", "might")) else (
                        "NEGATIVE_ANSWER" if any(w in txt_l for w in ("no ", "nope", "not ", "never", "denies")) else "POSITIVE_OR_INFORMATIVE"
                    )
                    ans_rec = {
                        "record_id": f"ansund_{r['turn_id']}",
                        "dialogue_id": did,
                        "patient_group_id": r["patient_group_id"],
                        "doctor_question": prev_doc["doctor_question"],
                        "patient_response": txt,
                        "inferred_answer_category": ans_cat,
                        "annotation_origin": f"LOCAL_WEAK_SUPERVISION_{LF_VERSION}",
                        "source_dataset": r["source_dataset_id"],
                        "license_tier": r["license_tier"],
                        "language": "en",
                        "split": split,
                    }
                    f_ans.write(json.dumps(ans_rec, ensure_ascii=False) + "\n")
                    ans_und_cnt += 1

                hist.append({"speaker_role": "PATIENT", "turn_index": ti, "text": txt})

                # Weakly annotate unique patient utterances (cap at 35,000 turns for compact fast V4.0-A artifact)
                if r["is_duplicate_text"] or weak_cnt >= 35000:
                    continue

                rec, st = annotate_text_locally(
                    text=txt,
                    word_index=word_index,
                    record_id=f"weak_{r['turn_id']}",
                    source_dataset=str(r["source_dataset_id"]),
                    source_record_id=str(r["turn_id"]),
                    conversation_id=did,
                    patient_group_id=str(r["patient_group_id"]),
                    license_tier=str(r["license_tier"]),
                    data_origin=str(r["data_origin"]),
                    annotation_origin=f"LOCAL_WEAK_SUPERVISION_{LF_VERSION}",
                    split=split,
                )
                errs = validate_annotated_record(rec)
                if errs:
                    validation_errors += len(errs)
                    continue

                conflict_total += st["conflicts"]
                if st["n_entities"] == 0:
                    abstentions += 1
                    continue

                for ent in rec["entities"]:
                    label_dist[ent["label"]] += 1
                    assertion_dist[ent["assertion"]] += 1
                    temporality_dist[ent["temporality"]] += 1
                    experiencer_dist[ent["experiencer"]] += 1
                for attr in rec["attributes"]:
                    attr_dist[attr["label"]] += 1
                split_dist[split] += 1

                f_ner.write(json.dumps({k: v for k, v in rec.items() if k not in ("attributes", "relations", "context_cues")}, ensure_ascii=False) + "\n")
                weak_cnt += 1

                if any(ent["assertion"] != "PRESENT" or ent["temporality"] != "CURRENT" or ent["experiencer"] != "PATIENT" for ent in rec["entities"]):
                    f_ctx.write(json.dumps(rec, ensure_ascii=False) + "\n")
                    ctx_cnt += 1
                if rec["attributes"]:
                    f_attr.write(json.dumps(rec, ensure_ascii=False) + "\n")
                    attr_cnt += 1

        # Add the 20 explicit clinical challenge cases tagged cleanly as SYNTHETIC_CHALLENGE_UNIT
        for i, (ctxt, tag) in enumerate(CLINICAL_CONTEXT_CHALLENGE_SEEDS, start=1):
            sp = _split_for_id(f"challenge:{i}")
            rec, _ = annotate_text_locally(
                text=ctxt,
                word_index=word_index,
                record_id=f"challenge_{i}",
                source_dataset="sympakin_synthetic_challenge",
                source_record_id=f"seed_{i}",
                conversation_id=None,
                patient_group_id=f"challenge_{i}",
                license_tier="unrestricted",
                data_origin="SYNTHETIC_CHALLENGE_SEED",
                annotation_origin="SYNTHETIC_CHALLENGE_UNIT_NOT_GOLD_TRUTH",
                split="evaluation_adversarial_challenge",
            )
            rec["challenge_category"] = tag
            errs = validate_annotated_record(rec)
            if not errs:
                f_ctx.write(json.dumps(rec, ensure_ascii=False) + "\n")
                ctx_cnt += 1
                for ent in rec["entities"]:
                    assertion_dist[ent["assertion"]] += 1
                    temporality_dist[ent["temporality"]] += 1
                    experiencer_dist[ent["experiencer"]] += 1
                if rec["attributes"]:
                    f_attr.write(json.dumps(rec, ensure_ascii=False) + "\n")
                    attr_cnt += 1
                    for attr in rec["attributes"]:
                        attr_dist[attr["label"]] += 1

    summary = {
        "lf_version": LF_VERSION,
        "lf_vs_medmentions_gold_sample": gold_agreement,
        "ner_weak_records": weak_cnt,
        "lf_abstention_zero_entity_patient_turns": abstentions,
        "lf_negation_uncertainty_conflicts": conflict_total,
        "schema_validation_errors": validation_errors,
        "clinical_context_records": ctx_cnt,
        "clinical_attribute_records": attr_cnt,
        "dialogue_context_records": dlg_ctx_cnt,
        "answer_understanding_records": ans_und_cnt,
        "weak_entity_label_counts": dict(label_dist),
        "assertion_counts": dict(assertion_dist),
        "temporality_counts": dict(temporality_dist),
        "experiencer_counts": dict(experiencer_dist),
        "attribute_counts": dict(attr_dist),
        "weak_ner_splits": dict(split_dist),
    }
    STAT_PATH.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
