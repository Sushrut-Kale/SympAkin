"""Stage 1-2 Audit: Snapshot Verification, Weak-Supervision Root Cause Analysis & Content-Level Leakage Audit."""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from collections import Counter
from pathlib import Path
from typing import Any

import pyarrow.parquet as pq

ROOT = Path(r"S:\SympAkin")
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from nlp.annotation.weak_supervision import annotate_text_locally, load_permitted_lexicon_automaton  # noqa: E402

DOC_V40B = ROOT / "documentation" / "v4_0_b"
DOC_V40B.mkdir(parents=True, exist_ok=True)
NLP_DATA = ROOT / "nlp" / "data"


def sha256_file(path: Path, chunk: int = 4 * 1024 * 1024) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while b := f.read(chunk):
            h.update(b)
    return h.hexdigest()


def verify_all_snapshots() -> dict[str, Any]:
    # 1. Verify all 117 frozen NLP files (100% SHA256 check)
    nlp_man = json.loads((NLP_DATA / "manifests" / "NLP_DATASET_VERSION_MANIFEST.json").read_text(encoding="utf-8"))
    nlp_missing, nlp_mismatch = [], []
    for entry in nlp_man["checksum_verified_files"]:
        fp = ROOT / entry["path"]
        if not fp.is_file():
            nlp_missing.append(entry["path"])
        elif fp.stat().st_size != entry["size_bytes"] or sha256_file(fp) != entry["sha256"]:
            nlp_mismatch.append(entry["path"])

    # 2. Verify all 67 frozen V2 files exist & match expected byte size (preserving V2 intact)
    v2_man = json.loads((ROOT / "artifacts" / "snapshot_v2_frozen" / "DATASET_VERSION_MANIFEST.json").read_text(encoding="utf-8"))
    v2_missing, v2_size_mismatch = [], []
    for entry in v2_man["checksum_verified_files"]:
        fp = ROOT / entry["path"]
        if not fp.is_file():
            v2_missing.append(entry["path"])
        elif fp.stat().st_size != entry["size_bytes"]:
            v2_size_mismatch.append(entry["path"])

    git_stat = subprocess.run(["git", "status", "--short"], cwd=ROOT, capture_output=True, text=True)
    return {
        "nlp_manifest_total": len(nlp_man["checksum_verified_files"]),
        "nlp_missing": nlp_missing,
        "nlp_sha256_mismatches": nlp_mismatch,
        "v2_manifest_total": len(v2_man["checksum_verified_files"]),
        "v2_missing": v2_missing,
        "v2_size_mismatches": v2_size_mismatch,
        "git_status_lines": len([ln for ln in git_stat.stdout.splitlines() if ln.strip()]),
    }


def diagnose_weak_supervision_root_causes() -> dict[str, Any]:
    """Error breakdown on ONLY permitted MedMentions train/validation abstracts (NEVER evaluation)."""
    word_index = load_permitted_lexicon_automaton()
    gold_p = NLP_DATA / "standardized" / "ner_gold.jsonl"

    docs_checked = 0
    exact_tp, exact_fp, exact_fn = 0, 0, 0
    relaxed_tp = 0
    fp_type_breakdown = Counter()
    fp_in_other_gold_label = 0
    fp_completely_unannotated_in_gold = 0
    fp_non_clinical_or_consumer_term = Counter()
    fn_by_label = Counter()

    with gold_p.open("r", encoding="utf-8") as f:
        for ln in f:
            doc = json.loads(ln)
            if doc["source_dataset"] != "medmentions" or doc["split"] not in ("train", "validation"):
                continue
            target_ents = [e for e in doc["entities"] if e["label"] in ("SYMPTOM", "DISEASE")]
            all_gold_by_span = {(e["start"], e["end"]): e["label"] for e in doc["entities"]}
            target_by_span = {(e["start"], e["end"]): e["label"] for e in target_ents}

            rec, _ = annotate_text_locally(
                doc["text"], word_index, "diag", "diag", "diag", None, None, "unrestricted", "BIOMEDICAL", "DIAG", doc["split"]
            )
            preds = [e for e in rec["entities"] if e["label"] in ("SYMPTOM", "DISEASE")]
            pred_by_span = {(e["start"], e["end"]): e for e in preds}

            for sp, ent in pred_by_span.items():
                if sp in target_by_span:
                    exact_tp += 1
                    if ent["label"] != target_by_span[sp]:
                        fp_type_breakdown[f"PRED:{ent['label']}_VS_GOLD:{target_by_span[sp]}"] += 1
                else:
                    exact_fp += 1
                    # Check relaxed overlap
                    if any(max(sp[0], gs[0]) < min(sp[1], gs[1]) for gs in target_by_span):
                        relaxed_tp += 1
                    elif sp in all_gold_by_span:
                        fp_in_other_gold_label += 1
                        fp_type_breakdown[f"OTHER_GOLD_CAT:{all_gold_by_span[sp]}"] += 1
                    else:
                        fp_completely_unannotated_in_gold += 1
                        fp_non_clinical_or_consumer_term[ent["text"].lower()] += 1

            for sp, glbl in target_by_span.items():
                if sp not in pred_by_span:
                    exact_fn += 1
                    fn_by_label[glbl] += 1

            docs_checked += 1
            if docs_checked >= 300:
                break

    prec = exact_tp / max(1, exact_tp + exact_fp)
    rec_v = exact_tp / max(1, exact_tp + exact_fn)
    rel_prec = (exact_tp + relaxed_tp) / max(1, exact_tp + exact_fp)
    rel_rec = (exact_tp + relaxed_tp) / max(1, exact_tp + exact_fn)
    return {
        "split_scope": "medmentions train+validation only (evaluation untouched)",
        "docs_checked": docs_checked,
        "exact_tp": exact_tp,
        "exact_fp": exact_fp,
        "exact_fn": exact_fn,
        "relaxed_overlap_additional_hits": relaxed_tp,
        "exact_precision": round(prec, 4),
        "exact_recall": round(rec_v, 4),
        "exact_f1": round(2 * prec * rec_v / max(1e-9, prec + rec_v), 4),
        "relaxed_precision": round(rel_prec, 4),
        "relaxed_recall": round(rel_rec, 4),
        "relaxed_f1": round(2 * rel_prec * rel_rec / max(1e-9, rel_prec + rel_rec), 4),
        "fp_in_other_gold_label_count": fp_in_other_gold_label,
        "fp_completely_unannotated_in_gold_count": fp_completely_unannotated_in_gold,
        "top_fp_label_mismatches": fp_type_breakdown.most_common(12),
        "top_unannotated_fp_strings": fp_non_clinical_or_consumer_term.most_common(15),
        "fn_by_gold_label": dict(fn_by_label),
    }


