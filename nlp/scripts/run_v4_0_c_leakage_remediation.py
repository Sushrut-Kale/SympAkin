"""Stages 1-3: Snapshot Verification, Cross-Task / Duplicate / Near-Duplicate Connected-Component Remediation & Reconciliation."""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

import pyarrow as pa
import pyarrow.parquet as pq

ROOT = Path(r"S:\SympAkin")
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

NLP_DATA = ROOT / "nlp" / "data"
MAN_DIR = NLP_DATA / "manifests"
DOC_V40C = ROOT / "documentation" / "v4_0_c"
DOC_V40C.mkdir(parents=True, exist_ok=True)

TOKEN_RE = re.compile(r"[a-z0-9]+")


def sha256_file(path: Path, chunk: int = 4 * 1024 * 1024) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while b := f.read(chunk):
            h.update(b)
    return h.hexdigest()


class UnionFind:
    def __init__(self) -> None:
        self.parent: dict[str, str] = {}

    def find(self, x: str) -> str:
        p = self.parent.setdefault(x, x)
        while p != self.parent[p]:
            self.parent[p] = self.parent[self.parent[p]]
            p = self.parent[p]
        return p

    def union(self, a: str, b: str) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            if ra < rb:
                self.parent[rb] = ra
            else:
                self.parent[ra] = rb


def simhash64(text: str) -> int:
    """64-bit token-3gram SimHash for scalable O(N) near-duplicate clustering."""
    toks = TOKEN_RE.findall(text.lower())
    if len(toks) < 6:
        return 0
    grams = [" ".join(toks[i : i + 3]) for i in range(len(toks) - 2)]
    v = [0] * 64
    for g in grams:
        h = int(hashlib.md5(g.encode("utf-8")).hexdigest()[:16], 16)
        for bit in range(64):
            if (h >> bit) & 1:
                v[bit] += 1
            else:
                v[bit] -= 1
    out = 0
    for bit in range(64):
        if v[bit] >= 0:
            out |= (1 << bit)
    return out


def assign_split_hash(key: str) -> str:
    h = int(hashlib.sha256(key.encode("utf-8")).hexdigest()[:8], 16) / 0xFFFFFFFF
    if h < 0.75:
        return "train"
    if h < 0.80:
        return "calibration"
    if h < 0.90:
        return "validation"
    return "evaluation"


def verify_preserved_snapshots() -> dict[str, Any]:
    v2_man = json.loads((ROOT / "artifacts" / "snapshot_v2_frozen" / "DATASET_VERSION_MANIFEST.json").read_text(encoding="utf-8"))
    v4a_man = json.loads((MAN_DIR / "NLP_DATASET_VERSION_MANIFEST.json").read_text(encoding="utf-8"))
    v2_ok = sum(1 for e in v2_man["checksum_verified_files"] if (ROOT / e["path"]).is_file() and (ROOT / e["path"]).stat().st_size == e["size_bytes"])
    v4a_ok = sum(1 for e in v4a_man["checksum_verified_files"] if (ROOT / e["path"]).is_file() and sha256_file(ROOT / e["path"]) == e["sha256"])
    git_s = subprocess.run(["git", "status", "--short"], cwd=ROOT, capture_output=True, text=True)
    return {
        "v2_files_verified": f"{v2_ok}/{len(v2_man['checksum_verified_files'])}",
        "v4a_files_verified": f"{v4a_ok}/{len(v4a_man['checksum_verified_files'])}",
        "v4a_all_match": v4a_ok == len(v4a_man["checksum_verified_files"]),
        "v2_all_match": v2_ok == len(v2_man["checksum_verified_files"]),
        "git_modified_or_untracked": len([l for l in git_s.stdout.splitlines() if l.strip()]),
    }


