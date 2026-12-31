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


def compute_inter_annotator_agreement(
    annotator_a_csv: Path,
    annotator_b_csv: Path,
) -> dict[str, Any]:
    """Compute span F1 agreement and assertion Cohen's kappa across two blinded human annotators offline."""
    def _load(p: Path) -> dict[str, dict[str, Any]]:
        out: dict[str, dict[str, Any]] = {}
        with p.open("r", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                st = (row.get("review_status") or "").strip().upper()
                rid = str(row.get("review_id") or "").strip()
                if not rid or st == "PENDING_HUMAN_REVIEW" or not (row.get("reviewer_id") or "").strip():
                    continue
                raw = (row.get("corrected_entities_json") or "").strip() or (row.get("candidate_entities_json") or "[]")
                ents = json.loads(raw)
                out[rid] = {"ents": ents, "reviewer_id": row["reviewer_id"]}
        return out

    a_map = _load(annotator_a_csv)
    b_map = _load(annotator_b_csv)
    shared = sorted(set(a_map) & set(b_map))
    if not shared:
        return {"shared_reviewed_items": 0, "status": "INSUFFICIENT_ANNOTATIONS", "span_f1": None, "assertion_cohens_kappa": None}

    tp = fp = fn = 0
    ass_a: list[str] = []
    ass_b: list[str] = []
    for rid in shared:
        ea = {(e["start"], e["end"], e.get("label") or e.get("entity_type")): e.get("assertion", "PRESENT") for e in a_map[rid]["ents"]}
        eb = {(e["start"], e["end"], e.get("label") or e.get("entity_type")): e.get("assertion", "PRESENT") for e in b_map[rid]["ents"]}
        tp += len(set(ea) & set(eb))
        fp += len(set(ea) - set(eb))
        fn += len(set(eb) - set(ea))
        for k in set(ea) & set(eb):
            ass_a.append(ea[k])
            ass_b.append(eb[k])

    span_f1 = round((2 * tp) / max(1, 2 * tp + fp + fn), 4)
    kappa = None
    if ass_a:
        labels = sorted(set(ass_a) | set(ass_b))
        n = len(ass_a)
        po = sum(1 for x, y in zip(ass_a, ass_b) if x == y) / n
        pe = sum((ass_a.count(lb) / n) * (ass_b.count(lb) / n) for lb in labels)
        kappa = round((po - pe) / max(1e-9, 1.0 - pe), 4) if pe < 1.0 else 1.0

    return {
        "shared_reviewed_items": len(shared),
        "status": "COMPUTED",
        "span_f1": span_f1,
        "matched_spans_for_assertion": len(ass_a),
        "assertion_cohens_kappa": kappa,
    }


def export_double_blind_review_package(
    queue_csv: Path,
    out_dir: Path,
) -> dict[str, Any]:
    """Generate offline double-blind Reviewer A / Reviewer B templates without model suggestions leaking bias."""
    out_dir.mkdir(parents=True, exist_ok=True)
    rows = list(csv.DictReader(queue_csv.open("r", encoding="utf-8")))
    for reviewer_tag in ("reviewer_a", "reviewer_b"):
        dst = out_dir / f"blind_sheet_{reviewer_tag}.csv"
        with dst.open("w", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow([
                "review_id", "stratum", "text", "corrected_entities_json",
                "reviewer_id", "reviewer_disagreement", "review_status",
                "source_dataset", "license_tier", "annotation_version",
            ])
            for r in rows:
                w.writerow([
                    r["review_id"], r["stratum"], r["text"], "",
                    "", "FALSE", "PENDING_HUMAN_REVIEW",
                    r["source_dataset"], r["license_tier"], "review_schema_2.0_blind",
                ])
    return {
        "total_items": len(rows),
        "reviewer_a_sheet": str(out_dir / "blind_sheet_reviewer_a.csv"),
        "reviewer_b_sheet": str(out_dir / "blind_sheet_reviewer_b.csv"),
    }
