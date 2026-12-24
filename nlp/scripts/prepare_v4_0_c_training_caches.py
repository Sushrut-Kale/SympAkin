"""Repair semantic pair connected-component splits (preventing random-edge collapse)
and export WDAC-safe JSONL caches for .venv_nlp GPU training without pyarrow._parquet.
Also aligns clinical_context & clinical_attribute annotations to remediated dialogue splits.
"""
from __future__ import annotations

import hashlib
import json
import random
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

import pyarrow as pa
import pyarrow.parquet as pq

ROOT = Path("S:/SympAkin")
NLP_DATA = ROOT / "nlp" / "data"
MANIFEST_PATH = NLP_DATA / "manifests" / "NLP_CORRECTED_SPLIT_MANIFEST.json"
STATS_OUT = ROOT / "documentation" / "v4_0_c" / "_semantic_context_remediation_stats.json"


class UnionFind:
    def __init__(self) -> None:
        self.parent: dict[str, str] = {}

    def find(self, x: str) -> str:
        p = self.parent.get(x, x)
        while p != self.parent.get(p, p):
            p = self.parent.get(p, p)
        cur = x
        while cur != p:
            nxt = self.parent.get(cur, cur)
            self.parent[cur] = p
            cur = nxt
        return p

    def union(self, a: str, b: str) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.parent[rb] = ra


def assign_split_hash(key: str) -> str:
    v = int(hashlib.sha256(key.encode("utf-8")).hexdigest()[:8], 16) % 100
    if v < 78:
        return "train"
    if v < 85:
        return "calibration"
    if v < 93:
        return "validation"
    return "evaluation"