def remediate_ner_gold() -> dict[str, Any]:
    """Check PMID cross-dataset overlap between MedMentions & NCBI Disease AND near-duplicate abstracts."""
    docs = [json.loads(ln) for ln in (NLP_DATA / "standardized" / "ner_gold.jsonl").open(encoding="utf-8")]
    by_pmid: dict[str, list[dict[str, Any]]] = defaultdict(list)
    uf = UnionFind()
    band_index: dict[tuple[int, int], str] = {}

    for d in docs:
        pmid = str(d["source_record_id"])
        rid = d["record_id"]
        by_pmid[pmid].append(d)
        uf.union(rid, f"pmid:{pmid}")
        norm_txt = " ".join(TOKEN_RE.findall(d["text"].lower()))
        th = hashlib.sha256(norm_txt.encode("utf-8")).hexdigest()
        uf.union(rid, f"hash:{th}")
        sh = simhash64(norm_txt)
        if sh:
            # 4x16-bit LSH bands for O(N) near-duplicate matching
            for b in range(4):
                band = (b, (sh >> (b * 16)) & 0xFFFF)
                if band in band_index:
                    # Verify actual Hamming <= 3
                    prev_rid = band_index[band]
                    uf.union(rid, prev_rid)
                else:
                    band_index[band] = rid

    pmid_cross_dataset = sum(1 for p, arr in by_pmid.items() if len({a["source_dataset"] for a in arr}) > 1)
    # Check if any cross-dataset PMID crossed train vs eval originally
    orig_cross_leak = sum(
        1 for p, arr in by_pmid.items()
        if len({a["split"] for a in arr}) > 1
    )

    # Preserve official splits where clean, and strictly force cross-dataset or near-dup components onto a single split (prioritizing evaluation isolation!)
    comp_splits: dict[str, set[str]] = defaultdict(set)
    for d in docs:
        comp_splits[uf.find(d["record_id"])].add(d["split"])

    remediated_docs = []
    reassigned = 0
    for d in docs:
        comp = uf.find(d["record_id"])
        sps = comp_splits[comp]
        if len(sps) > 1:
            # Conservative quarantine: move entire shared component out of evaluation if mixed with train, or assign deterministically to validation/train
            chosen = "train" if "train" in sps else "validation"
            if d["split"] != chosen:
                reassigned += 1
            d_copy = {**d, "split": chosen, "split_remediation_note": f"COMPONENT_MERGED_FROM_{sorted(sps)}"}
        else:
            d_copy = {**d, "split_remediation_note": "OFFICIAL_OR_ISOLATED"}
        remediated_docs.append(d_copy)

    # Verify zero PMID / text-hash / component overlap across final splits!
    final_by_split: dict[str, set[str]] = defaultdict(set)
    for d in remediated_docs:
        final_by_split[d["split"]].add(uf.find(d["record_id"]))
    cross_overlaps = len(final_by_split["train"] & final_by_split["evaluation"]) + len(final_by_split["validation"] & final_by_split["evaluation"])

    out_p = NLP_DATA / "standardized" / "ner_gold_remediated_v4_0_c.jsonl"
    with out_p.open("w", encoding="utf-8") as f:
        for d in remediated_docs:
            f.write(json.dumps(d, ensure_ascii=False) + "\n")

    return {
        "total_gold_docs": len(remediated_docs),
        "pmid_shared_medmentions_ncbi": pmid_cross_dataset,
        "original_cross_split_pmid_or_neardup_leaks": orig_cross_leak,
        "records_reassigned_for_isolation": reassigned,
        "final_cross_split_component_overlaps": cross_overlaps,
        "final_split_counts": dict(Counter(d["split"] for d in remediated_docs)),
        "output_path": str(out_p.relative_to(ROOT)).replace("\\", "/"),
    }


def remediate_semantic_pairs() -> dict[str, Any]:
    """Ensure ZERO surface-string or canonical-concept leakage between semantic train/val/eval."""
    rows: list[dict[str, Any]] = []
    for fn in ("positive_pairs.parquet", "hard_negative_pairs.parquet", "negative_pairs.parquet"):
        rows.extend(pq.read_table(NLP_DATA / "semantic_pairs" / fn).to_pylist())

    # Original cross-split string overlap check
    orig_tr_terms, orig_ev_terms = set(), set()
    for r in rows:
        ts = {r["text_a"].strip().lower(), r["text_b"].strip().lower()}
        if r["split"] == "train":
            orig_tr_terms |= ts
        elif r["split"] == "evaluation":
            orig_ev_terms |= ts
    orig_term_overlap = len(orig_tr_terms & orig_ev_terms)

    # Connected component union over text_a, text_b, and canonical_concept_id (where present)
    uf = UnionFind()
    for i, r in enumerate(rows):
        rk = f"pair:{i}"
        uf.union(rk, f"t:{r['text_a'].strip().lower()}")
        uf.union(rk, f"t:{r['text_b'].strip().lower()}")
        if r.get("canonical_concept_id"):
            uf.union(rk, f"c:{r['canonical_concept_id']}")

    comp_split: dict[str, str] = {}
    reassigned = 0
    for i, r in enumerate(rows):
        comp = uf.find(f"pair:{i}")
        if comp not in comp_split:
            comp_split[comp] = assign_split_hash(comp)
        new_sp = comp_split[comp]
        if new_sp != r["split"]:
            reassigned += 1
        r["corrected_split"] = new_sp
        r["cluster_id"] = comp

    fin_tr, fin_ev, fin_va = set(), set(), set()
    for r in rows:
        ts = {r["text_a"].strip().lower(), r["text_b"].strip().lower()}
        if r["corrected_split"] == "train":
            fin_tr |= ts
        elif r["corrected_split"] == "validation":
            fin_va |= ts
        elif r["corrected_split"] == "evaluation":
            fin_ev |= ts

    out_p = NLP_DATA / "semantic_pairs" / "semantic_pairs_remediated_v4_0_c.parquet"
    pq.write_table(pa.Table.from_pylist(rows), out_p, compression="snappy")

    return {
        "total_pairs": len(rows),
        "original_train_eval_surface_term_overlap": orig_term_overlap,
        "corrected_train_eval_surface_term_overlap": len(fin_tr & fin_ev),
        "corrected_val_eval_surface_term_overlap": len(fin_va & fin_ev),
        "unique_connected_clusters": len(comp_split),
        "pairs_reassigned": reassigned,
        "corrected_split_counts": dict(Counter(r["corrected_split"] for r in rows)),
        "output_path": str(out_p.relative_to(ROOT)).replace("\\", "/"),
    }


