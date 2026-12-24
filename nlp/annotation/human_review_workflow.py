"""Stage 4: Local Editable Human Annotation Workflow & Adjudication Import Validator."""

from __future__ import annotations

import csv
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from nlp.annotation.annotation_validator import (
    VALID_ASSERTIONS,
    VALID_ENTITY_LABELS,
    VALID_EXPERIENCER,
    VALID_TEMPORALITY,
)

ROOT = Path(r"S:\SympAkin")


def export_review_queue_csv(jsonl_path: Path, csv_path: Path) -> int:
    """Export redacted JSONL review queue into spreadsheet-editable CSV with explicit reviewer columns."""
    rows = [json.loads(ln) for ln in jsonl_path.open(encoding="utf-8")]
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    with csv_path.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow([
            "review_id", "stratum", "text", "candidate_entities_json", "clarifications",
            "corrected_entities_json", "reviewer_id", "reviewer_disagreement", "review_status",
            "source_dataset", "license_tier", "annotation_version",
        ])
        for r in rows:
            w.writerow([
                r["review_id"], r["stratum"], r["text"],
                json.dumps(r["candidate_entities"], ensure_ascii=False),
                "; ".join(r.get("clarifications") or []),
                "", "", "FALSE", "PENDING_HUMAN_REVIEW",
                r["source_dataset"], r["license_tier"], "review_schema_1.0",
            ])
    return len(rows)


def validate_imported_human_review(csv_path: Path, evaluation_group_texts: set[str] = frozenset()) -> dict[str, Any]:
    """Validate adjudicated human review CSV strictly rejecting simulated/gold-leaked rows."""
    accepted: list[dict[str, Any]] = []
    errors: list[str] = []
    pending = 0
    disagreements = 0

    with csv_path.open("r", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            st = (row.get("review_status") or "").strip().upper()
            if st == "PENDING_HUMAN_REVIEW" or not (row.get("reviewer_id") or "").strip():
                pending += 1
                continue
            if row["text"].strip().lower() in evaluation_group_texts:
                errors.append(f"EVAL_LEAK:{row['review_id']}")
                continue
            if (row.get("reviewer_disagreement") or "").strip().upper() == "TRUE":
                disagreements += 1
                continue
            corr_raw = (row.get("corrected_entities_json") or "").strip()
            if corr_raw:
                try:
                    ents = json.loads(corr_raw)
                    for e in ents:
                        s, epos = e["start"], e["end"]
                        assert row["text"][s:epos] == e["text"]
                        assert e["label"] in VALID_ENTITY_LABELS
                        assert e.get("assertion", "PRESENT") in VALID_ASSERTIONS
                        assert e.get("temporality", "CURRENT") in VALID_TEMPORALITY
                        assert e.get("experiencer", "PATIENT") in VALID_EXPERIENCER
                except Exception as exc:
                    errors.append(f"INVALID_ADJ:{row['review_id']}:{type(exc).__name__}")
                    continue
            accepted.append({
                "review_id": row["review_id"],
                "reviewer_id": row["reviewer_id"],
                "reviewed_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "review_status": st,
            })

    return {
        "total_rows": pending + len(accepted) + disagreements + len(errors),
        "pending_human_review": pending,
        "accepted_adjudicated": len(accepted),
        "disagreements_held_out": disagreements,
        "validation_errors": errors,
    }