def repair_semantic_pairs() -> dict[str, Any]:
    rows: list[dict[str, Any]] = []
    for fn in ("positive_pairs.parquet", "hard_negative_pairs.parquet", "negative_pairs.parquet"):
        rows.extend(pq.read_table(NLP_DATA / "semantic_pairs" / fn).to_pylist())

    orig_tr, orig_ev = set(), set()
    for r in rows:
        ts = {r["text_a"].strip().lower(), r["text_b"].strip().lower()}
        if r["split"] == "train":
            orig_tr |= ts
        elif r["split"] == "evaluation":
            orig_ev |= ts

    # Cluster ONLY over semantically linked edges (POSITIVE_EQUIVALENT & HARD_NEGATIVE)
    uf = UnionFind()
    for i, r in enumerate(rows):
        if r["pair_type"] in ("POSITIVE_EQUIVALENT", "HARD_NEGATIVE"):
            uf.union(f"p:{i}", "t:" + r["text_a"].strip().lower())
            uf.union(f"p:{i}", "t:" + r["text_b"].strip().lower())
            if r.get("canonical_concept_id"):
                uf.union(f"p:{i}", "c:" + str(r["canonical_concept_id"]))

    comp_split: dict[str, str] = {}
    term_split: dict[str, str] = {}

    def get_term_split(term: str) -> str:
        t_key = "t:" + term.strip().lower()
        comp = uf.find(t_key)
        if comp not in comp_split:
            comp_split[comp] = assign_split_hash(comp)
        term_split[term.strip().lower()] = comp_split[comp]
        return comp_split[comp]

    # First pass: keep all POSITIVE_EQUIVALENT and HARD_NEGATIVE cleanly inside their component split
    final_rows: list[dict[str, Any]] = []
    dropped_cross_split_random = 0
    for i, r in enumerate(rows):
        ta = r["text_a"].strip().lower()
        tb = r["text_b"].strip().lower()
        sa = get_term_split(ta)
        sb = get_term_split(tb)
        if r["pair_type"] == "RANDOM_UNRELATED_NEGATIVE":
            if sa != sb:
                dropped_cross_split_random += 1
                continue
            chosen = sa
            comp = uf.find("t:" + ta) + "__" + uf.find("t:" + tb)
        else:
            assert sa == sb, f"Semantic edge bridged {sa} and {sb}"
            chosen = sa
            comp = uf.find(f"p:{i}")
        final_rows.append({
            **r,
            "corrected_split": chosen,
            "cluster_id": comp,
            "negative_origin": "ORIGINAL_INTRASPLIT" if r["label"] == 0 else "POSITIVE",
        })

    # Generate deterministic split-internal random negatives for train/calibration/validation
    # using ONLY terms & components strictly inside that same split (zero cross-split contamination!)
    rng = random.Random(42)
    existing_pairs = {(r["text_a"].strip().lower(), r["text_b"].strip().lower()) for r in final_rows}
    existing_pairs |= {(b, a) for a, b in existing_pairs}

    split_terms: dict[str, list[tuple[str, str]]] = defaultdict(list)
    seen_t: set[tuple[str, str]] = set()
    for r in final_rows:
        if r["pair_type"] == "POSITIVE_EQUIVALENT":
            sp = r["corrected_split"]
            for col in ("text_a", "text_b"):
                val = r[col].strip()
                k = (sp, val.lower())
                if k not in seen_t and val:
                    seen_t.add(k)
                    split_terms[sp].append((val, uf.find("t:" + val.lower())))

    target_neg_ratios = {"train": 14000, "calibration": 1500, "validation": 2000}
    generated_neg_counts: dict[str, int] = {}
    for sp, target_n in target_neg_ratios.items():
        cur_neg = sum(1 for r in final_rows if r["corrected_split"] == sp and r["label"] == 0)
        needed = max(0, target_n - cur_neg)
        pool = split_terms[sp]
        added = 0
        attempts = 0
        max_attempts = needed * 20 + 500
        while added < needed and attempts < max_attempts and len(pool) >= 2:
            attempts += 1
            t1, c1 = pool[rng.randrange(len(pool))]
            t2, c2 = pool[rng.randrange(len(pool))]
            if c1 == c2:
                continue
            k1, k2 = t1.lower(), t2.lower()
            if (k1, k2) in existing_pairs or k1 == k2:
                continue
            existing_pairs.add((k1, k2))
            existing_pairs.add((k2, k1))
            added += 1
            final_rows.append({
                "pair_id": f"intrasplit_neg_{sp}_{added}",
                "text_a": t1,
                "text_b": t2,
                "label": 0,
                "pair_type": "RANDOM_UNRELATED_NEGATIVE",
                "canonical_concept_id": "",
                "source_dataset": "sympakin_intrasplit_negative_v4_0_c",
                "annotation_origin": "PARTITION_ISOLATED_RANDOM_NEGATIVE",
                "license_tier": "unrestricted",
                "split": sp,
                "corrected_split": sp,
                "cluster_id": f"{c1}__{c2}",
                "negative_origin": "GENERATED_INTRASPLIT",
            })
        generated_neg_counts[sp] = added

    # Strict cross-split surface term overlap verification
    by_split_terms: dict[str, set[str]] = defaultdict(set)
    for r in final_rows:
        sp = r["corrected_split"]
        by_split_terms[sp].add(r["text_a"].strip().lower())
        by_split_terms[sp].add(r["text_b"].strip().lower())

    tr_ev_ov = len(by_split_terms["train"] & by_split_terms["evaluation"])
    cal_ev_ov = len(by_split_terms["calibration"] & by_split_terms["evaluation"])
    val_ev_ov = len(by_split_terms["validation"] & by_split_terms["evaluation"])
    tr_val_ov = len(by_split_terms["train"] & by_split_terms["validation"])

    out_pq = NLP_DATA / "semantic_pairs" / "semantic_pairs_remediated_v4_0_c.parquet"
    out_jsonl = NLP_DATA / "semantic_pairs" / "semantic_pairs_remediated_v4_0_c.jsonl"
    pq.write_table(pa.Table.from_pylist(final_rows), out_pq, compression="snappy")
    with out_jsonl.open("w", encoding="utf-8") as f:
        for r in final_rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    amb_rows = pq.read_table(NLP_DATA / "semantic_pairs" / "ambiguous_pairs.parquet").to_pylist()
    amb_jsonl = NLP_DATA / "semantic_pairs" / "ambiguous_pairs_cache.jsonl"
    with amb_jsonl.open("w", encoding="utf-8") as f:
        for r in amb_rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    split_breakdown = {}
    for sp in ("train", "calibration", "validation", "evaluation"):
        sub = [r for r in final_rows if r["corrected_split"] == sp]
        split_breakdown[sp] = dict(Counter(r["pair_type"] for r in sub))

    return {
        "total_pairs": len(final_rows),
        "original_train_eval_surface_term_overlap": len(orig_tr & orig_ev),
        "corrected_train_eval_surface_term_overlap": tr_ev_ov,
        "corrected_cal_eval_surface_term_overlap": cal_ev_ov,
        "corrected_val_eval_surface_term_overlap": val_ev_ov,
        "corrected_train_val_surface_term_overlap": tr_val_ov,
        "dropped_cross_split_random_edges": dropped_cross_split_random,
        "generated_intrasplit_negatives": generated_neg_counts,
        "split_breakdown": split_breakdown,
    }