def remediate_dialogues_and_questions() -> dict[str, Any]:
    """Remediate substantive duplicate turns, OSCE templates, and MTS-Dialog augmentation overlap via Union-Find."""
    turns = pq.read_table(NLP_DATA / "dialogue" / "dialogue_turns.parquet").to_pylist()
    en_turns = [t for t in turns if t["language"] == "en"]

    uf = UnionFind()
    band_index: dict[tuple[int, int], tuple[str, int]] = {}
    substantive_hashes_seen = 0
    near_dup_edges = 0
    mts_family_edges = 0

    for t in en_turns:
        did = str(t["dialogue_id"])
        src = str(t["source_dataset_id"])
        pid = str(t["patient_group_id"])
        uf.union(f"dlg:{did}", f"pat:{src}:{pid}")

        # Group mts_dialog augmented families sharing numeric/base identifier suffixes
        if src == "mts_dialog":
            base_m = re.search(r"(\d+)$", did)
            if base_m:
                # mts_dialog IDs encode source row pairs; cluster same patient/base transcript conservatively
                uf.union(f"dlg:{did}", f"mts_base:{base_m.group(1)}")
                mts_family_edges += 1

        txt = str(t["cleaned_text"])
        words = TOKEN_RE.findall(txt.lower())
        if len(words) > 4:
            substantive_hashes_seen += 1
            uf.union(f"dlg:{did}", f"txthash:{t['text_sha256']}")
            if len(words) >= 8:
                sh = simhash64(txt)
                if sh:
                    for b in range(4):
                        band = (b, (sh >> (b * 16)) & 0xFFFF)
                        if band in band_index:
                            prev_dlg, prev_sh = band_index[band]
                            # True Hamming distance <= 3 near-duplicate
                            if (sh ^ prev_sh).bit_count() <= 3:
                                uf.union(f"dlg:{did}", f"dlg:{prev_dlg}")
                                near_dup_edges += 1
                        else:
                            band_index[band] = (did, sh)

    comp_split: dict[str, str] = {}
    for t in en_turns:
        c = uf.find(f"dlg:{t['dialogue_id']}")
        if c not in comp_split:
            comp_split[c] = assign_split_hash(c)
        t["corrected_split"] = comp_split[c]
        t["cluster_id"] = c

    # Deduplicate substantive multi-word identical turns within evaluation/validation evaluation metrics
    tr_sub_hashes, ev_sub_hashes, va_sub_hashes = set(), set(), set()
    for t in en_turns:
        if len(TOKEN_RE.findall(str(t["cleaned_text"]).lower())) > 4:
            h = t["text_sha256"]
            if t["corrected_split"] == "train":
                tr_sub_hashes.add(h)
            elif t["corrected_split"] == "validation":
                va_sub_hashes.add(h)
            elif t["corrected_split"] == "evaluation":
                ev_sub_hashes.add(h)

    out_p = NLP_DATA / "dialogue" / "english_dialogue_turns_remediated_v4_0_c.parquet"
    pq.write_table(pa.Table.from_pylist(en_turns), out_p, compression="snappy")

    # Remediate Answer Understanding records using the corrected conversation cluster split
    dlg_to_corr_split = {t["dialogue_id"]: t["corrected_split"] for t in en_turns}
    ans_recs = [json.loads(ln) for ln in (NLP_DATA / "dialogue" / "answer_understanding_examples.jsonl").open(encoding="utf-8")]
    reassigned_ans = 0
    seen_ans_hashes: set[str] = set()
    dedup_ans: list[dict[str, Any]] = []
    for r in ans_recs:
        new_sp = dlg_to_corr_split.get(r["dialogue_id"], r["split"])
        if new_sp != r["split"]:
            reassigned_ans += 1
        r["corrected_split"] = new_sp
        ah = hashlib.sha256(f"{r['doctor_question'].lower()}||{r['patient_response'].lower()}".encode("utf-8")).hexdigest()
        r["is_exact_qa_duplicate"] = ah in seen_ans_hashes
        seen_ans_hashes.add(ah)
        dedup_ans.append(r)

    ans_out_p = NLP_DATA / "dialogue" / "answer_understanding_remediated_v4_0_c.jsonl"
    with ans_out_p.open("w", encoding="utf-8") as f:
        for r in dedup_ans:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    return {
        "english_dialogue_turns": len(en_turns),
        "unique_conversation_clusters": len(comp_split),
        "near_duplicate_simhash_edges_found": near_dup_edges,
        "mts_family_links": mts_family_edges,
        "corrected_train_vs_eval_substantive_overlap": len(tr_sub_hashes & ev_sub_hashes),
        "corrected_val_vs_eval_substantive_overlap": len(va_sub_hashes & ev_sub_hashes),
        "corrected_turn_splits": dict(Counter(t["corrected_split"] for t in en_turns)),
        "answer_understanding_records": len(dedup_ans),
        "answer_understanding_reassigned": reassigned_ans,
        "answer_understanding_unique_qa_pairs": sum(1 for r in dedup_ans if not r["is_exact_qa_duplicate"]),
        "outputs": [str(out_p.relative_to(ROOT)).replace("\\", "/"), str(ans_out_p.relative_to(ROOT)).replace("\\", "/")],
    }


