"""Execute V4.0-C Semantic Matching, Retrieval Indexing, Clinical Context, Dialogue & Attribute experiments."""
from __future__ import annotations

import json
import os
import shutil
import sys
import time
from collections import Counter
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path("S:/SympAkin")
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from nlp.training.utilities.wdac_compat import ensure_regex_compat

ensure_regex_compat()
os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"

import numpy as np
from sklearn.metrics import accuracy_score, f1_score

from nlp.context.context_resolver import resolve_entity_context
from nlp.dialogue.answer_parser import parse_structured_answer
from nlp.models.registry.nlp_registry import register_nlp_model
from nlp.models.semantic_matching.retrieval_index import (
    LocalBiEncoder,
    LocalDenseRetrievalIndex,
    load_terminology_entries,
)
from nlp.training.trainers.train_context_and_dialogue import (
    ASSERTION_LABELS,
    ANSWER_LABELS,
    EXPERIENCER_LABELS,
    TEMPORALITY_LABELS,
    load_answer_examples,
    load_context_cue_examples,
    train_multitask_context_model,
    train_sequence_classifier,
    train_tfidf_linear_baseline,
)
from nlp.training.trainers.train_semantic_biencoder import (
    load_semantic_splits,
    train_and_evaluate_biencoder,
)

PRETRAINED_ROOT = PROJECT_ROOT / "artifacts" / "nlp_v4_0_c" / "pretrained"
PRETRAINED_MANIFEST = PROJECT_ROOT / "artifacts" / "nlp_v4_0_c" / "manifests" / "pretrained_models_manifest.json"
CKPT_ROOT = PROJECT_ROOT / "artifacts" / "nlp_v4_0_c" / "checkpoints"
SELECTED_ROOT = PROJECT_ROOT / "artifacts" / "nlp_v4_0_c" / "selected_models"