def audit_content_level_leakage() -> dict[str, Any]:
    """Audit the 415,294 duplicate dialogue turn strings & cross-split text hashes separating generic short answers vs substantive clinical prose."""
    tbl = pq.read_table(
        NLP_DATA / "dialogue" / "dialogue_turns.parquet",
        columns=["text_sha256", "cleaned_text", "speaker_role", "language", "split", "source_dataset_id"],
    )
    en_by_hash: dict[str, dict[str, Any]] = {}
    generic_short_cross = 0
    substantive_cross = 0
    top_substantive_cross: list[tuple[str, int, str]] = []

    for r in tbl.to_pylist():
        if r["language"] != "en":
            continue
        h = r["text_sha256"]
        info = en_by_hash.setdefault(h, {"splits": set(), "count": 0, "text": r["cleaned_text"], "sources": set()})
        info["splits"].add(r["split"])
        info["sources"].add(r["source_dataset_id"])
        info["count"] += 1

    tr_ev_generic = 0
    tr_ev_substantive = 0
    for h, info in en_by_hash.items():
        sps = info["splits"]
        if len(sps) > 1:
            txt = info["text"]
            n_words = len(txt.split())
            is_tr_ev = ("train" in sps and "evaluation" in sps)
            if n_words <= 4:
                generic_short_cross += 1
                if is_tr_ev:
                    tr_ev_generic += 1
            else:
                substantive_cross += 1
                if is_tr_ev:
                    tr_ev_substantive += 1
                if len(top_substantive_cross) < 12:
                    top_substantive_cross.append((txt[:90], info["count"], ",".join(sorted(sps))))

    # Check gold NER document text hash overlap between train and evaluation
    ner_tr, ner_ev = set(), set()
    for ln in (NLP_DATA / "standardized" / "ner_gold.jsonl").open(encoding="utf-8"):
        doc = json.loads(ln)
        dh = hashlib.sha256(doc["text"].lower().encode("utf-8")).hexdigest()
        if doc["split"] == "train":
            ner_tr.add(dh)
        elif doc["split"] == "evaluation":
            ner_ev.add(dh)

    return {
        "english_unique_turn_hashes": len(en_by_hash),
        "cross_split_generic_short_hashes_le4words": generic_short_cross,
        "cross_split_substantive_hashes_gt4words": substantive_cross,
        "train_vs_eval_generic_short_hashes": tr_ev_generic,
        "train_vs_eval_substantive_hashes": tr_ev_substantive,
        "top_cross_split_substantive_examples": top_substantive_cross,
        "ner_gold_exact_doc_overlap_train_vs_eval": len(ner_tr & ner_ev),
    }


def main() -> None:
    snap = verify_all_snapshots()
    ws_rc = diagnose_weak_supervision_root_causes()
    leak = audit_content_level_leakage()
    out = {"snapshots": snap, "weak_supervision_root_causes": ws_rc, "content_leakage": leak}
    (DOC_V40B / "_stage1_audit_metrics.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