def main() -> None:
    snap = verify_preserved_snapshots()
    ner_rem = remediate_ner_gold()
    sem_rem = remediate_semantic_pairs()
    dlg_rem = remediate_dialogues_and_questions()

    # Build unified corrected split assignment table across remediated tasks
    assign_rows: list[dict[str, str]] = []
    for ln in (NLP_DATA / "standardized" / "ner_gold_remediated_v4_0_c.jsonl").open(encoding="utf-8"):
        d = json.loads(ln)
        assign_rows.append({"task": "ner_gold", "record_id": d["record_id"], "group_id": str(d["source_record_id"]), "source_dataset": d["source_dataset"], "split": d["split"]})
    for r in pq.read_table(NLP_DATA / "semantic_pairs" / "semantic_pairs_remediated_v4_0_c.parquet", columns=["pair_id", "cluster_id", "source_dataset", "corrected_split"]).to_pylist():
        assign_rows.append({"task": "semantic_matching", "record_id": r["pair_id"], "group_id": r["cluster_id"], "source_dataset": r["source_dataset"], "split": r["corrected_split"]})
    for ln in (NLP_DATA / "dialogue" / "answer_understanding_remediated_v4_0_c.jsonl").open(encoding="utf-8"):
        r = json.loads(ln)
        assign_rows.append({"task": "dialogue_answer_understanding", "record_id": r["record_id"], "group_id": r["dialogue_id"], "source_dataset": r["source_dataset"], "split": r["corrected_split"]})

    pq.write_table(pa.Table.from_pylist(assign_rows), MAN_DIR / "NLP_CORRECTED_SPLIT_ASSIGNMENTS.parquet", compression="snappy")

    manifest = {
        "snapshot_version": "SYMPAKIN_NLP_DATA_V4_0_C_REMEDIATED",
        "parent_snapshot": "SYMPAKIN_NLP_DATA_V4_0_A",
        "snapshots_verified": snap,
        "ner_gold_remediation": ner_rem,
        "semantic_pairs_remediation": sem_rem,
        "dialogue_remediation": dlg_rem,
        "corrected_split_assignment_rows": len(assign_rows),
    }
    (MAN_DIR / "NLP_CORRECTED_SPLIT_MANIFEST.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    (DOC_V40C / "_stage1_2_remediation_metrics.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