def run_semantic_stage(pre_map: dict[str, Any]) -> dict[str, Any]:
    sem_path = PROJECT_ROOT / "nlp" / "data" / "semantic_pairs" / "semantic_pairs_remediated_v4_0_c.jsonl"
    splits = load_semantic_splits(sem_path)
    log_dir = PROJECT_ROOT / "nlp" / "experiments" / "semantic_matching" / "logs"

    runs = [
        train_and_evaluate_biencoder(
            run_name="all_minilm_l6_v2_ft",
            pretrained_dir=PRETRAINED_ROOT / "all-MiniLM-L6-v2",
            splits=splits,
            output_dir=CKPT_ROOT / "semantic" / "all_minilm_l6_v2_ft",
            log_dir=log_dir,
            epochs=2,
            batch_size=64,
            lr=3e-5,
            seed=42,
        ),
        train_and_evaluate_biencoder(
            run_name="bge_small_en_v1_5_ft",
            pretrained_dir=PRETRAINED_ROOT / "bge-small-en-v1.5",
            splits=splits,
            output_dir=CKPT_ROOT / "semantic" / "bge_small_en_v1_5_ft",
            log_dir=log_dir,
            epochs=2,
            batch_size=64,
            lr=3e-5,
            seed=42,
        ),
    ]

    best = max(runs, key=lambda r: (r["finetuned_validation"]["pr_auc"], -r["finetuned_validation"]["hard_negative_fp_rate"]))
    sel_dir = SELECTED_ROOT / "semantic_encoder"
    if sel_dir.exists():
        shutil.rmtree(sel_dir)
    shutil.copytree(Path(best["output_dir"]), sel_dir)

    base_alias = Path(best["pretrained_dir"]).name
    base_info = pre_map.get(base_alias, {})
    register_nlp_model(
        sel_dir,
        {
            "model_id": f"sympakin_semantic_{best['run_name']}",
            "task": "semantic_matching_and_retrieval",
            "architecture": f"{base_alias}-siamese-biencoder",
            "model_version": "4.0.0-c",
            "base_model_id": base_info.get("repo_id", base_alias),
            "base_model_revision": base_info.get("commit_sha", "local"),
            "training_dataset_version": "SYMPAKIN_NLP_DATA_V4_0_C_REMEDIATED",
            "training_data_license_tier": "RESEARCH_ONLY_CHV_AND_CURATED_SYNONYMS",
            "training_configuration": {
                "epochs": 2,
                "batch_size": 64,
                "lr": 3e-5,
                "hard_negative_oversample": 6,
                "train_pairs": len(splits["train"]),
                "cal_pairs": len(splits["calibration"]),
                "val_pairs": len(splits["validation"]),
            },
            "training_seed": 42,
            "validation_metrics": best["finetuned_validation"],
            "hardware_requirements": {
                "cpu_compatible": True,
                "gpu_recommended": True,
                "peak_training_vram_mb": best["peak_vram_mb"],
            },
            "inference_latency_ms": "PENDING_BENCHMARK",
            "known_limitations": [
                "Hard negative false positives require top1-vs-top2 margin abstention & explicit symptom clarification.",
                "Never replaces clinical disambiguation for confusable pairs (e.g., dizziness vs vertigo).",
            ],
            "deployment_eligibility": "RESEARCH_AND_INTERNAL_BENCHMARK_ONLY",
            "independent_evaluation_status": "NOT_RUN_RESERVED_FOR_V4_0_E",
        },
    )

    # Build license-isolated Local Dense Retrieval Indexes using selected semantic encoder
    encoder = LocalBiEncoder(sel_dir, max_length=64)
    symp_cache = PROJECT_ROOT / "nlp" / "data" / "terminology" / "symptom_lexicon_v4_0_c_cache.jsonl"
    chv_cache = PROJECT_ROOT / "nlp" / "data" / "terminology" / "consumer_health_terms_v4_0_c_cache.jsonl"
    opt_th = float(best["calibration"]["optimal_cosine_threshold"])

    index_reports: dict[str, Any] = {}
    for tier, idx_name in [("unrestricted", "retrieval_index_unrestricted"), ("research_only", "retrieval_index_research")]:
        t0 = time.perf_counter()
        entries = load_terminology_entries(
            symp_cache,
            consumer_cache_jsonl=chv_cache if tier == "research_only" else None,
            license_filter=tier,
            max_research_consumer_terms=30000,
        )
        vecs = encoder.encode([e["surface_text"] for e in entries], batch_size=256)
        build_sec = round(time.perf_counter() - t0, 2)
        idx_obj = LocalDenseRetrievalIndex(vecs, entries, encoder=encoder, similarity_threshold=opt_th, margin_threshold=0.03)
        idx_dir = SELECTED_ROOT / idx_name
        man = idx_obj.save(
            idx_dir,
            extra_manifest={
                "license_tier": tier,
                "encoder_model_id": f"sympakin_semantic_{best['run_name']}",
                "build_seconds": build_sec,
            },
        )
        index_reports[idx_name] = man

    # Benchmark retrieval recall@K & MRR on validation POSITIVE_EQUIVALENT pairs against research index
    # (filtering cleanly so text_a queries retrieve canonical text_b or synonyms in top-K)
    res_idx = LocalDenseRetrievalIndex.load(SELECTED_ROOT / "retrieval_index_research", encoder=encoder)
    val_pos = [r for r in splits["validation"] if r["pair_type"] == "POSITIVE_EQUIVALENT"][:500]
    t_q = time.perf_counter()
    q_res = res_idx.query([r["text_a"] for r in val_pos], top_k=5)
    q_ms = round(((time.perf_counter() - t_q) * 1000.0) / max(1, len(val_pos)), 3)

    top1_hit = top3_hit = top5_hit = abstained = 0
    mrr_sum = 0.0
    for r, qr in zip(val_pos, q_res):
        if qr["abstain"]:
            abstained += 1
        target_b = r["text_b"].strip().lower()
        target_a = r["text_a"].strip().lower()
        # Exact surface self-match excluded; look for concept match with normalized candidate
        found_rank = None
        for rank_i, hit in enumerate(qr["top_k"], start=1):
            cand = hit["surface_text"].strip().lower()
            can_nm = hit["canonical_name"].strip().lower()
            if cand == target_b or can_nm == target_b or target_b in cand or cand in target_b:
                found_rank = rank_i
                break
        if found_rank is not None:
            mrr_sum += 1.0 / found_rank
            if found_rank == 1:
                top1_hit += 1
            if found_rank <= 3:
                top3_hit += 1
            if found_rank <= 5:
                top5_hit += 1

    # Check ambiguous pairs validation+calibration behavior (never evaluation!)
    amb_rows = [
        json.loads(ln)
        for ln in (PROJECT_ROOT / "nlp" / "data" / "semantic_pairs" / "ambiguous_pairs_cache.jsonl").open("r", encoding="utf-8")
    ]
    amb_val = [r for r in amb_rows if r.get("split") in ("validation", "calibration")][:100]
    amb_res = res_idx.query([r["ambiguous_term"] for r in amb_val], top_k=5)
    amb_flagged = sum(1 for ar in amb_res if ar["abstain"] or ar["needs_clarification"])

    retrieval_benchmark = {
        "queries_evaluated": len(val_pos),
        "top1_recall": round(top1_hit / max(1, len(val_pos)), 4),
        "top3_recall": round(top3_hit / max(1, len(val_pos)), 4),
        "top5_recall": round(top5_hit / max(1, len(val_pos)), 4),
        "mrr_at_5": round(mrr_sum / max(1, len(val_pos)), 4),
        "abstain_rate_on_val_positives": round(abstained / max(1, len(val_pos)), 4),
        "mean_query_latency_ms": q_ms,
        "ambiguous_val_checked": len(amb_val),
        "ambiguous_flagged_for_clarification_or_abstain": amb_flagged,
    }

    payload = {
        "selected_run": best["run_name"],
        "runs": runs,
        "indexes": index_reports,
        "retrieval_benchmark": retrieval_benchmark,
    }
    out_p = PROJECT_ROOT / "nlp" / "experiments" / "semantic_matching" / "semantic_experiments_summary.json"
    out_p.parent.mkdir(parents=True, exist_ok=True)
    out_p.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return payload


