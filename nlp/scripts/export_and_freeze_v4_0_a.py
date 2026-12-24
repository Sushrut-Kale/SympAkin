"""Stage 12, 13 & 14: Export License-Separated Task Splits & Freeze SYMPAKIN_NLP_DATA_V4_0_A."""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pyarrow as pa
import pyarrow.parquet as pq

ROOT = Path(r"S:\SympAkin")
DATA_DIR = ROOT / "nlp" / "data"
MAN_DIR = DATA_DIR / "manifests"
STD_DIR = DATA_DIR / "standardized"
DLG_DIR = DATA_DIR / "dialogue"
SEM_DIR = DATA_DIR / "semantic_pairs"
TERM_DIR = DATA_DIR / "terminology"

SPLITS = ("train", "calibration", "validation", "evaluation")
SPLIT_TO_DIR = {
    "train": "training",
    "calibration": "calibration",
    "validation": "validation",
    "evaluation": "evaluation",
}


def sha256_file(path: Path, chunk: int = 4 * 1024 * 1024) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while b := f.read(chunk):
            h.update(b)
    return h.hexdigest()


def write_jsonl_with_meta(path: Path, rows: list[dict[str, Any]], meta: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    (path.parent / "MANIFEST.json").write_text(json.dumps({**meta, "record_count": len(rows)}, indent=2), encoding="utf-8")


def write_parquet_with_meta(path: Path, rows: list[dict[str, Any]], meta: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if rows:
        pq.write_table(pa.Table.from_pylist(rows), path, compression="snappy")
    else:
        schema = pa.schema([("record_id", pa.string()), ("empty_placeholder", pa.bool_())])
        pq.write_table(pa.Table.from_pylist([], schema=schema), path)
    (path.parent / "MANIFEST.json").write_text(json.dumps({**meta, "record_count": len(rows)}, indent=2), encoding="utf-8")


def main() -> None:
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    split_assignments: list[dict[str, Any]] = []
    export_summary: dict[str, Any] = {}

    def record_assign(task: str, rid: str, gid: str, src: str, tier: str, sp: str) -> None:
        split_assignments.append({
            "task": task,
            "record_id": rid,
            "group_id": gid,
            "source_dataset": src,
            "license_tier": tier,
            "split": sp,
        })

    # 1. Gold NER + Gold Entity Linking (MedMentions + NCBI Disease)
    ner_gold = [json.loads(ln) for ln in (STD_DIR / "ner_gold.jsonl").open(encoding="utf-8")]
    el_by_split: dict[str, list[dict[str, Any]]] = {s: [] for s in SPLITS}
    ner_by_split: dict[str, list[dict[str, Any]]] = {s: [] for s in SPLITS}
    for doc in ner_gold:
        sp = doc["split"]
        ner_by_split[sp].append(doc)
        record_assign("ner_gold", doc["record_id"], doc["patient_group_id"], doc["source_dataset"], doc["license_tier"], sp)
        for ent in doc["entities"]:
            if ent.get("canonical_id"):
                el_by_split[sp].append({
                    "record_id": f"{doc['record_id']}_{ent['entity_id']}",
                    "group_id": doc["patient_group_id"],
                    "mention_text": ent["text"],
                    "entity_label": ent["label"],
                    "canonical_id": ent["canonical_id"],
                    "context_snippet": doc["text"][max(0, ent["start"] - 40) : min(len(doc["text"]), ent["end"] + 40)],
                    "source_dataset": doc["source_dataset"],
                    "license_tier": doc["license_tier"],
                    "annotation_origin": doc["annotation_origin"],
                    "split": sp,
                })

    # 2. Weak NER (kept strictly separated from Gold)
    ner_weak = [json.loads(ln) for ln in (STD_DIR / "ner_weak.jsonl").open(encoding="utf-8")]
    weak_ner_by_split_tier: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for rec in ner_weak:
        sp = rec["split"]
        tr = rec["license_tier"]
        weak_ner_by_split_tier.setdefault((sp, tr), []).append(rec)
        record_assign("ner_weak", rec["record_id"], rec["conversation_id"] or rec["record_id"], rec["source_dataset"], tr, sp)

    for sp in SPLITS:
        sdir = SPLIT_TO_DIR[sp]
        write_jsonl_with_meta(
            DATA_DIR / sdir / "ner" / "gold_unrestricted.jsonl",
            ner_by_split[sp],
            {"task": "ner", "annotation_origin": "HUMAN_EXPERT_ANNOTATED", "license_tier": "unrestricted", "split": sp, "schema_version": "1.0.0"},
        )
        for tr in ("unrestricted", "research_only"):
            write_jsonl_with_meta(
                DATA_DIR / sdir / "ner" / f"weak_{tr}.jsonl",
                weak_ner_by_split_tier.get((sp, tr), []),
                {"task": "ner", "annotation_origin": "LOCAL_WEAK_SUPERVISION", "license_tier": tr, "split": sp, "schema_version": "1.0.0"},
            )
        write_jsonl_with_meta(
            DATA_DIR / sdir / "entity_linking" / "gold_entity_linking.jsonl",
            el_by_split[sp],
            {"task": "entity_linking", "annotation_origin": "HUMAN_EXPERT_ANNOTATED", "license_tier": "unrestricted", "split": sp, "schema_version": "1.0.0"},
        )
    export_summary["ner_gold"] = {sp: len(ner_by_split[sp]) for sp in SPLITS}
    export_summary["ner_weak"] = {sp: sum(len(weak_ner_by_split_tier.get((sp, tr), [])) for tr in ("unrestricted", "research_only")) for sp in SPLITS}
    export_summary["entity_linking"] = {sp: len(el_by_split[sp]) for sp in SPLITS}

    # 3. Semantic Matching (positive, hard_negative, negative separated by license_tier & split)
    all_sem = []
    for fn in ("positive_pairs.parquet", "hard_negative_pairs.parquet", "negative_pairs.parquet"):
        all_sem.extend(pq.read_table(SEM_DIR / fn).to_pylist())
    for sp in SPLITS:
        sdir = SPLIT_TO_DIR[sp]
        for tr in ("unrestricted", "research_only"):
            sub = [r for r in all_sem if r["split"] == sp and r["license_tier"] == tr]
            write_parquet_with_meta(
                DATA_DIR / sdir / "semantic_matching" / f"pairs_{tr}.parquet",
                sub,
                {"task": "semantic_matching", "annotation_origin": "ONTOLOGY_CADEC_CHV", "license_tier": tr, "split": sp, "schema_version": "1.0.0"},
            )
    export_summary["semantic_matching"] = {sp: sum(1 for r in all_sem if r["split"] == sp) for sp in SPLITS}

    # 4. Context tasks: negation, assertion, experiencer, temporality + isolated adversarial challenge
    ctx_recs = [json.loads(ln) for ln in (STD_DIR / "clinical_context_annotations.jsonl").open(encoding="utf-8")]
    adv_ctx = [r for r in ctx_recs if r["split"] == "evaluation_adversarial_challenge"]
    reg_ctx = [r for r in ctx_recs if r["split"] in SPLITS]
    for r in reg_ctx:
        record_assign("clinical_context", r["record_id"], r["conversation_id"] or r["record_id"], r["source_dataset"], r["license_tier"], r["split"])

    for task_name, pred in [
        ("negation", lambda r: any(e["assertion"] == "ABSENT" for e in r["entities"])),
        ("assertion", lambda r: len(r["entities"]) > 0),
        ("experiencer", lambda r: any(e["experiencer"] != "PATIENT" for e in r["entities"])),
        ("temporality", lambda r: any(e["temporality"] != "CURRENT" for e in r["entities"])),
    ]:
        t_counts = {}
        for sp in SPLITS:
            sdir = SPLIT_TO_DIR[sp]
            sub = [r for r in reg_ctx if r["split"] == sp and pred(r)]
            t_counts[sp] = len(sub)
            for tr in ("unrestricted", "research_only"):
                sub_t = [r for r in sub if r["license_tier"] == tr]
                write_jsonl_with_meta(
                    DATA_DIR / sdir / task_name / f"weak_{tr}.jsonl",
                    sub_t,
                    {"task": task_name, "annotation_origin": "LOCAL_WEAK_SUPERVISION", "license_tier": tr, "split": sp, "schema_version": "1.0.0"},
                )
        export_summary[task_name] = t_counts

    write_jsonl_with_meta(
        DATA_DIR / "evaluation" / "adversarial_challenge" / "challenge_context_units.jsonl",
        adv_ctx,
        {"task": "adversarial_challenge", "annotation_origin": "SYNTHETIC_CHALLENGE_UNIT_NOT_GOLD_TRUTH", "license_tier": "unrestricted", "split": "evaluation_adversarial_challenge", "schema_version": "1.0.0"},
    )
    export_summary["adversarial_challenge_units"] = len(adv_ctx)

    # 5. Clinical attributes
    attr_recs = [json.loads(ln) for ln in (STD_DIR / "clinical_attribute_annotations.jsonl").open(encoding="utf-8")]
    attr_reg = [r for r in attr_recs if r["split"] in SPLITS]
    for sp in SPLITS:
        sdir = SPLIT_TO_DIR[sp]
        for tr in ("unrestricted", "research_only"):
            sub = [r for r in attr_reg if r["split"] == sp and r["license_tier"] == tr]
            write_jsonl_with_meta(
                DATA_DIR / sdir / "clinical_attributes" / f"weak_{tr}.jsonl",
                sub,
                {"task": "clinical_attributes", "annotation_origin": "LOCAL_WEAK_SUPERVISION", "license_tier": tr, "split": sp, "schema_version": "1.0.0"},
            )
    export_summary["clinical_attributes"] = {sp: sum(1 for r in attr_reg if r["split"] == sp) for sp in SPLITS}

    # 6. Dialogue understanding & Question understanding (EN separated from ZH!)
    dlg_ctx = [json.loads(ln) for ln in (DLG_DIR / "context_examples.jsonl").open(encoding="utf-8")]
    ans_und = [json.loads(ln) for ln in (DLG_DIR / "answer_understanding_examples.jsonl").open(encoding="utf-8")]
    for r in dlg_ctx + ans_und:
        record_assign("dialogue_understanding", r["record_id"], r["dialogue_id"], r["source_dataset"], r["license_tier"], r["split"])

    for sp in SPLITS:
        sdir = SPLIT_TO_DIR[sp]
        for tr in ("unrestricted", "research_only"):
            sub_d = [r for r in dlg_ctx if r["split"] == sp and r["license_tier"] == tr]
            sub_a = [r for r in ans_und if r["split"] == sp and r["license_tier"] == tr]
            write_jsonl_with_meta(
                DATA_DIR / sdir / "dialogue_understanding" / f"context_{tr}.jsonl",
                sub_d,
                {"task": "dialogue_understanding", "annotation_origin": "SPEAKER_ROLE_TURN_CONTEXT", "license_tier": tr, "split": sp, "schema_version": "1.0.0"},
            )
            write_jsonl_with_meta(
                DATA_DIR / sdir / "dialogue_understanding" / f"answers_{tr}.jsonl",
                sub_a,
                {"task": "dialogue_understanding", "annotation_origin": "LOCAL_WEAK_SUPERVISION", "license_tier": tr, "split": sp, "schema_version": "1.0.0"},
            )
    export_summary["dialogue_understanding"] = {sp: sum(1 for r in (dlg_ctx + ans_und) if r["split"] == sp) for sp in SPLITS}

    q_all = pq.read_table(STD_DIR / "patient_question_bank.parquet").to_pylist()
    q_en = [r for r in q_all if r["language"] == "en"]
    for sp in SPLITS:
        sdir = SPLIT_TO_DIR[sp]
        for tr in ("unrestricted", "research_only"):
            sub_q = [r for r in q_en if r["split"] == sp and r["license_tier"] == tr]
            write_parquet_with_meta(
                DATA_DIR / sdir / "question_understanding" / f"questions_en_{tr}.parquet",
                sub_q,
                {"task": "question_understanding", "language": "en", "annotation_origin": "SOURCE_AND_RULE_SUBTYPE", "license_tier": tr, "split": sp, "schema_version": "1.0.0"},
            )
    export_summary["question_understanding_en"] = {sp: sum(1 for r in q_en if r["split"] == sp) for sp in SPLITS}

    # Write unified split assignment table & isolation manifest
    pq.write_table(pa.Table.from_pylist(split_assignments), MAN_DIR / "NLP_SPLIT_ASSIGNMENTS.parquet", compression="snappy")

    split_manifest = {
        "snapshot_version": "SYMPAKIN_NLP_DATA_V4_0_A",
        "generated_at": now,
        "target_ratios": {"train": 0.75, "calibration": 0.05, "validation": 0.10, "evaluation": 0.10},
        "grouping_keys": ["pmid (MedMentions/NCBI)", "canonical_concept_id (semantic matching)", "patient_group_id:dialogue_id (dialogues)", "question_id (question bank)"],
        "task_split_counts": export_summary,
        "total_split_assignment_rows": len(split_assignments),
    }
    (MAN_DIR / "NLP_SPLIT_MANIFEST.json").write_text(json.dumps(split_manifest, indent=2), encoding="utf-8")

    iso_manifest = {
        "ddxplus_test_excluded_from_nlp": True,
        "ddxplus_validate_excluded_from_nlp": True,
        "unverified_quarantine_excluded_from_training": True,
        "synthetic_challenge_separated_from_gold_evaluation": True,
        "gold_human_evaluation_sources": ["medmentions (test)", "ncbi_disease (test)"],
        "english_isolated_from_chinese_training": True,
        "chinese_preserved_non_training_count": sum(1 for r in q_all if r["language"] == "zh"),
    }
    (MAN_DIR / "NLP_EVALUATION_ISOLATION.json").write_text(json.dumps(iso_manifest, indent=2), encoding="utf-8")

    # Freeze SYMPAKIN_NLP_DATA_V4_0_A with SHA256 inventory of all key files
    hash_targets = []
    hash_targets.extend(sorted((ROOT / "nlp" / "configs").glob("*")))
    hash_targets.extend(sorted(MAN_DIR.glob("*.csv")))
    hash_targets.extend(sorted(MAN_DIR.glob("*.json")))
    hash_targets.extend(sorted(MAN_DIR.glob("*.parquet")))
    hash_targets.extend(sorted(TERM_DIR.glob("*")))
    hash_targets.extend(sorted(SEM_DIR.glob("*")))
    hash_targets.extend(sorted(STD_DIR.glob("*")))
    hash_targets.extend(sorted(DLG_DIR.glob("*")))
    for sub in ("training", "calibration", "validation", "evaluation"):
        hash_targets.extend(sorted((DATA_DIR / sub).rglob("*.jsonl")))
        hash_targets.extend(sorted((DATA_DIR / sub).rglob("*.parquet")))

    checksum_rows = []
    seen_paths = set()
    for p in hash_targets:
        if not p.is_file():
            continue
        rel = str(p.relative_to(ROOT)).replace("\\", "/")
        if rel in seen_paths or rel.endswith("NLP_DATASET_VERSION_MANIFEST.json"):
            continue
        seen_paths.add(rel)
        entry: dict[str, Any] = {"path": rel, "size_bytes": p.stat().st_size, "sha256": sha256_file(p)}
        if p.suffix == ".parquet":
            entry["num_rows"] = int(pq.read_metadata(p).num_rows)
        checksum_rows.append(entry)

    freeze_manifest = {
        "snapshot_id": "SYMPAKIN_NLP_DATA_V4_0_A",
        "v2_frozen_snapshot_dependency": "V2_FROZEN_2026_12_24",
        "schema_version": "1.0.0",
        "frozen_at": now,
        "immutable": True,
        "total_frozen_files": len(checksum_rows),
        "total_size_mb": round(sum(r["size_bytes"] for r in checksum_rows) / (1024 * 1024), 2),
        "export_summary": export_summary,
        "checksum_verified_files": checksum_rows,
    }
    (MAN_DIR / "NLP_DATASET_VERSION_MANIFEST.json").write_text(json.dumps(freeze_manifest, indent=2), encoding="utf-8")
    print(f"FROZEN {freeze_manifest['snapshot_id']}: {len(checksum_rows)} files, {freeze_manifest['total_size_mb']} MB cleanly hashed.")


if __name__ == "__main__":
    main()
