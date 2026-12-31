"""Stage 13: Subword-Aligned Chunked Medical NER Dataset with Offset Restoration & Overlap Guard."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

ENTITY_LABELS = (
    "SYMPTOM",
    "CLINICAL_SIGN",
    "DISEASE",
    "MEDICATION",
    "ANATOMY",
    "CLINICAL_MEASUREMENT",
    "MEDICAL_PROCEDURE",
)

BIO_TAGS = ["O"] + [f"{p}-{lbl}" for lbl in ENTITY_LABELS for p in ("B", "I")]
TAG_TO_ID = {t: i for i, t in enumerate(BIO_TAGS)}
ID_TO_TAG = {i: t for i, t in enumerate(BIO_TAGS)}


def align_char_spans_to_subwords(
    offset_mapping: list[tuple[int, int]],
    entities: list[dict[str, Any]],
) -> list[int]:
    """Assign BIO tag IDs to subword tokens strictly using character offsets (-100 for special tokens)."""
    labels = [-100 if (s == 0 and e == 0) else 0 for s, e in offset_mapping]
    # Primary longest-first non-overlapping projection; record nested entities count cleanly
    sorted_ents = sorted(
        [e for e in entities if e["label"] in ENTITY_LABELS],
        key=lambda x: (-(x["end"] - x["start"]), x["start"]),
    )
    occupied = [False] * len(offset_mapping)
    nested_dropped = 0

    for ent in sorted_ents:
        es, ee, elbl = int(ent["start"]), int(ent["end"]), ent["label"]
        t_idxs = [i for i, (ts, te) in enumerate(offset_mapping) if te > ts and max(ts, es) < min(te, ee)]
        if not t_idxs:
            continue
        if any(occupied[i] for i in t_idxs):
            nested_dropped += 1
            continue
        for k, ti in enumerate(t_idxs):
            occupied[ti] = True
            labels[ti] = TAG_TO_ID[f"B-{elbl}" if k == 0 else f"I-{elbl}"]
    return labels


def prepare_ner_chunks(
    jsonl_paths: list[tuple[Path, float]],  # (path, sample_weight)
    tokenizer: Any,
    target_split: str,
    max_length: int = 256,
    stride: int = 64,
    limit_docs: int | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Tokenize documents with sliding windows while retaining full original doc character-offset ground truth."""
    chunks: list[dict[str, Any]] = []
    docs_truth: list[dict[str, Any]] = []

    for jpath, sample_weight in jsonl_paths:
        with jpath.open("r", encoding="utf-8") as f:
            for ln in f:
                doc = json.loads(ln)
                if doc.get("split") != target_split:
                    continue
                if limit_docs is not None and len(docs_truth) >= limit_docs:
                    break
                doc_idx = len(docs_truth)
                txt = doc["text"]
                ents = [e for e in doc.get("entities", []) if e["label"] in ENTITY_LABELS]
                docs_truth.append({
                    "doc_idx": doc_idx,
                    "record_id": doc["record_id"],
                    "source_dataset": doc["source_dataset"],
                    "text": txt,
                    "gold_spans": [(int(e["start"]), int(e["end"]), e["label"]) for e in ents],
                })

                enc = tokenizer(
                    txt,
                    truncation=True,
                    max_length=max_length,
                    stride=stride,
                    return_overflowing_tokens=True,
                    return_offsets_mapping=True,
                    padding=False,
                )
                for win_i in range(len(enc["input_ids"])):
                    off_map = [tuple(x) for x in enc["offset_mapping"][win_i]]
                    lbl_ids = align_char_spans_to_subwords(off_map, ents)
                    chunks.append({
                        "doc_idx": doc_idx,
                        "input_ids": enc["input_ids"][win_i],
                        "attention_mask": enc["attention_mask"][win_i],
                        "labels": lbl_ids,
                        "offset_mapping": off_map,
                        "sample_weight": float(sample_weight),
                    })
    return chunks, docs_truth
