"""SYMPAKIN V4.0-E-R Stage 6 Dev Retrieval, Hard-Negative & Ambiguity Experiment (Validation Split Only)."""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import numpy as np

ROOT = Path("S:/SympAkin")
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from nlp.core.configuration import load_nlp_config
from nlp.core.resources import get_terminology_index
from nlp.hybrid.candidate_ranker import rank_candidates
from nlp.hybrid.multichannel_retriever import MultiChannelConceptRetriever
from nlp.worker.worker_client import LocalNLPWorkerClient


def run_dev_retrieval_benchmark(label: str) -> dict[str, Any]:
    worker = LocalNLPWorkerClient(license_profile="research_only", auto_spawn=True)
    cfg = load_nlp_config()
    lex = get_terminology_index(cfg)
    ret = MultiChannelConceptRetriever(
        ROOT / "artifacts" / "nlp_v4_0_c" / "selected_models" / "retrieval_index_research",
        lex,
        allow_research=True,
        load_dense_vectors=True,
    )
    try:
        val_pos: list[dict[str, Any]] = []
        val_hn: list[dict[str, Any]] = []
        with (ROOT / "nlp" / "data" / "semantic_pairs" / "semantic_pairs_remediated_v4_0_c.jsonl").open("r", encoding="utf-8") as f:
            for ln in f:
                r = json.loads(ln)
                if r.get("corrected_split") == "validation":
                    if r.get("pair_type") == "POSITIVE_EQUIVALENT" and len(val_pos) < 500:
                        val_pos.append(r)
                    elif r.get("pair_type") == "HARD_NEGATIVE":
                        val_hn.append(r)

        q_vecs = np.vstack([worker.encode_texts([r["text_a"] for r in val_pos[i : i + 64]]) for i in range(0, len(val_pos), 64)])
        top1 = top3 = top5 = r50 = 0
        mrr = 0.0
        for r, v in zip(val_pos, q_vecs):
            tb = r["text_b"].strip().lower()
            cid_gold = str(r.get("canonical_concept_id") or "")
            cands = ret.retrieve_candidates(r["text_a"], query_vec=v, expected_entity_type="SYMPTOM", budget=50)

            def _m(c: Any) -> bool:
                if isinstance(c, dict):
                    cs, cn = c["surface_text"].strip().lower(), c["canonical_name"].strip().lower()
                    cid = c["concept_id"]
                else:
                    cs, cn = c.surface_text.strip().lower(), c.canonical_name.strip().lower()
                    cid = c.concept_id
                return cid == cid_gold or cs == tb or cn == tb or tb in cs or cs in tb or tb in cn or cn in tb

            if any(_m(c) for c in cands):
                r50 += 1
            rk = rank_candidates(r["text_a"], cands, expected_entity_type="SYMPTOM", has_dense=True)
            found = None
            for ri, rc in enumerate(rk.candidates[:5], start=1):
                if _m(rc):
                    found = ri
                    break
            if found:
                mrr += 1.0 / found
                if found == 1:
                    top1 += 1
                if found <= 3:
                    top3 += 1
                if found <= 5:
                    top5 += 1

        hn_fp = 0
        if val_hn:
            hn_vecs = worker.encode_texts([r["text_a"] for r in val_hn])
            for r, v in zip(val_hn, hn_vecs):
                cands = ret.retrieve_candidates(r["text_a"], query_vec=v, expected_entity_type="SYMPTOM", budget=25)
                rk = rank_candidates(r["text_a"], cands, expected_entity_type="SYMPTOM", has_dense=True)
                top_nm = rk.top_candidate["canonical_name"].lower() if rk.top_candidate else ""
                tb = r["text_b"].strip().lower()
                if (tb in top_nm or top_nm in tb) and not rk.clarification_needed and not rk.hard_negative_triggered:
                    hn_fp += 1

        amb = [
            r for r in map(json.loads, (ROOT / "nlp" / "data" / "semantic_pairs" / "ambiguous_pairs_cache.jsonl").open("r", encoding="utf-8"))
            if r.get("split") in ("validation", "calibration")
        ][:100]
        av = np.vstack([worker.encode_texts([r["ambiguous_term"] for r in amb[i : i + 64]]) for i in range(0, len(amb), 64)])
        amb_flagged = 0
        for r, v in zip(amb, av):
            cands = ret.retrieve_candidates(r["ambiguous_term"], query_vec=v, budget=15)
            rk = rank_candidates(r["ambiguous_term"], cands, has_dense=True)
            if rk.clarification_needed or rk.ranking_confidence < 0.56 or rk.top1_top2_margin < 0.04:
                amb_flagged += 1

        out = {
            "label": label,
            "val_pos_n": len(val_pos),
            "top1": round(top1 / max(1, len(val_pos)), 4),
            "top3": round(top3 / max(1, len(val_pos)), 4),
            "top5": round(top5 / max(1, len(val_pos)), 4),
            "mrr@5": round(mrr / max(1, len(val_pos)), 4),
            "recall@50": round(r50 / max(1, len(val_pos)), 4),
            "val_hn_n": len(val_hn),
            "val_hn_fp": hn_fp,
            "val_hn_fp_rate": round(hn_fp / max(1, len(val_hn)), 4),
            "amb_n": len(amb),
            "amb_flagged": amb_flagged,
            "amb_rate": round(amb_flagged / max(1, len(amb)), 4),
        }
        return out
    finally:
        worker.shutdown()


if __name__ == "__main__":
    tag = sys.argv[1] if len(sys.argv) > 1 else "baseline"
    res = run_dev_retrieval_benchmark(tag)
    out_p = ROOT / "artifacts" / "nlp_v4_0_e_r" / "development_experiments" / f"retrieval_{tag}.json"
    out_p.write_text(json.dumps(res, indent=2), encoding="utf-8")
    print(json.dumps(res, indent=2))