def run_context_and_dialogue_stage(pre_map: dict[str, Any]) -> dict[str, Any]:
    ctx_path = PROJECT_ROOT / "nlp" / "data" / "training" / "clinical_context_remediated_v4_0_c.jsonl"
    ctx_splits = load_context_cue_examples(ctx_path)
    log_dir = PROJECT_ROOT / "nlp" / "experiments" / "context" / "logs"

    # 1. Evaluate V4.0-B Deterministic Rules on validation weak cues
    val_rows = ctx_splits["validation"]
    rule_ass, rule_exp, rule_tmp = [], [], []
    for item in val_rows:
        res = resolve_entity_context(item["full_text"], item["start"], item["end"], item["entity_text"])
        ra = res.get("assertion", "PRESENT")
        re_ = res.get("experiencer", "PATIENT")
        rt = res.get("temporality", "CURRENT")
        rule_ass.append(ra if ra in ASSERTION_LABELS else "UNCERTAIN")
        rule_exp.append(re_ if re_ in EXPERIENCER_LABELS else "PATIENT")
        rule_tmp.append(rt if rt in TEMPORALITY_LABELS else "CURRENT")

    rule_baseline = {
        "assertion_accuracy": round(float(accuracy_score([x["assertion"] for x in val_rows], rule_ass)), 4),
        "assertion_macro_f1": round(float(f1_score([x["assertion"] for x in val_rows], rule_ass, average="macro", zero_division=0)), 4),
        "experiencer_accuracy": round(float(accuracy_score([x["experiencer"] for x in val_rows], rule_exp)), 4),
        "experiencer_macro_f1": round(float(f1_score([x["experiencer"] for x in val_rows], rule_exp, average="macro", zero_division=0)), 4),
        "temporality_accuracy": round(float(accuracy_score([x["temporality"] for x in val_rows], rule_tmp)), 4),
        "temporality_macro_f1": round(float(f1_score([x["temporality"] for x in val_rows], rule_tmp, average="macro", zero_division=0)), 4),
    }

    # 2. Independent TF-IDF + LogisticRegression & DistilBERT sequence models for Assertion/Exp/Temp
    context_results: dict[str, Any] = {"v4_0_b_rules": rule_baseline, "independent_models": {}}
    distil_dir = PRETRAINED_ROOT / "distilbert-base-uncased"
    for field, lbls in [("assertion", ASSERTION_LABELS), ("experiencer", EXPERIENCER_LABELS), ("temporality", TEMPORALITY_LABELS)]:
        l2i = {l: i for i, l in enumerate(lbls)}
        tr_x = [r["window_text"] for r in ctx_splits["train"]]
        tr_y = [l2i[r[field]] for r in ctx_splits["train"]]
        cal_x = [r["window_text"] for r in ctx_splits["calibration"]]
        cal_y = [l2i[r[field]] for r in ctx_splits["calibration"]]
        val_x = [r["window_text"] for r in ctx_splits["validation"]]
        val_y = [l2i[r[field]] for r in ctx_splits["validation"]]

        tfidf_res = train_tfidf_linear_baseline(
            tr_x, tr_y, val_x, val_y, cal_x, cal_y, lbls, CKPT_ROOT / "context" / f"tfidf_{field}"
        )
        bert_res = train_sequence_classifier(
            run_name=f"distilbert_{field}",
            pretrained_dir=distil_dir,
            train_texts=tr_x, train_y=tr_y,
            cal_texts=cal_x, cal_y=cal_y,
            val_texts=val_x, val_y=val_y,
            labels=lbls,
            output_dir=CKPT_ROOT / "context" / f"distilbert_{field}",
            log_dir=log_dir,
            epochs=3,
            batch_size=32,
            lr=3e-5,
            seed=42,
        )
        context_results["independent_models"][field] = {"tfidf_linear": tfidf_res, "distilbert": bert_res}

    # 3. Multi-Task Joint DistilBERT ablation (3 context heads sharing 1 encoder)
    mt_res = train_multitask_context_model(
        pretrained_dir=distil_dir,
        ctx_splits=ctx_splits,
        output_dir=CKPT_ROOT / "context" / "multitask_distilbert",
        log_dir=log_dir,
        epochs=4,
        batch_size=32,
        seed=42,
    )
    context_results["multitask_distilbert"] = mt_res

    # Register Assertion model in selected_models/clinical_context_assertion
    sel_ctx = SELECTED_ROOT / "clinical_context_assertion"
    if sel_ctx.exists():
        shutil.rmtree(sel_ctx)
    shutil.copytree(CKPT_ROOT / "context" / "distilbert_assertion", sel_ctx)
    base_info = pre_map.get("distilbert-base-uncased", {})
    register_nlp_model(
        sel_ctx,
        {
            "model_id": "sympakin_context_assertion_distilbert",
            "task": "clinical_assertion_classification",
            "architecture": "distilbert-base-uncased-sequence-classification",
            "model_version": "4.0.0-c",
            "base_model_id": base_info.get("repo_id", "distilbert-base-uncased"),
            "base_model_revision": base_info.get("commit_sha", "local"),
            "training_dataset_version": "SYMPAKIN_NLP_DATA_V4_0_C_REMEDIATED",
            "training_data_license_tier": "UNRESTRICTED_SIMULATED_DIALOGUE_WEAK_LABELS",
            "training_configuration": {"epochs": 3, "batch_size": 32, "lr": 3e-5, "train_cues": len(ctx_splits["train"])},
            "training_seed": 42,
            "validation_metrics": context_results["independent_models"]["assertion"]["distilbert"],
            "hardware_requirements": {"cpu_compatible": True, "gpu_recommended": True},
            "inference_latency_ms": "PENDING_BENCHMARK",
            "known_limitations": [
                "Trained strictly on LOCAL_WEAK_SUPERVISION_1.0.0 cues; metrics measure agreement with weak labels rather than gold clinician judgment.",
                "Rule-based NegEx clause guards remain mandatory in hybrid safety validation.",
            ],
            "deployment_eligibility": "RESEARCH_AND_INTERNAL_BENCHMARK_ONLY",
            "independent_evaluation_status": "NOT_RUN_RESERVED_FOR_V4_0_E",
        },
    )

    # 4. Dialogue Answer Understanding (Q + A -> POSITIVE_OR_INFORMATIVE / NEGATIVE_ANSWER / UNCERTAIN)
    ans_path = PROJECT_ROOT / "nlp" / "data" / "dialogue" / "answer_understanding_remediated_v4_0_c.jsonl"
    ans_splits = load_answer_examples(ans_path)
    ans_log = PROJECT_ROOT / "nlp" / "experiments" / "dialogue" / "logs"

    # Rule baseline via V4.0-B AnswerParser
    rule_ans_preds = []
    for item in ans_splits["validation"]:
        parsed = parse_structured_answer(item["patient_response"])
        ps = parsed.presence_status
        if ps == "ABSENT":
            rule_ans_preds.append("NEGATIVE_ANSWER")
        elif ps in ("UNCERTAIN", "UNKNOWN"):
            rule_ans_preds.append("UNCERTAIN")
        else:
            rule_ans_preds.append("POSITIVE_OR_INFORMATIVE")

    a2i = {l: i for i, l in enumerate(ANSWER_LABELS)}
    val_ans_y = [a2i[x["label"]] for x in ans_splits["validation"]]
    rule_ans_y = [a2i[x] for x in rule_ans_preds]
    ans_rule_metrics = {
        "model_type": "V4_0_B_ANSWER_PARSER_RULES",
        "accuracy": round(float(accuracy_score(val_ans_y, rule_ans_y)), 4),
        "macro_f1": round(float(f1_score(val_ans_y, rule_ans_y, average="macro", zero_division=0)), 4),
        "weighted_f1": round(float(f1_score(val_ans_y, rule_ans_y, average="weighted", zero_division=0)), 4),
    }

    tr_ans_x = [r["combined_text"] for r in ans_splits["train"]]
    tr_ans_y = [a2i[r["label"]] for r in ans_splits["train"]]
    cal_ans_x = [r["combined_text"] for r in ans_splits["calibration"]]
    cal_ans_y = [a2i[r["label"]] for r in ans_splits["calibration"]]
    val_ans_x = [r["combined_text"] for r in ans_splits["validation"]]

    ans_tfidf = train_tfidf_linear_baseline(
        tr_ans_x, tr_ans_y, val_ans_x, val_ans_y, cal_ans_x, cal_ans_y, ANSWER_LABELS, CKPT_ROOT / "dialogue" / "tfidf_answer"
    )
    ans_bert = train_sequence_classifier(
        run_name="distilbert_answer",
        pretrained_dir=distil_dir,
        train_texts=tr_ans_x, train_y=tr_ans_y,
        cal_texts=cal_ans_x, cal_y=cal_ans_y,
        val_texts=val_ans_x, val_y=val_ans_y,
        labels=ANSWER_LABELS,
        output_dir=CKPT_ROOT / "dialogue" / "distilbert_answer",
        log_dir=ans_log,
        epochs=2,
        batch_size=32,
        lr=3e-5,
        seed=42,
    )

    sel_ans = SELECTED_ROOT / "dialogue_answer"
    if sel_ans.exists():
        shutil.rmtree(sel_ans)
    shutil.copytree(CKPT_ROOT / "dialogue" / "distilbert_answer", sel_ans)
    register_nlp_model(
        sel_ans,
        {
            "model_id": "sympakin_dialogue_answer_distilbert",
            "task": "dialogue_answer_understanding",
            "architecture": "distilbert-base-uncased-sequence-classification",
            "model_version": "4.0.0-c",
            "base_model_id": base_info.get("repo_id", "distilbert-base-uncased"),
            "base_model_revision": base_info.get("commit_sha", "local"),
            "training_dataset_version": "SYMPAKIN_NLP_DATA_V4_0_C_REMEDIATED",
            "training_data_license_tier": "UNRESTRICTED_DIALOGUE_WEAK_LABELS",
            "training_configuration": {"epochs": 2, "batch_size": 32, "lr": 3e-5, "train_examples": len(ans_splits["train"])},
            "training_seed": 42,
            "validation_metrics": ans_bert,
            "hardware_requirements": {"cpu_compatible": True, "gpu_recommended": True},
            "inference_latency_ms": "PENDING_BENCHMARK",
            "known_limitations": [
                "Trained on LOCAL_WEAK_SUPERVISION_1.0.0 labels over heterogeneous dialogue turns; not clinically validated.",
            ],
            "deployment_eligibility": "RESEARCH_AND_INTERNAL_BENCHMARK_ONLY",
            "independent_evaluation_status": "NOT_RUN_RESERVED_FOR_V4_0_E",
        },
    )

    # 5. Clinical Attributes Feasibility Assessment (small 890-doc weak set -> assess & retain rules cleanly)
    attr_path = PROJECT_ROOT / "nlp" / "data" / "training" / "clinical_attribute_remediated_v4_0_c.jsonl"
    attr_rows = [json.loads(ln) for ln in attr_path.open("r", encoding="utf-8")]
    attr_counts = Counter()
    val_attr_docs = 0
    for r in attr_rows:
        sp = r.get("corrected_split")
        if sp == "validation":
            val_attr_docs += 1
        if sp in ("train", "calibration", "validation"):
            for a in r.get("attributes", []):
                attr_counts[a.get("label", "UNKNOWN")] += 1

    attribute_feasibility = {
        "total_train_docs": sum(1 for r in attr_rows if r.get("corrected_split") == "train"),
        "total_val_docs": val_attr_docs,
        "weak_attribute_label_counts": dict(attr_counts),
        "recommendation": "RETAIN_V4_0_B_DETERMINISTIC_ATTRIBUTE_RULES",
        "rationale": (
            "Zero human-annotated attribute records exist locally (only 890 weak documents across multiple sparse "
            "attribute classes). Deterministic severity/duration/onset/frequency/measurement regex+unit extractors "
            "prevent hallucinated numeric values and remain preferred until human-reviewed attribute data is curated."
        ),
    }

    combined = {
        "note": "All context and answer validation metrics reflect agreement with LOCAL_WEAK_SUPERVISION_1.0.0 labels on leakage-remediated splits.",
        "context": context_results,
        "dialogue_answer": {
            "train_count": len(ans_splits["train"]),
            "cal_count": len(ans_splits["calibration"]),
            "val_count": len(ans_splits["validation"]),
            "v4_0_b_rules": ans_rule_metrics,
            "tfidf_linear": ans_tfidf,
            "distilbert": ans_bert,
        },
        "attribute_feasibility": attribute_feasibility,
    }
    ctx_out = PROJECT_ROOT / "nlp" / "experiments" / "context" / "context_and_dialogue_summary.json"
    ctx_out.parent.mkdir(parents=True, exist_ok=True)
    ctx_out.write_text(json.dumps(combined, indent=2), encoding="utf-8")
    return combined


def main() -> int:
    pre_man = json.loads(PRETRAINED_MANIFEST.read_text(encoding="utf-8"))
    pre_map = {m["alias"]: m for m in pre_man["models"]}
    sem_summary_path = PROJECT_ROOT / "nlp" / "experiments" / "semantic_matching" / "semantic_experiments_summary.json"
    if "--context-only" in sys.argv and sem_summary_path.exists():
        sem_res = json.loads(sem_summary_path.read_text(encoding="utf-8"))
    else:
        sem_res = run_semantic_stage(pre_map)
    ctx_res = run_context_and_dialogue_stage(pre_map)
    print(json.dumps({
        "semantic_selected": sem_res["selected_run"],
        "retrieval_top1": sem_res["retrieval_benchmark"]["top1_recall"],
        "retrieval_top5": sem_res["retrieval_benchmark"]["top5_recall"],
        "assertion_bert_mf1": ctx_res["context"]["independent_models"]["assertion"]["distilbert"]["macro_f1"],
        "answer_bert_mf1": ctx_res["dialogue_answer"]["distilbert"]["macro_f1"],
    }, indent=2), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
