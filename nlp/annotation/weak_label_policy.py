"""Stage 4: Weak-Label Training Quality Policy & Filtered Experimental Slice Builder."""

from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(r"S:\SympAkin")
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from nlp.annotation.human_review_workflow import export_review_queue_csv  # noqa: E402
from nlp.entity_recognition.trie_matcher import NOISE_BLOCKLIST  # noqa: E402

NLP_DATA = ROOT / "nlp" / "data"


def apply_weak_label_policy() -> dict[str, Any]:
    """Filter V4.0-A ner_weak.jsonl cleanly into high-precision train-only experimental weak records."""
    # Never admit validation/evaluation weak records or CHV generic single-word nouns!
    raw_weak_p = NLP_DATA / "standardized" / "ner_weak.jsonl"
    out_filtered_p = NLP_DATA / "standardized" / "ner_weak_filtered_train_v4_0_c.jsonl"

    total_weak = 0
    rejected_split = 0
    rejected_noisy_span = 0
    accepted = 0
    reason_counts = Counter()

    with out_filtered_p.open("w", encoding="utf-8") as out_f:
        for ln in raw_weak_p.open(encoding="utf-8"):
            rec = json.loads(ln)
            total_weak += 1
            if rec.get("split") != "train":
                rejected_split += 1
                reason_counts["NON_TRAIN_SPLIT_EXCLUDED"] += 1
                continue
            clean_ents = []
            for ent in rec.get("entities") or []:
                et = ent["text"].strip().lower()
                # Reject generic noise nouns, short 3-char ambiguous tokens, or noisy non-symptom words
                if len(et) < 4 or et in NOISE_BLOCKLIST or not any(ch.isalpha() for ch in et):
                    rejected_noisy_span += 1
                    reason_counts["NOISE_OR_SHORT_SPAN_REJECTED"] += 1
                    continue
                if ent.get("assertion") == "UNCERTAIN":
                    reason_counts["UNCERTAIN_ENTITY_DROPPED_FROM_NER_WEAK"] += 1
                    continue
                clean_ents.append(ent)
            if not clean_ents:
                reason_counts["EMPTY_AFTER_FILTER"] += 1
                continue
            accepted += 1
            rec_out = {
                **rec,
                "entities": clean_ents,
                "weak_weight": 0.35,  # Downweighted relative to 1.0 human gold!
                "weak_policy_version": "4.0.0-c",
            }
            out_f.write(json.dumps(rec_out, ensure_ascii=False) + "\n")

    # Also export human review queue CSV cleanly
    rq_jsonl = NLP_DATA / "annotations" / "human_review_queue_v4_0_b.jsonl"
    rq_csv = NLP_DATA / "annotations" / "human_review_queue_v4_0_b.csv"
    n_rq = export_review_queue_csv(rq_jsonl, rq_csv)

    return {
        "original_weak_records": total_weak,
        "accepted_high_precision_train_weak": accepted,
        "rejected_weak_records": total_weak - accepted,
        "rejected_by_reason": dict(reason_counts),
        "human_review_csv_exported_rows": n_rq,
        "validation_preview_preserved_readonly": "nlp/data/annotations/v4_0_b_improved_weak_validation.jsonl",
        "filtered_train_weak_path": str(out_filtered_p.relative_to(ROOT)).replace("\\", "/"),
    }


if __name__ == "__main__":
    print(json.dumps(apply_weak_label_policy(), indent=2))