def export_terminology_caches() -> dict[str, Any]:
    counts = {}
    for src_rel, dst_rel in [
        ("terminology/symptom_lexicon.parquet", "terminology/symptom_lexicon_v4_0_c_cache.jsonl"),
        ("terminology/consumer_health_terms.parquet", "terminology/consumer_health_terms_v4_0_c_cache.jsonl"),
    ]:
        rows = pq.read_table(NLP_DATA / src_rel).to_pylist()
        with (NLP_DATA / dst_rel).open("w", encoding="utf-8") as f:
            for r in rows:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
        counts[dst_rel] = len(rows)
    return counts


def remediate_context_and_attributes() -> dict[str, Any]:
    """Align clinical_context & clinical_attribute records to remediated dialogue conversation splits."""
    dlg_rows = pq.read_table(NLP_DATA / "dialogue" / "english_dialogue_turns_remediated_v4_0_c.parquet").to_pylist()
    conv_to_split: dict[str, str] = {}
    for r in dlg_rows:
        cid = r.get("dialogue_id")
        if cid:
            conv_to_split[str(cid)] = r["corrected_split"]

    out_stats: dict[str, Any] = {}
    for fn, dst in [
        ("standardized/clinical_context_annotations.jsonl", "training/clinical_context_remediated_v4_0_c.jsonl"),
        ("standardized/clinical_attribute_annotations.jsonl", "training/clinical_attribute_remediated_v4_0_c.jsonl"),
    ]:
        remediated = []
        with (NLP_DATA / fn).open("r", encoding="utf-8") as f:
            for ln in f:
                rec = json.loads(ln)
                if rec.get("split") == "evaluation_adversarial_challenge":
                    rec["corrected_split"] = "evaluation_adversarial_challenge"
                else:
                    cid = str(rec.get("conversation_id") or "")
                    rec["corrected_split"] = conv_to_split.get(cid, rec.get("split", "train"))
                remediated.append(rec)
        out_p = NLP_DATA / dst
        out_p.parent.mkdir(parents=True, exist_ok=True)
        with out_p.open("w", encoding="utf-8") as f:
            for rec in remediated:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        out_stats[dst] = {
            "total": len(remediated),
            "corrected_splits": dict(Counter(r["corrected_split"] for r in remediated)),
        }
    return out_stats


def main() -> int:
    STATS_OUT.parent.mkdir(parents=True, exist_ok=True)
    sem_stats = repair_semantic_pairs()
    term_stats = export_terminology_caches()
    ctx_stats = remediate_context_and_attributes()
    payload = {
        "semantic_pairs": sem_stats,
        "terminology_caches": term_stats,
        "context_and_attributes": ctx_stats,
    }
    STATS_OUT.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    # Update manifest file's semantic section cleanly if present
    if MANIFEST_PATH.exists():
        man = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
        man["semantic_pairs"] = sem_stats
        man["context_and_attributes_remediated"] = ctx_stats
        MANIFEST_PATH.write_text(json.dumps(man, indent=2), encoding="utf-8")
    print(json.dumps(payload, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
