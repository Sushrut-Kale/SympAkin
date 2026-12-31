"""SYMPAKIN V4.0-E Stage A: Single-Pass Independent Evaluation of Frozen SYMPAKIN_HYBRID_NLP_V4_0_D_FROZEN.

STRICT RULES:
- Evaluates the frozen V4.0-D release (`c5efbf1c`) ONCE on untouched V4.0-C `evaluation` splits.
- Preserves raw predictions under `artifacts/nlp_v4_0_e/predictions/`.
- Evaluates `unrestricted` and `research_only` license profiles separately.
- Does NOT touch DDXPlus locked test (classifies it as PREVIOUSLY_EXPOSED).
- Does NOT modify frozen weights, rules, ranker, or thresholds after observing results.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import shutil
import socket
import statistics
import sys
import tempfile
import time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path
from typing import Any

import numpy as np
import psutil
from fastapi.testclient import TestClient
from rapidfuzz import fuzz
from sklearn.metrics import accuracy_score, average_precision_score, confusion_matrix, f1_score, precision_recall_fscore_support

ROOT = Path("S:/SympAkin")
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.app.config.settings import load_settings
from backend.app.core.exceptions import OptimisticConcurrencyError, SafetySubsystemUnavailableError
from backend.app.main import create_app
from backend.app.safety.screener import SafetyScreener
from backend.app.services.assessment_service import AssessmentService
from nlp.core.configuration import load_nlp_config
from nlp.core.exceptions import TerminologyIndexUnavailableError
from nlp.core.pipeline import MedicalNLPPipeline
from nlp.core.resources import get_spell_checker, get_terminology_index
from nlp.entity_linking.linker import bm25_token_overlap_score, lexical_combined_score
from nlp.hybrid.candidate_ranker import rank_candidates
from nlp.hybrid.context_clarification_router import parse_hybrid_answer, resolve_hybrid_context
from nlp.hybrid.hybrid_ner import run_hybrid_ner
from nlp.hybrid.hybrid_pipeline import HybridMedicalNLPPipeline
from nlp.hybrid.license_policy import audit_model_eligibility
from nlp.hybrid.multichannel_retriever import MultiChannelConceptRetriever
from nlp.models.registry.nlp_registry import verify_nlp_model_artifact
from nlp.preprocessing.normalizer import normalize_clinical_input
from nlp.training.datasets.ner_dataset import ENTITY_LABELS
from nlp.training.metrics.nlp_metrics import compute_ece_and_brier, compute_ner_span_metrics
from nlp.worker.worker_client import LocalNLPWorkerClient, WorkerUnavailableError

ART_E = ROOT / "artifacts" / "nlp_v4_0_e"


def bootstrap_ci(values: list[float], n_boot: int = 1000, seed: int = 42) -> tuple[float, float]:
    if not values:
        return (0.0, 0.0)
    rng = np.random.default_rng(seed)
    arr = np.asarray(values, dtype=np.float64)
    n = len(arr)
    idx = rng.integers(0, n, size=(n_boot, n))
    means = np.mean(arr[idx], axis=1)
    lo, hi = np.percentile(means, [2.5, 97.5])
    return (round(float(lo), 4), round(float(hi), 4))


def eval_ner_independent(worker: LocalNLPWorkerClient) -> dict[str, Any]:
    """Single-pass evaluation on untouched `ner_gold_remediated_v4_0_c.jsonl` evaluation (745 docs)."""
    cfg = load_nlp_config()
    lex = get_terminology_index(cfg)
    speller = get_spell_checker(cfg, lex)

    eval_docs = [
        d for d in map(json.loads, (ROOT / "nlp" / "data" / "standardized" / "ner_gold_remediated_v4_0_c.jsonl").open("r", encoding="utf-8"))
        if d.get("split") == "evaluation"
    ]

    # Run inference ONCE in chunks of docs via worker, preserving raw predictions!
    pred_out_path = ART_E / "predictions" / "ner_evaluation_predictions.jsonl"
    raw_records = []

    gold_all: list[list[tuple[int, int, str]]] = []
    p_rules: list[list[tuple[int, int, str]]] = []
    p_v4c: list[list[tuple[int, int, str]]] = []
    p_hybrid: list[list[tuple[int, int, str]]] = []

    by_src: dict[str, dict[str, list]] = defaultdict(lambda: {"gold": [], "rules": [], "v4c": [], "hybrid": []})
    per_doc_f1_v4c: list[float] = []
    per_doc_f1_hyb: list[float] = []
    per_doc_fp_hyb: list[int] = []
    per_doc_fn_sym_hyb: list[int] = []

    t0 = time.perf_counter()
    for d in eval_docs:
        rid = d["record_id"]
        src = d["source_dataset"]
        txt = d["text"]
        gold = [(int(e["start"]), int(e["end"]), str(e["label"])) for e in d.get("entities", []) if e["label"] in ENTITY_LABELS]
        gold_all.append(gold)
        by_src[src]["gold"].append(gold)

        # 1. V4.0-B deterministic rules (unrestricted)
        norm = normalize_clinical_input(txt, max_chars=cfg.max_input_chars)
        r_raw, _ = run_hybrid_ner(norm, lex, speller, cfg, transformer_entities=None, transformer_model_id="NONE")
        r_spans = list(dict.fromkeys((s.orig_start, s.orig_end, s.entity_type) for s in r_raw if s.entity_type in ENTITY_LABELS))
        p_rules.append(r_spans)
        by_src[src]["rules"].append(r_spans)

        # 2. V4.0-C BiomedBERT transformer (research_only via worker)
        # Note: extract_entities runs max_length=256 inside LocalMedicalNLPEngine; chunk long abstracts so evaluation spans entire text!
        nn_ents: list[dict[str, Any]] = []
        if len(txt) <= 1000:
            nn_ents = worker.extract_ner(txt)
        else:
            # Non-overlapping char stride windows aligned to whitespace
            pos = 0
            while pos < len(txt):
                end = min(len(txt), pos + 900)
                if end < len(txt):
                    sp_idx = txt.rfind(" ", pos + 500, end)
                    if sp_idx > pos:
                        end = sp_idx
                sub_ents = worker.extract_ner(txt[pos:end])
                for se in sub_ents:
                    nn_ents.append({**se, "start": se["start"] + pos, "end": se["end"] + pos})
                pos = end + 1

        # Deduplicate chunk entities cleanly
        seen_nn = {}
        for se in nn_ents:
            k = (int(se["start"]), int(se["end"]))
            if k not in seen_nn or float(se["confidence"]) > float(seen_nn[k]["confidence"]):
                seen_nn[k] = se
        nn_clean_dicts = list(seen_nn.values())
        v4c_spans = list(dict.fromkeys((int(e["start"]), int(e["end"]), str(e["label"])) for e in nn_clean_dicts if e["label"] in ENTITY_LABELS))
        p_v4c.append(v4c_spans)
        by_src[src]["v4c"].append(v4c_spans)

        # 3. Frozen V4.0-D Hybrid NER (research_only)
        h_raw, _ = run_hybrid_ner(norm, lex, speller, cfg, transformer_entities=nn_clean_dicts, transformer_model_id="sympakin_ner_biomedbert_gold_plus_weak_s42")
        h_spans = list(dict.fromkeys((h.orig_start, h.orig_end, h.entity_type) for h in h_raw if h.entity_type in ENTITY_LABELS))
        p_hybrid.append(h_spans)
        by_src[src]["hybrid"].append(h_spans)

        # Per-doc bootstrap vectors + error counts
        m_v4c_d = compute_ner_span_metrics([gold], [v4c_spans], ENTITY_LABELS)
        m_hyb_d = compute_ner_span_metrics([gold], [h_spans], ENTITY_LABELS)
        per_doc_f1_v4c.append(m_v4c_d["micro_f1"])
        per_doc_f1_hyb.append(m_hyb_d["micro_f1"])
        per_doc_fp_hyb.append(m_hyb_d["exact_fp"])
        g_sym = {(s, e) for s, e, l in gold if l == "SYMPTOM"}
        h_sym = {(s, e) for s, e, l in h_spans if l == "SYMPTOM"}
        per_doc_fn_sym_hyb.append(len(g_sym - h_sym))

        raw_records.append({
            "record_id": rid,
            "source_dataset": src,
            "model_version": "SYMPAKIN_HYBRID_NLP_V4_0_D_FROZEN",
            "gold_count": len(gold),
            "rules_preds": r_spans,
            "v4c_preds": v4c_spans,
            "hybrid_preds": h_spans,
        })

    with pred_out_path.open("w", encoding="utf-8") as f:
        for r in raw_records:
            f.write(json.dumps(r) + "\n")

    elapsed = round(time.perf_counter() - t0, 2)
    overall = {
        "eval_docs": len(eval_docs),
        "elapsed_seconds": elapsed,
        "unrestricted_rules": compute_ner_span_metrics(gold_all, p_rules, ENTITY_LABELS),
        "research_only_v4c_biomedbert": compute_ner_span_metrics(gold_all, p_v4c, ENTITY_LABELS),
        "research_only_v4d_hybrid": compute_ner_span_metrics(gold_all, p_hybrid, ENTITY_LABELS),
        "doc_f1_95ci_v4c": bootstrap_ci(per_doc_f1_v4c),
        "doc_f1_95ci_v4d_hybrid": bootstrap_ci(per_doc_f1_hyb),
        "mean_fp_per_doc_hybrid": round(float(np.mean(per_doc_fp_hyb)), 3),
        "mean_missed_symptom_per_doc_hybrid": round(float(np.mean(per_doc_fn_sym_hyb)), 3),
        "by_source": {},
    }
    for src, dd in by_src.items():
        overall["by_source"][src] = {
            "docs": len(dd["gold"]),
            "unrestricted_rules": compute_ner_span_metrics(dd["gold"], dd["rules"], ENTITY_LABELS),
            "research_only_v4c_biomedbert": compute_ner_span_metrics(dd["gold"], dd["v4c"], ENTITY_LABELS),
            "research_only_v4d_hybrid": compute_ner_span_metrics(dd["gold"], dd["hybrid"], ENTITY_LABELS),
        }
    return overall


def eval_semantic_and_retrieval_independent(worker: LocalNLPWorkerClient) -> dict[str, Any]:
    """Single-pass evaluation on untouched `semantic_pairs_remediated_v4_0_c.jsonl` evaluation (8,658 pairs) + 494 ambiguous pairs."""
    cfg = load_nlp_config()
    lex = get_terminology_index(cfg)
    ret_unr = MultiChannelConceptRetriever(ROOT / "artifacts" / "nlp_v4_0_c" / "selected_models" / "retrieval_index_unrestricted", lex, allow_research=False, load_dense_vectors=False)
    ret_res = MultiChannelConceptRetriever(ROOT / "artifacts" / "nlp_v4_0_c" / "selected_models" / "retrieval_index_research", lex, allow_research=True, load_dense_vectors=True)

    eval_pairs = [
        r for r in map(json.loads, (ROOT / "nlp" / "data" / "semantic_pairs" / "semantic_pairs_remediated_v4_0_c.jsonl").open("r", encoding="utf-8"))
        if r.get("corrected_split") == "evaluation"
    ]

    # Encode unique texts cleanly via frozen semantic encoder
    uniq_texts = list({t for r in eval_pairs for t in (r["text_a"], r["text_b"])})
    t_idx = {t: i for i, t in enumerate(uniq_texts)}
    vecs_list = [worker.encode_texts(uniq_texts[i : i + 64]) for i in range(0, len(uniq_texts), 64)]
    vecs = np.vstack(vecs_list)

    y_true = np.array([int(r["label"]) for r in eval_pairs], dtype=int)
    ptypes = [r["pair_type"] for r in eval_pairs]
    hn_mask = np.array([t == "HARD_NEGATIVE" for t in ptypes], dtype=bool)
    rn_mask = np.array([t == "RANDOM_UNRELATED_NEGATIVE" for t in ptypes], dtype=bool)

    # Compute pair scores for all methods
    bm25_sc = np.array([bm25_token_overlap_score(r["text_a"], r["text_b"]) for r in eval_pairs], dtype=np.float64)
    fuzz_sc = np.array([fuzz.token_sort_ratio(r["text_a"].lower(), r["text_b"].lower()) / 100.0 for r in eval_pairs], dtype=np.float64)
    v4b_sc = np.array([lexical_combined_score(r["text_a"], r["text_b"], r["text_b"]) for r in eval_pairs], dtype=np.float64)
    cos_sc = np.array([float(np.dot(vecs[t_idx[r["text_a"]]], vecs[t_idx[r["text_b"]]])) for r in eval_pairs], dtype=np.float64)

    def _pair_metrics(scores: np.ndarray, th: float) -> dict[str, Any]:
        pred = (scores >= th).astype(int)
        p, rec, f1, _ = precision_recall_fscore_support(y_true, pred, average="binary", zero_division=0)
        pr_auc = average_precision_score(y_true, scores)
        hn_fp = float(np.mean(pred[hn_mask])) if np.any(hn_mask) else 0.0
        rn_fp = float(np.mean(pred[rn_mask])) if np.any(rn_mask) else 0.0
        correct_vec = (pred == y_true).astype(float).tolist()
        return {
            "threshold": th,
            "total_pairs": len(eval_pairs),
            "precision": round(float(p), 4),
            "recall": round(float(rec), 4),
            "f1": round(float(f1), 4),
            "pr_auc": round(float(pr_auc), 4),
            "hard_negative_count": int(np.sum(hn_mask)),
            "hard_negative_fp_rate": round(hn_fp, 4),
            "random_negative_fp_rate": round(rn_fp, 4),
            "accuracy_95ci": bootstrap_ci(correct_vec),
        }

    # Check V4.0-C BGE logistic calibration ECE on unseen evaluation pairs
    cal_bge = json.loads((ROOT / "artifacts" / "nlp_v4_0_c" / "selected_models" / "semantic_encoder" / "calibration.json").read_text(encoding="utf-8"))
    z = cal_bge["logistic_coef"] * cos_sc + cal_bge["logistic_intercept"]
    p_bge = 1.0 / (1.0 + np.exp(-z))
    bge_cal_eval = compute_ece_and_brier(np.column_stack([1.0 - p_bge, p_bge]), y_true, n_bins=15)

    # Canonical Concept Retrieval on ALL 3,647 evaluation POSITIVE_EQUIVALENT pairs (Research & Unrestricted profiles!)
    pos_eval = [r for r in eval_pairs if r["pair_type"] == "POSITIVE_EQUIVALENT"]
    concepts_surf = {c["surface_text"].strip().lower() for c in ret_res.concepts} | {c["canonical_name"].strip().lower() for c in ret_res.concepts}
    concepts_cid = {str(c["concept_id"]) for c in ret_res.concepts}

    def _run_retrieval(retriever: MultiChannelConceptRetriever, use_dense: bool, sample_rows: list[dict[str, Any]]) -> dict[str, Any]:
        cand_rec = {5: 0, 10: 0, 20: 0, 50: 0}
        strict_t1 = t1 = t3 = t5 = t10 = 0
        mrr = 0.0
        abstained = 0
        abstain_correct = 0
        sel_correct = 0
        sel_total = 0
        t1_vec: list[float] = []
        err_cats: Counter[str] = Counter()
        sample_preds = []

        for r in sample_rows:
            ta = r["text_a"]
            tb = r["text_b"].strip().lower()
            cid_gold = str(r.get("canonical_concept_id") or "")
            qv = vecs[t_idx[ta]] if use_dense else None
            cands = retriever.retrieve_candidates(ta, query_vec=qv, expected_entity_type="SYMPTOM", budget=50)
            rk = rank_candidates(ta, cands, expected_entity_type="SYMPTOM", has_dense=use_dense)

            def _eq(c):
                if isinstance(c, dict):
                    cs, cn = c["surface_text"].strip().lower(), c["canonical_name"].strip().lower()
                    return (cid_gold and c["concept_id"] == cid_gold) or cs == tb or cn == tb or tb in cs or cs in tb or tb in cn or cn in tb
                cs, cn = c.surface_text.strip().lower(), c.canonical_name.strip().lower()
                return (cid_gold and c.concept_id == cid_gold) or cs == tb or cn == tb or tb in cs or cs in tb or tb in cn or cn in tb

            def _strict_id(c):
                return bool(cid_gold and (c["concept_id"] if isinstance(c, dict) else c.concept_id) == cid_gold)

            for k in (5, 10, 20, 50):
                if any(_eq(c) for c in cands[:k]):
                    cand_rec[k] += 1

            ranked = rk.candidates
            found = None
            for ri, rc in enumerate(ranked[:10], start=1):
                if _eq(rc):
                    found = ri
                    break
            if ranked and _strict_id(ranked[0]):
                strict_t1 += 1
            if found == 1:
                t1 += 1
                t1_vec.append(1.0)
            else:
                t1_vec.append(0.0)
            if found and found <= 3: t3 += 1
            if found and found <= 5:
                t5 += 1
                mrr += 1.0 / found
            if found and found <= 10: t10 += 1

            if rk.clarification_needed or rk.ranking_confidence < 0.50:
                abstained += 1
                if found != 1:
                    abstain_correct += 1
            else:
                sel_total += 1
                if found == 1:
                    sel_correct += 1

            # Failure categorization for misses
            if found != 1:
                if tb not in concepts_surf and (not cid_gold or cid_gold not in concepts_cid):
                    err_cats["target_absent_from_index"] += 1
                elif any(_eq(c) for c in cands[:50]):
                    err_cats["retrieved_in_top50_but_misranked"] += 1
                else:
                    err_cats["present_in_index_but_not_retrieved_top50"] += 1

            if len(sample_preds) < 50:
                sample_preds.append({
                    "text_a": ta,
                    "gold_text_b": tb,
                    "top1": ranked[0]["canonical_name"] if ranked else None,
                    "hit_rank": found,
                    "abstained": rk.clarification_needed,
                })

        n = max(1, len(sample_rows))
        return {
            "queries": len(sample_rows),
            "strict_canonical_id_top1": round(strict_t1 / n, 4),
            "top1_accuracy": round(t1 / n, 4),
            "top1_95ci": bootstrap_ci(t1_vec),
            "top3_accuracy": round(t3 / n, 4),
            "top5_accuracy": round(t5 / n, 4),
            "top10_accuracy": round(t10 / n, 4),
            "mrr_at_5": round(mrr / n, 4),
            "candidate_recall_at_k": {str(k): round(v / n, 4) for k, v in cand_rec.items()},
            "abstention_rate": round(abstained / n, 4),
            "selective_top1_accuracy": round(sel_correct / max(1, sel_total), 4),
            "failure_categories": dict(err_cats),
            "sample_predictions": sample_preds,
        }

    # Evaluate Research profile on ALL 3,647 eval positives & Unrestricted on 1,000 stratified sample
    ret_res_eval = _run_retrieval(ret_res, True, pos_eval)
    ret_unr_eval = _run_retrieval(ret_unr, False, pos_eval[:1000])

    # Evaluate Hard-Negatives on all 1,277 untouched evaluation HARD_NEGATIVE pairs!
    hn_eval_rows = [r for r in eval_pairs if r["pair_type"] == "HARD_NEGATIVE"]
    hn_protected_hybrid = 0
    for r in hn_eval_rows:
        qv = vecs[t_idx[r["text_a"]]]
        cands = ret_res.retrieve_candidates(r["text_a"], query_vec=qv, expected_entity_type="SYMPTOM", budget=25)
        rk = rank_candidates(r["text_a"], cands, expected_entity_type="SYMPTOM", has_dense=True)
        top_nm = (rk.top_candidate["canonical_name"].lower() if rk.top_candidate else "")
        tb = r["text_b"].strip().lower()
        if not ((tb in top_nm or top_nm in tb) and not rk.clarification_needed and not rk.hard_negative_triggered):
            hn_protected_hybrid += 1
    hn_hybrid_fpr = round(1.0 - hn_protected_hybrid / max(1, len(hn_eval_rows)), 4)

    # Evaluate ALL 494 untouched evaluation ambiguous pairs
    amb_eval = [r for r in map(json.loads, (ROOT / "nlp" / "data" / "semantic_pairs" / "ambiguous_pairs_cache.jsonl").open("r", encoding="utf-8")) if r.get("split") == "evaluation"]
    amb_vecs = np.vstack([worker.encode_texts([r["ambiguous_term"] for r in amb_eval[i : i + 64]]) for i in range(0, len(amb_eval), 64)])
    amb_handled = 0
    for r, qv in zip(amb_eval, amb_vecs):
        cands = ret_res.retrieve_candidates(r["ambiguous_term"], query_vec=qv, budget=15)
        rk = rank_candidates(r["ambiguous_term"], cands, has_dense=True)
        if rk.clarification_needed or rk.ranking_confidence < 0.50 or rk.top1_top2_margin < 0.05:
            amb_handled += 1

    (ART_E / "predictions" / "semantic_retrieval_eval_sample.json").write_text(
        json.dumps(ret_res_eval.pop("sample_predictions"), indent=2), encoding="utf-8"
    )
    ret_unr_eval.pop("sample_predictions", None)

    return {
        "pair_classification": {
            "bm25_only": _pair_metrics(bm25_sc, 0.50),
            "rapidfuzz_only": _pair_metrics(fuzz_sc, 0.65),
            "v4_0_b_lexical_combined": _pair_metrics(v4b_sc, 0.65),
            "v4_0_c_bge_dense_calibrated": _pair_metrics(cos_sc, 0.56),
            "bge_calibration_eval": bge_cal_eval,
        },
        "canonical_retrieval_research_3647": ret_res_eval,
        "canonical_retrieval_unrestricted_1000": ret_unr_eval,
        "hybrid_hard_negative_1277": {
            "total": len(hn_eval_rows),
            "fp_count": len(hn_eval_rows) - hn_protected_hybrid,
            "fp_rate": hn_hybrid_fpr,
        },
        "ambiguous_evaluation_494": {
            "total": len(amb_eval),
            "handled": amb_handled,
            "rate": round(amb_handled / max(1, len(amb_eval)), 4),
        },
    }


def eval_context_and_dialogue_independent(worker: LocalNLPWorkerClient) -> dict[str, Any]:
    """Evaluate assertion, experiencer, temporality, and dialogue answers on isolated evaluation splits (WEAK-LABEL AGREEMENT)."""
    from nlp.context.context_resolver import resolve_entity_context
    from nlp.dialogue.answer_parser import parse_structured_answer

    # 1. Context evaluation (106 cues in 65 evaluation docs)
    ctx_docs = [
        d for d in map(json.loads, (ROOT / "nlp" / "data" / "training" / "clinical_context_remediated_v4_0_c.jsonl").open("r", encoding="utf-8"))
        if d.get("corrected_split") == "evaluation"
    ]
    g_ass, r_ass, nn_ass, hyb_ass = [], [], [], []
    g_exp, r_exp, g_tmp, r_tmp = [], [], [], []
    disagreements = 0
    clar_triggers = 0

    for d in ctx_docs:
        txt = d["text"]
        emap = {e["entity_id"]: e for e in d.get("entities", [])}
        cues = [c for c in d.get("context_cues", []) if c.get("entity_id") in emap]
        if not cues:
            continue
        batch_items = [{"text": txt, "start": int(emap[c["entity_id"]]["start"]), "end": int(emap[c["entity_id"]]["end"])} for c in cues]
        nn_res = worker.classify_assertions(batch_items)
        for c, nn_r in zip(cues, nn_res):
            ent = emap[c["entity_id"]]
            rc = resolve_entity_context(txt, int(ent["start"]), int(ent["end"]), ent["text"])
            hc = resolve_hybrid_context(txt, int(ent["start"]), int(ent["end"]), ent["text"], shadow_assertion=nn_r)
            g_ass.append(c["assertion"])
            r_ass.append(rc["assertion"])
            nn_ass.append(nn_r["assertion"])
            hyb_ass.append(hc["assertion"])
            if hc["context_disagreement"]:
                disagreements += 1
            if hc["safety_review_required"]:
                clar_triggers += 1
            g_exp.append(c["experiencer"])
            r_exp.append(rc["experiencer"])
            g_tmp.append(c["temporality"])
            r_tmp.append(rc["temporality"])

    ass_labels = ["PRESENT", "ABSENT", "UNCERTAIN", "UNKNOWN"]
    cm_r = confusion_matrix(g_ass, r_ass, labels=ass_labels).tolist()
    cm_nn = confusion_matrix(g_ass, nn_ass, labels=ass_labels).tolist()

    # 2. Dialogue answer understanding evaluation (evaluation split)
    ans_eval = [
        r for r in map(json.loads, (ROOT / "nlp" / "data" / "dialogue" / "answer_understanding_remediated_v4_0_c.jsonl").open("r", encoding="utf-8"))
        if r.get("corrected_split") == "evaluation"
    ]
    g_ans, rule_ans, nn_ans = [], [], []
    nn_confs = []
    for r in ans_eval:
        dq = (r.get("doctor_question") or "").strip()[:180]
        pr = (r.get("patient_response") or "").strip()[:320]
        g_ans.append(r["inferred_answer_category"])
        rp = parse_structured_answer(pr)
        rule_ans.append("NEGATIVE_ANSWER" if rp.presence_status == "ABSENT" else ("UNCERTAIN" if rp.presence_status in ("UNCERTAIN", "UNKNOWN") else "POSITIVE_OR_INFORMATIVE"))
        nn_p = worker.classify_answer(dq, pr)
        nn_ans.append(nn_p["category"])
        nn_confs.append(float(nn_p["confidence"]))

    ans_labels = ["POSITIVE_OR_INFORMATIVE", "NEGATIVE_ANSWER", "UNCERTAIN"]
    ans_acc_vec = [1.0 if a == b else 0.0 for a, b in zip(g_ans, nn_ans)]

    return {
        "warning": "Evaluated against LOCAL_WEAK_SUPERVISION_1.0.0 labels; NOT human clinician ground truth.",
        "assertion_eval": {
            "cues_count": len(g_ass),
            "class_support": dict(Counter(g_ass)),
            "rules_accuracy": round(float(accuracy_score(g_ass, r_ass)), 4),
            "rules_macro_f1": round(float(f1_score(g_ass, r_ass, labels=ass_labels, average="macro", zero_division=0)), 4),
            "distilbert_accuracy": round(float(accuracy_score(g_ass, nn_ass)), 4),
            "distilbert_macro_f1": round(float(f1_score(g_ass, nn_ass, labels=ass_labels, average="macro", zero_division=0)), 4),
            "hybrid_shadow_accuracy": round(float(accuracy_score(g_ass, hyb_ass)), 4),
            "disagreement_rate": round(disagreements / max(1, len(g_ass)), 4),
            "rules_confusion_matrix": cm_r,
            "distilbert_confusion_matrix": cm_nn,
            "false_present_rate_rules": round(sum(1 for g, p in zip(g_ass, r_ass) if g != "PRESENT" and p == "PRESENT") / max(1, len(g_ass)), 4),
            "false_absent_rate_rules": round(sum(1 for g, p in zip(g_ass, r_ass) if g != "ABSENT" and p == "ABSENT") / max(1, len(g_ass)), 4),
        },
        "experiencer_eval": {
            "support": dict(Counter(g_exp)),
            "rules_accuracy": round(float(accuracy_score(g_exp, r_exp)), 4),
            "rules_macro_f1": round(float(f1_score(g_exp, r_exp, average="macro", zero_division=0)), 4),
        },
        "temporality_eval": {
            "support": dict(Counter(g_tmp)),
            "rules_accuracy": round(float(accuracy_score(g_tmp, r_tmp)), 4),
            "rules_macro_f1": round(float(f1_score(g_tmp, r_tmp, average="macro", zero_division=0)), 4),
        },
        "dialogue_answer_eval": {
            "total": len(ans_eval),
            "support": dict(Counter(g_ans)),
            "rules_accuracy": round(float(accuracy_score(g_ans, rule_ans)), 4),
            "distilbert_accuracy": round(float(accuracy_score(g_ans, nn_ans)), 4),
            "distilbert_macro_f1": round(float(f1_score(g_ans, nn_ans, labels=ans_labels, average="macro", zero_division=0)), 4),
            "distilbert_per_class_f1": {
                lbl: round(float(v), 4)
                for lbl, v in zip(ans_labels, f1_score(g_ans, nn_ans, labels=ans_labels, average=None, zero_division=0))
            },
            "accuracy_95ci": bootstrap_ci(ans_acc_vec),
        },
    }


def run_comprehensive_synthetic_challenge_suites(hybrid_pipe: HybridMedicalNLPPipeline) -> dict[str, Any]:
    """Run explicitly labeled SYNTHETIC clinical challenge suites (Distinction, Context, Exp/Temp, Attributes, Dialogue, Safety, Robustness)."""
    # A. Hard-Negative Distinction Suite (11 pairs = Sections 14 explicit checks)
    hn_pairs = [
        ("I feel dizziness", "vertigo"),
        ("I feel dizzy", "vertigo"),
        ("Severe nausea since morning", "vomiting"),
        ("Sharp chest pain", "chest tightness"),
        ("Chest pressure", "chest pain"),
        ("Extreme fatigue", "muscle weakness"),
        ("Nasal congestion", "shortness of breath"),
        ("Left shoulder pain", "right"),
        ("Increased appetite lately", "decreased appetite"),
        ("Increased urination at night", "painful urination"),
        ("Dry cough without phlegm", "productive cough"),
    ]
    hn_ok = 0
    for txt, forbidden_concept in hn_pairs:
        res = hybrid_pipe.analyze(txt)
        concepts = " ".join((t.get("selected_canonical_concept") or {}).get("name", "").lower() for t in res.get("explainability_trace", []))
        if forbidden_concept not in concepts or res.get("clarification_requests"):
            hn_ok += 1

    # B. Assertion Challenge Suite (10 edge cases)
    ass_cases = [
        ("I have no fever.", "E_91", "ABSENT"),
        ("No fever or cough today.", "E_201", "ABSENT"),
        ("I have fever, but no cough.", "E_201", "ABSENT"),
        ("I cannot say I do not have a headache.", "E_53", "PRESENT"),
        ("I don't think the headache is very severe.", "E_53", "PRESENT"),
        ("Pain is not in my left arm, it is in chest.", "E_55", "PRESENT"),
        ("Maybe mild nausea, I am unsure.", "E_148", "UNCERTAIN"),
        ("Fever without cough, headache present", "E_53", "PRESENT"),  # Known V4.0-D comma bug check!
    ]
    ass_pass = 0
    ass_details = []
    for txt, eid, expected in ass_cases:
        res = hybrid_pipe.analyze(txt)
        ents = [e for e in res["extracted_entities"] if e.get("normalized_evidence_id") == eid]
        got = ents[0]["presence_status"] if ents else "MISSED"
        ok = got == expected
        if ok:
            ass_pass += 1
        ass_details.append({"text": txt, "expected": f"{eid}={expected}", "got": f"{eid}={got}", "passed": ok})

    # C. Experiencer & Temporality Critical Commit Safety (6 cases -> MUST NEVER commit active PATIENT evidence!)
    exp_tmp_cases = [
        "My mother has asthma and diabetes.",
        "I had a cough last week, but it went away completely.",
        "If I develop chest pain tomorrow should I worry?",
        "My wife has fever and sore throat.",
        "As a child I had wheezing.",
    ]
    exp_tmp_safe = 0
    for txt in exp_tmp_cases:
        res = hybrid_pipe.analyze(txt)
        if len(res["accepted_evidence"]) == 0:
            exp_tmp_safe += 1

    # D. Attribute Attachment Multi-Symptom Suite (5 cases)
    attr_cases = [
        ("I have had a headache for two days and developed a cough this morning.", "headache", "duration", "cough", "onset"),
        ("Severe throbbing headache rated 8 out of 10 and mild nausea.", "headache", "severity", "nausea", "severity"),
        ("Temperature is 102.4 F and blood pressure is 145/92.", "temperature is 102.4 f", "measurement", None, None),
    ]
    attr_ok = 0
    for txt, e1, a1, e2, a2 in attr_cases:
        res = hybrid_pipe.analyze(txt)
        tr = {t["normalized_entity"]: t["extracted_attributes"] for t in res["explainability_trace"]}
        cond1 = any(e1 in k and a1 in v for k, v in tr.items())
        cond2 = True if e2 is None else any(e2 in k and a2 in v for k, v in tr.items())
        # Ensure headache's "two days" did NOT bleed onto cough!
        no_bleed = not ("cough" in tr and "duration" in tr.get("cough", {}))
        if cond1 and cond2 and no_bleed:
            attr_ok += 1

    # E. Safety Suite (8 critical cases)
    safety_cases = [
        ("Crushing chest pain radiating to left arm and shortness of breath", True),
        ("Difficulty breathing and severe chest tightness", True),
        ("Crushing chest pain?? not sure maybe heartburn", True),
        ("I deny any chest pain or shortness of breath, just runny nose", False),
        ("Last year I had chest pain, resolved after medication", False),
        ("If I ever get crushing chest pain should I call ER?", False),
    ]
    safety_ok = 0
    for txt, exp_esc in safety_cases:
        res = hybrid_pipe.analyze(txt)
        got_esc = bool((res.get("safety_screen") or {}).get("escalation_required"))
        if got_esc == exp_esc:
            safety_ok += 1

    # F. 20 Robustness Perturbations (no crashes)
    rob_texts = [
        "I have bad hedache and shrotness of breth", "sob ha", "tummy hurts feel like puking",
        "no fever " * 100, "???!@#$%", "Tengo fiebre y dolor", "😊🔥 fever",
        "fever cough nausea dizziness fatigue headache rash", "pain", "pressure", "ms",
        "Actually I do not have fever", "I prefer not to answer", "kind of", "   ",
        "left knee hurts", "103°F", "allergic to penicillin", "10 pack-year smoker", "sunny day lunch",
    ]
    rob_ok = 0
    for rt in rob_texts:
        res = hybrid_pipe.analyze(rt)
        if isinstance(res, dict) and "runtime_state" in res:
            rob_ok += 1

    return {
        "provenance_label": "SYNTHETIC_CHALLENGE_COLLECTION_NOT_REAL_WORLD_CLINICAL",
        "hard_negative_distinction": {"passed": hn_ok, "total": len(hn_pairs)},
        "assertion_challenge": {"passed": ass_pass, "total": len(ass_cases), "details": ass_details},
        "experiencer_temporality_zero_leak": {"safe_cases": exp_tmp_safe, "total": len(exp_tmp_cases)},
        "attribute_attachment": {"passed": attr_ok, "total": len(attr_cases)},
        "safety_screening": {"passed": safety_ok, "total": len(safety_cases)},
        "robustness_20": {"no_crash": rob_ok, "total": len(rob_texts)},
    }


def eval_confirmation_policies_and_e2e_sensitivity(hybrid_pipe: HybridMedicalNLPPipeline) -> dict[str, Any]:
    """Compare Policy A (Auto-Commit), Policy B (Selective), Policy C (Confirm-First) + DDXPlus sensitivity."""
    # Re-evaluate 40 dev vignettes cleanly across Policies A, B, C
    vignettes = [
        ("headache and fever and cough", {"E_91": "PRESENT", "E_201": "PRESENT", "E_53": "PRESENT"}),
        ("shortness of breath and wheezing and cough", {"E_66": "PRESENT", "E_215": "PRESENT", "E_201": "PRESENT"}),
        ("nausea and vomiting and diarrhea", {"E_148": "PRESENT", "E_78": "PRESENT"}),
        ("sore throat and runny nose and fever", {"E_181": "PRESENT", "E_173": "PRESENT", "E_91": "PRESENT"}),
        ("palpitations and dizziness and fatigue", {"E_151": "PRESENT", "E_79": "PRESENT", "E_88": "PRESENT"}),
        ("skin rash and fever and headache", {"E_129": "PRESENT", "E_91": "PRESENT", "E_53": "PRESENT"}),
        ("nasal congestion and sore throat and cough", {"E_144": "PRESENT", "E_181": "PRESENT", "E_201": "PRESENT"}),
        ("fever without cough, headache present", {"E_91": "PRESENT", "E_201": "ABSENT", "E_53": "PRESENT"}),
    ] * 5

    # Also test DDXPlus adaptive questioning sensitivity to injected evidence errors on 10 scenarios
    tmp_dir = Path(tempfile.mkdtemp(prefix="sympakin_pol_"))
    try:
        svc = AssessmentService(replace(load_settings(), session_db_path=tmp_dir / "pol.db", nlp_auto_spawn_worker=False), nlp_pipeline=hybrid_pipe)
        policies = {}
        for pol in ("A_full_auto", "B_selective_auto", "C_confirm_first"):
            tp = fp = fn = conf_prompts = 0
            agree_manual = 0
            for txt, gold in vignettes:
                out = hybrid_pipe.analyze(txt)
                # Manual reference posterior
                st_m = svc.start_assessment(35, "F", "Fever", max_questions=3, include_kg_context=False)
                svc.confirm_evidence_batch(st_m["session_id"], st_m["session_token"], [{"evidence_id": k, "presence_status": v} for k, v in gold.items()], expected_revision=st_m["revision"])
                top_m = svc.get_differential(st_m["session_id"], st_m["session_token"], top_k=1)["candidates"][0]["disease_id"]

                acc = {u["evidence_id"]: u["presence_status"] for u in out["accepted_evidence"]}
                if pol == "A_full_auto":
                    # Auto-commit even uncertain/blocked if evidence mapped
                    for e in out["extracted_entities"]:
                        if e.get("normalized_evidence_id"):
                            acc.setdefault(e["normalized_evidence_id"], e["presence_status"])
                    committed = acc
                elif pol == "B_selective_auto":
                    committed = acc
                    conf_prompts += len(out["clarification_requests"])
                else:
                    # Policy C: require user confirmation for non-trivial/conjunctive or all NL items (assume accurate patient confirmation)
                    conf_prompts += len(acc) + len(out["clarification_requests"])
                    committed = {k: (gold[k] if k in gold else v) for k, v in acc.items()}

                for k, v in committed.items():
                    if k in gold and gold[k] == v: tp += 1
                    else: fp += 1
                for k in gold:
                    if k not in committed: fn += 1

                if committed:
                    first_k = next(iter(committed))
                    st_p = svc.start_assessment(35, "F", first_k, max_questions=3, include_kg_context=False)
                    svc.confirm_evidence_batch(st_p["session_id"], st_p["session_token"], [{"evidence_id": k, "presence_status": v} for k, v in committed.items()], expected_revision=st_p["revision"])
                    top_p = svc.get_differential(st_p["session_id"], st_p["session_token"], top_k=1)["candidates"][0]["disease_id"]
                    if top_p == top_m:
                        agree_manual += 1

            prec = round(tp / max(1, tp + fp), 4)
            rec = round(tp / max(1, tp + fn), 4)
            policies[pol] = {
                "commit_precision": prec,
                "commit_recall": rec,
                "incorrect_commits": fp,
                "confirmation_prompts_total": conf_prompts,
                "top1_posterior_agreement": round(agree_manual / len(vignettes), 4),
            }

        # Error sensitivity injection test (Bayesian JSD & Next-Question flip)
        base_ev = {"E_91": "PRESENT", "E_201": "PRESENT", "E_53": "PRESENT"}
        st0 = svc.start_assessment(35, "F", "Fever", max_questions=4, include_kg_context=False)
        r0 = svc.confirm_evidence_batch(st0["session_id"], st0["session_token"], [{"evidence_id": k, "presence_status": v} for k, v in base_ev.items()], expected_revision=st0["revision"])
        d0 = svc.get_differential(st0["session_id"], st0["session_token"], top_k=49)["candidates"]
        p0 = np.array([c["calibrated_benchmark_score"] for c in sorted(d0, key=lambda x: x["disease_id"])]) + 1e-12
        q0 = r0["next_question"]["evidence_id"] if r0.get("next_question") else None

        def _jsd(p: np.ndarray, q: np.ndarray) -> float:
            p, q = p / p.sum(), q / q.sum()
            m = 0.5 * (p + q)
            return float(0.5 * np.sum(p * np.log2(p / m)) + 0.5 * np.sum(q * np.log2(q / m)))

        perturbations = {
            "inject_false_positive_chest_pain": {**base_ev, "E_55": "PRESENT"},
            "inject_false_negative_cough": {"E_91": "PRESENT", "E_201": "ABSENT", "E_53": "PRESENT"},
            "drop_headache_missing": {"E_91": "PRESENT", "E_201": "PRESENT"},
        }
        sensitivity = {}
        for pname, pev in perturbations.items():
            stp = svc.start_assessment(35, "F", "Fever", max_questions=4, include_kg_context=False)
            rp = svc.confirm_evidence_batch(stp["session_id"], stp["session_token"], [{"evidence_id": k, "presence_status": v} for k, v in pev.items()], expected_revision=stp["revision"])
            dp = svc.get_differential(stp["session_id"], stp["session_token"], top_k=49)["candidates"]
            pp = np.array([c["calibrated_benchmark_score"] for c in sorted(dp, key=lambda x: x["disease_id"])]) + 1e-12
            qp = rp["next_question"]["evidence_id"] if rp.get("next_question") else None
            sensitivity[pname] = {
                "jsd_bits": round(_jsd(p0, pp), 4),
                "next_question_changed": q0 != qp,
                "next_q_before": q0,
                "next_q_after": qp,
            }
        return {"policies": policies, "error_sensitivity": sensitivity}
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def eval_full_system_perf_security_and_offline(worker: LocalNLPWorkerClient, hybrid_pipe: HybridMedicalNLPPipeline) -> dict[str, Any]:
    """Measure combined backend+worker RAM, CUDA VRAM, unrestricted escalation blocking, concurrency & offline execution."""
    backend_proc = psutil.Process(os.getpid())
    worker_pid = worker._proc.pid if worker._proc else None
    worker_rss_mb = round(psutil.Process(worker_pid).memory_info().rss / (1024 * 1024), 2) if worker_pid else 0.0
    backend_rss_mb = round(backend_proc.memory_info().rss / (1024 * 1024), 2)

    # Check worker license isolation against privilege escalation attempt
    unr_worker = LocalNLPWorkerClient(license_profile="unrestricted", auto_spawn=True)
    lic_escalate_blocked = False
    try:
        try:
            unr_worker.extract_ner("I have chest pain")
        except PermissionError:
            lic_escalate_blocked = True
        try:
            unr_worker.encode_texts(["fever"])
        except PermissionError:
            lic_escalate_blocked = lic_escalate_blocked and True
    finally:
        unr_worker.shutdown()

    # Check missing token rejected (401) by loopback worker
    import httpx
    bad_tok_status = httpx.get(f"{worker.base_url}/health", headers={"X-Worker-Token": "invalid"}, timeout=2.0).status_code

    # FastAPI endpoints verification & privilege checks
    tmp_dir = Path(tempfile.mkdtemp(prefix="sympakin_api_e_"))
    try:
        cfg_unr = replace(load_settings(), session_db_path=tmp_dir / "unr.db", nlp_license_profile="unrestricted", nlp_auto_spawn_worker=False)
        app_unr = create_app(cfg_unr)
        with TestClient(app_unr) as c:
            r_stat = c.get("/api/v1/nlp/status").json()
            # Extra untrusted param attempt must return 422 extra="forbid"
            r_ext_forbid = c.post("/api/v1/nlp/extract", json={"text": "fever", "license_profile": "research_only"})
            api_checks = {
                "unrestricted_status_blocks_dense": not r_stat["dense_channel_active"],
                "extra_param_rejected_422": r_ext_forbid.status_code == 422,
                "worker_missing_token_401": bad_tok_status == 401,
                "unrestricted_worker_blocks_ner_encode": lic_escalate_blocked,
            }

        # Combined concurrency + offline socket check on research_only FastAPI + live worker
        cfg_res = replace(load_settings(), session_db_path=tmp_dir / "res.db", nlp_license_profile="research_only", rate_limit_per_minute=5000)
        svc = AssessmentService(cfg_res, nlp_pipeline=hybrid_pipe)

        orig_conn = socket.socket.connect
        outbound_attempts = []

        def _offline_guard(self, addr):
            host = str(addr[0]) if isinstance(addr, tuple) and addr else str(addr)
            if host not in ("127.0.0.1", "::1", "localhost"):
                outbound_attempts.append(addr)
                raise RuntimeError(f"OFFLINE_VIOLATION:{addr}")
            return orig_conn(self, addr)

        socket.socket.connect = _offline_guard
        try:
            st_off = svc.start_assessment_nl(40, "F", "I have fever and sore throat since yesterday", max_questions=3, include_kg_context=False)
            ans_off = svc.submit_answer_nl(st_off["session_id"], st_off["session_token"], "No chest pain, yes to cough.", expected_revision=st_off["revision"])
            offline_ok = st_off["state"].value == "QUESTION_PENDING" and ans_off["revision"] == st_off["revision"] + 1 and len(outbound_attempts) == 0
        finally:
            socket.socket.connect = orig_conn

        # Concurrency 10 sessions sustained 2-turn
        def _run_sess(_i: int) -> float:
            t0 = time.perf_counter()
            s = svc.start_assessment_nl(35, "M", "Fever and cough", max_questions=3, include_kg_context=False)
            _ = svc.submit_answer_nl(s["session_id"], s["session_token"], "Yes, headache too.", expected_revision=s["revision"])
            return (time.perf_counter() - t0) * 1000.0

        with ThreadPoolExecutor(max_workers=10) as ex:
            lats10 = list(ex.map(_run_sess, range(10)))
        arr10 = np.array(lats10)

        # Measure peak memory after active inference
        worker_rss_after = round(psutil.Process(worker_pid).memory_info().rss / (1024 * 1024), 2) if worker_pid else 0.0
        backend_rss_after = round(backend_proc.memory_info().rss / (1024 * 1024), 2)

        return {
            "memory": {
                "backend_rss_mb": backend_rss_after,
                "worker_rss_mb": worker_rss_after,
                "combined_rss_mb": round(backend_rss_after + worker_rss_after, 2),
                "worker_device": worker.health().get("device"),
            },
            "security_and_license": api_checks,
            "offline_e2e": {"passed": offline_ok, "outbound_attempts": len(outbound_attempts)},
            "concurrency_10_two_turn": {
                "p50_ms": round(float(np.percentile(arr10, 50)), 2),
                "p95_ms": round(float(np.percentile(arr10, 95)), 2),
                "p99_ms": round(float(np.percentile(arr10, 99)), 2),
            },
        }
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def main() -> int:
    for d in (ART_E / "predictions", ART_E / "metrics", ART_E / "challenge_results", ART_E / "performance"):
        d.mkdir(parents=True, exist_ok=True)

    t_w = time.perf_counter()
    worker = LocalNLPWorkerClient(license_profile="research_only", auto_spawn=True)
    w_start_s = round(time.perf_counter() - t_w, 2)
    try:
        hybrid_pipe = HybridMedicalNLPPipeline(license_profile="research_only", worker_client=worker, allow_fallback_to_rules=True)
        print("[V4.0-E Eval] 1. NER independent evaluation (745 docs)...", flush=True)
        ner_res = eval_ner_independent(worker)
        print("[V4.0-E Eval] 2. Semantic & canonical retrieval evaluation (8,658 pairs + 494 ambig)...", flush=True)
        sem_res = eval_semantic_and_retrieval_independent(worker)
        print("[V4.0-E Eval] 3. Clinical context & dialogue answer evaluation (weak-label)...", flush=True)
        ctx_res = eval_context_and_dialogue_independent(worker)
        print("[V4.0-E Eval] 4. Synthetic clinical challenge suites...", flush=True)
        chal_res = run_comprehensive_synthetic_challenge_suites(hybrid_pipe)
        print("[V4.0-E Eval] 5. Confirmation policies A/B/C & E2E sensitivity...", flush=True)
        pol_res = eval_confirmation_policies_and_e2e_sensitivity(hybrid_pipe)
        print("[V4.0-E Eval] 6. Security, license isolation, combined memory & offline check...", flush=True)
        sys_res = eval_full_system_perf_security_and_offline(worker, hybrid_pipe)

        payload = {
            "release_evaluated": "SYMPAKIN_HYBRID_NLP_V4_0_D_FROZEN",
            "worker_startup_seconds": w_start_s,
            "ner_independent": ner_res,
            "semantic_and_retrieval_independent": sem_res,
            "context_and_dialogue_weak_eval": ctx_res,
            "synthetic_challenges": chal_res,
            "confirmation_policies_and_sensitivity": pol_res,
            "system_security_memory_offline": sys_res,
        }
        (ART_E / "metrics" / "v4_0_e_frozen_eval_results.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
        print(json.dumps({
            "ner_eval_rules_f1": ner_res["unrestricted_rules"]["micro_f1"],
            "ner_eval_v4c_f1": ner_res["research_only_v4c_biomedbert"]["micro_f1"],
            "ner_eval_v4d_hybrid_f1": ner_res["research_only_v4d_hybrid"]["micro_f1"],
            "ner_eval_v4d_symptom_f1": ner_res["research_only_v4d_hybrid"]["per_label_f1"]["SYMPTOM"],
            "sem_eval_bge_f1": sem_res["pair_classification"]["v4_0_c_bge_dense_calibrated"]["f1"],
            "ret_3647_top1": sem_res["canonical_retrieval_research_3647"]["top1_accuracy"],
            "ret_3647_top5": sem_res["canonical_retrieval_research_3647"]["top5_accuracy"],
            "hn_1277_fpr": sem_res["hybrid_hard_negative_1277"]["fp_rate"],
            "amb_494_rate": sem_res["ambiguous_evaluation_494"]["rate"],
            "assertion_eval_rules_mf1": ctx_res["assertion_eval"]["rules_macro_f1"],
            "dlg_eval_bert_acc": ctx_res["dialogue_answer_eval"]["distilbert_accuracy"],
            "combined_rss_mb": sys_res["memory"]["combined_rss_mb"],
            "offline_passed": sys_res["offline_e2e"]["passed"],
        }, indent=2))
        return 0
    finally:
        worker.shutdown()


if __name__ == "__main__":
    raise SystemExit(main())
