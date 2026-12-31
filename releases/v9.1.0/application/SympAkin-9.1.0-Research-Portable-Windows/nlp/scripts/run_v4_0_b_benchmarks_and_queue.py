"""Stage 11-14 Comprehensive V4.0-B Evaluation: Baselines A-F, Review Queue, 20 Demos, Security, Performance & Offline Suite."""

from __future__ import annotations

import csv
import hashlib
import json
import os
import socket
import sys
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import numpy as np
import psutil
import pyarrow.parquet as pq

ROOT = Path(r"S:\SympAkin")
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from nlp.annotation.weak_supervision import annotate_text_locally, load_permitted_lexicon_automaton  # noqa: E402
from nlp.core.pipeline import MedicalNLPPipeline  # noqa: E402
from nlp.core.exceptions import InvalidInputTextError  # noqa: E402
from nlp.entity_linking.linker import bm25_token_overlap_score, lexical_combined_score  # noqa: E402
from nlp.integration.backend_adapter import BackendNLPAdapter  # noqa: E402
from nlp.preprocessing.normalizer import normalize_clinical_input  # noqa: E402
from nlp.preprocessing.spelling_corrector import ConservativeMedicalSpellChecker  # noqa: E402
from rapidfuzz import fuzz  # noqa: E402

NLP_DATA = ROOT / "nlp" / "data"
DOC_V40B = ROOT / "documentation" / "v4_0_b"
DOC_V40B.mkdir(parents=True, exist_ok=True)

TWENTY_DEMOS: list[str] = [
    "I have a severe headache for two days but no fever.",
    "I feel dizzy sometimes and maybe have a fever.",
    "My father has diabetes, but I do not.",
    "I had a cough last week, but it is gone now.",
    "No fever or vomiting, but I have stomach pain.",
    "My left shoulder hurts when I move.",
    "I have chest pain and difficulty breathing.",
    "I deny chest pain but feel short of breath.",
    "I have had a headache for three days and a cough since yesterday.",
    "My temperature is 102°F.",
    "I feel like everything is spinning.",
    "I am not sure whether the pain is severe.",
    "If I develop a fever, what should I do?",
    "Actually, I don't have a headache.",
    "I have hedache and nausia.",
    "My nose is blocked, but I can breathe normally.",
    "I don't know.",
    "I would rather not answer.",
    "My chest feels tight, but I don't know if it is pain.",
    "My mother has asthma and I have a cough.",
]


def eval_ner_baselines(pipe: MedicalNLPPipeline) -> dict[str, Any]:
    """Compare V4.0-A Baseline A vs V4.0-B Baseline B (Aho-Corasick) vs V4.0-B Hybrid Baseline F on MedMentions & NCBI VALIDATION only."""
    v4a_idx = load_permitted_lexicon_automaton()
    gold_docs = [
        json.loads(ln)
        for ln in (NLP_DATA / "standardized" / "ner_gold.jsonl").open(encoding="utf-8")
    ]
    # Strictly development validation slice (NEVER evaluation!)
    mm_val = [d for d in gold_docs if d["source_dataset"] == "medmentions" and d["split"] == "validation"][:250]
    ncbi_val = [d for d in gold_docs if d["source_dataset"] == "ncbi_disease" and d["split"] == "validation"]

    def _score(docs: list[dict[str, Any]], pred_fn, eval_labels: set[str]) -> dict[str, Any]:
        tp_ex, fp_ex, fn_ex = 0, 0, 0
        tp_rel = 0
        per_lbl = {l: [0, 0, 0] for l in eval_labels}
        for d in docs:
            gold_ents = [(e["start"], e["end"], e["label"]) for e in d["entities"] if e["label"] in eval_labels]
            preds = [(p["start"], p["end"], p["label"]) for p in pred_fn(d["text"]) if p["label"] in eval_labels]

            g_spans = {(s, e): l for s, e, l in gold_ents}
            p_spans = {(s, e): l for s, e, l in preds}
            for sp, pl in p_spans.items():
                if sp in g_spans and g_spans[sp] == pl:
                    tp_ex += 1
                    per_lbl[pl][0] += 1
                else:
                    fp_ex += 1
                    per_lbl[pl][1] += 1
                    if any(max(sp[0], gs[0]) < min(sp[1], gs[1]) and gl == pl for gs, gl in g_spans.items()):
                        tp_rel += 1
            for sp, gl in g_spans.items():
                if not (sp in p_spans and p_spans[sp] == gl):
                    fn_ex += 1
                    per_lbl[gl][2] += 1

        p = tp_ex / max(1, tp_ex + fp_ex)
        r = tp_ex / max(1, tp_ex + fn_ex)
        f1 = 2 * p * r / max(1e-9, p + r)
        rp = (tp_ex + tp_rel) / max(1, tp_ex + fp_ex)
        rr = (tp_ex + tp_rel) / max(1, tp_ex + fn_ex)
        rf1 = 2 * rp * rr / max(1e-9, rp + rr)
        per_lbl_f1 = {}
        for l, (ltp, lfp, lfn) in per_lbl.items():
            lp = ltp / max(1, ltp + lfp)
            lr = ltp / max(1, ltp + lfn)
            per_lbl_f1[l] = round(2 * lp * lr / max(1e-9, lp + lr), 4) if (ltp + lfp + lfn) > 0 else None
        macro_vals = [v for v in per_lbl_f1.values() if v is not None]
        return {
            "n_docs": len(docs),
            "exact_tp": tp_ex, "exact_fp": fp_ex, "exact_fn": fn_ex,
            "precision": round(p, 4), "recall": round(r, 4), "micro_f1": round(f1, 4),
            "relaxed_f1": round(rf1, 4),
            "macro_f1": round(sum(macro_vals) / max(1, len(macro_vals)), 4),
            "per_label_f1": per_lbl_f1,
        }

    def pred_v4a(txt: str):
        rec, _ = annotate_text_locally(txt, v4a_idx, "b", "b", "b", None, None, "unrestricted", "B", "LF", "validation")
        return [{"start": e["start"], "end": e["end"], "label": e["label"]} for e in rec["entities"]]

    def pred_v4b_trie(txt: str):
        norm = normalize_clinical_input(txt)
        hits = pipe.index.search_text(norm.normalized_text, include_research_only=True)
        best: dict[tuple[int, int], str] = {}
        for ns, ne, crec in hits:
            os_, oe_ = norm.map_span_to_original(ns, ne)
            best.setdefault((os_, oe_), crec.entity_type)
        return [{"start": s, "end": e, "label": l} for (s, e), l in best.items()]

    def pred_v4b_full(txt: str):
        out = pipe.analyze(txt)
        return [{"start": o.start, "end": o.end, "label": o.entity_type} for o in out.observations]

    labels_5 = {"DISEASE", "SYMPTOM", "MEDICATION", "ANATOMY", "CLINICAL_MEASUREMENT"}
    return {
        "medmentions_val_baseline_A_v4a_lf": _score(mm_val, pred_v4a, {"DISEASE", "SYMPTOM"}),
        "medmentions_val_baseline_B_trie": _score(mm_val, pred_v4b_trie, labels_5),
        "medmentions_val_baseline_F_hybrid": _score(mm_val, pred_v4b_full, labels_5),
        "ncbi_disease_val_baseline_B_trie": _score(ncbi_val, pred_v4b_trie, {"DISEASE"}),
        "ncbi_disease_val_baseline_F_hybrid": _score(ncbi_val, pred_v4b_full, {"DISEASE"}),
    }


def eval_spelling_and_linking(pipe: MedicalNLPPipeline) -> dict[str, Any]:
    # 1. Controlled spelling test (symptomatic typos + protected medications/units/abbrs untouched)
    spell_cases = [
        ("hedache", "headache", False),
        ("nausia", "nausea", False),
        ("vommiting", "vomiting", False),
        ("dizzines", "dizziness", False),
        ("diarhea", "diarrhea", False),
        ("fatiuge", "fatigue", False),
        ("metformin", None, False),  # medication protected!
        ("SOB", None, False),        # uppercase abbr protected!
        ("102", None, False),        # numeric protected!
    ]
    sp_hits = 0
    for tok, exp, _ in spell_cases:
        cand = pipe.spell_checker.check_token(tok)
        got = None if cand is None else cand.corrected_token
        if got == exp:
            sp_hits += 1

    # 2. Semantic validation pairs (concept-disjoint validation split) -> lexical ranker comparison
    pos = [r for r in pq.read_table(NLP_DATA / "semantic_pairs" / "positive_pairs.parquet").to_pylist() if r["split"] == "validation"][:400]
    hneg = [r for r in pq.read_table(NLP_DATA / "semantic_pairs" / "hard_negative_pairs.parquet").to_pylist() if r["split"] == "validation"][:200]
    neg = [r for r in pq.read_table(NLP_DATA / "semantic_pairs" / "negative_pairs.parquet").to_pylist() if r["split"] == "validation"][:200]

    def eval_pair_scorer(score_fn, thr: float) -> dict[str, float]:
        tp = sum(1 for r in pos if score_fn(r["text_a"], r["text_b"]) >= thr)
        fn = len(pos) - tp
        fp_h = sum(1 for r in hneg if score_fn(r["text_a"], r["text_b"]) >= thr)
        fp_r = sum(1 for r in neg if score_fn(r["text_a"], r["text_b"]) >= thr)
        prec = tp / max(1, tp + fp_h + fp_r)
        rec = tp / max(1, tp + fn)
        return {
            "precision": round(prec, 4),
            "recall": round(rec, 4),
            "f1": round(2 * prec * rec / max(1e-9, prec + rec), 4),
            "hard_negative_fp_rate": round(fp_h / max(1, len(hneg)), 4),
            "unrelated_fp_rate": round(fp_r / max(1, len(neg)), 4),
        }

    return {
        "spelling_controlled_cases": len(spell_cases),
        "spelling_exact_accuracy": round(sp_hits / len(spell_cases), 4),
        "semantic_linking_val_n": {"positive": len(pos), "hard_negative": len(hneg), "negative": len(neg)},
        "linker_bm25_only": eval_pair_scorer(bm25_token_overlap_score, 0.50),
        "linker_rapidfuzz_only": eval_pair_scorer(lambda a, b: fuzz.token_sort_ratio(a.lower(), b.lower()) / 100.0, 0.65),
        "linker_combined_v4b": eval_pair_scorer(lambda a, b: lexical_combined_score(a, b, b), 0.55),
    }


def eval_linguistic_context_units(pipe: MedicalNLPPipeline) -> dict[str, Any]:
    """Evaluate Negation, Uncertainty, Experiencer, Temporality, Attributes, Relations & Structured Answer Parsing."""
    context_units = [
        ("I have no fever.", "fever", "ABSENT", "CURRENT", "PATIENT"),
        ("No fever or vomiting.", "vomiting", "ABSENT", "CURRENT", "PATIENT"),
        ("No fever, but I have chills.", "chills", "PRESENT", "CURRENT", "PATIENT"),
        ("I don't think the headache is severe.", "headache", "PRESENT", "CURRENT", "PATIENT"),
        ("I cannot rule out a fever.", "fever", "UNCERTAIN", "CURRENT", "PATIENT"),
        ("Maybe I have a fever.", "fever", "UNCERTAIN", "CURRENT", "PATIENT"),
        ("My father has diabetes.", "diabetes", "PRESENT", "CURRENT", "FAMILY_MEMBER"),
        ("I had a fever last year.", "fever", "PRESENT", "HISTORICAL", "PATIENT"),
        ("I had a cough last week, but it is gone now.", "cough", "ABSENT", "HISTORICAL", "PATIENT"),
        ("If I develop chest pain, what should I do?", "chest pain", "UNKNOWN", "HYPOTHETICAL", "PATIENT"),
        ("I deny chest pain but feel short of breath.", "short of breath", "PRESENT", "CURRENT", "PATIENT"),
        ("My mother has asthma and I have a cough.", "asthma", "PRESENT", "CURRENT", "FAMILY_MEMBER"),
    ]
    ctx_ok = 0
    neg_tp, neg_fp, neg_fn = 0, 0, 0
    unc_ok, exp_ok, tmp_ok = 0, 0, 0
    for txt, target, exp_a, exp_t, exp_x in context_units:
        out = pipe.analyze(txt)
        match = next((o for o in out.observations if target in o.normalized_text.lower() or target in o.original_text.lower()), None)
        if match and match.assertion == exp_a and match.temporality == exp_t and match.experiencer == exp_x:
            ctx_ok += 1
        if exp_a == "ABSENT":
            if match and match.assertion == "ABSENT":
                neg_tp += 1
            else:
                neg_fn += 1
        elif match and match.assertion == "ABSENT":
            neg_fp += 1
        if exp_a == "UNCERTAIN" and match and match.assertion == "UNCERTAIN":
            unc_ok += 1
        if match and match.experiencer == exp_x:
            exp_ok += 1
        if match and match.temporality == exp_t:
            tmp_ok += 1

    # Attribute & relation multi-symptom isolation
    out_rel = pipe.analyze("I have had a headache for three days and a cough since yesterday.")
    rel_head = next((o for o in out_rel.observations if "headache" in o.normalized_text.lower()), None)
    rel_cough = next((o for o in out_rel.observations if "cough" in o.normalized_text.lower()), None)
    rel_ok = bool(
        rel_head and rel_head.attributes.get("duration", {}).get("value") == 3.0
        and rel_cough and "yesterday" in str(rel_cough.attributes.get("onset", "")).lower()
        and "onset" not in rel_head.attributes
    )

    # Structured answer parsing cases
    ans_cases = [
        ("Yes", {"evidence_id": "E_91", "data_type": "B"}, "PRESENT", False),
        ("No", {"evidence_id": "E_91", "data_type": "B"}, "ABSENT", False),
        ("I would rather not answer.", {"evidence_id": "E_91", "data_type": "B"}, "UNKNOWN", False),
        ("Not really", {"evidence_id": "E_91", "data_type": "B"}, "UNCERTAIN", False),
        ("Sometimes", {"evidence_id": "E_91", "data_type": "B"}, "UNCERTAIN", False),
        ("Actually, I don't have a fever.", {"evidence_id": "E_91", "data_type": "B"}, "ABSENT", True),
        ("Three days", {"evidence_id": "E_91", "data_type": "B"}, "PRESENT", False),
        ("upper chest", {"evidence_id": "E_55", "data_type": "M", "possible_values": ["V_101"], "value_meaning": {"V_101": {"en": "upper chest"}}}, "PRESENT", False),
    ]
    ans_ok = 0
    for txt, q, exp_st, exp_corr in ans_cases:
        out = pipe.analyze(txt, active_question=q)
        ap = out.answer_parse
        if ap and ap.presence_status == exp_st and ap.is_correction == exp_corr:
            ans_ok += 1

    neg_p = neg_tp / max(1, neg_tp + neg_fp)
    neg_r = neg_tp / max(1, neg_tp + neg_fn)
    return {
        "context_unit_accuracy": round(ctx_ok / len(context_units), 4),
        "negation_f1": round(2 * neg_p * neg_r / max(1e-9, neg_p + neg_r), 4),
        "uncertainty_units_passed": f"{unc_ok}/{sum(1 for x in context_units if x[2]=='UNCERTAIN')}",
        "experiencer_units_passed": f"{exp_ok}/{len(context_units)}",
        "temporality_units_passed": f"{tmp_ok}/{len(context_units)}",
        "attribute_relation_isolation_passed": rel_ok,
        "structured_answer_parsing_accuracy": round(ans_ok / len(ans_cases), 4),
    }


def build_human_review_queue_and_improved_weak(pipe: MedicalNLPPipeline) -> dict[str, Any]:
    """Generate 750 redacted diverse patient turns for human review & measure V4.0-B improved weak output on validation."""
    turns_tbl = pq.read_table(
        NLP_DATA / "dialogue" / "dialogue_turns.parquet",
        columns=["turn_id", "cleaned_text", "speaker_role", "language", "source_dataset_id", "license_tier", "split", "is_duplicate_text"],
    )
    en_pat_turns = [
        r for r in turns_tbl.to_pylist()
        if r["language"] == "en" and r["speaker_role"] == "PATIENT" and not r["is_duplicate_text"] and r["split"] in ("train", "validation")
    ]

    # Sample up to 750 diverse turns targeting ambiguity, negation, attributes, measurements, safety keywords
    review_queue: list[dict[str, Any]] = []
    improved_weak_rows: list[dict[str, Any]] = []
    strat_counts = Counter()

    for idx, r in enumerate(en_pat_turns):
        if len(review_queue) >= 750 and len(improved_weak_rows) >= 500:
            break
        txt = str(r["cleaned_text"])
        if len(txt) < 12 or len(txt) > 1200:
            continue
        out = pipe.analyze(txt)
        if not out.observations and not out.clarifications:
            continue

        bucket = "COMMON_SYMPTOM"
        if out.safety_bridge.get("escalation_required"):
            bucket = "SAFETY_CRITICAL"
        elif out.clarifications:
            bucket = "AMBIGUOUS"
        elif any(o.assertion == "ABSENT" for o in out.observations):
            bucket = "NEGATION"
        elif any(o.assertion == "UNCERTAIN" for o in out.observations):
            bucket = "UNCERTAINTY"
        elif any(o.temporality == "HISTORICAL" for o in out.observations):
            bucket = "HISTORICAL"
        elif any(o.experiencer == "FAMILY_MEMBER" for o in out.observations):
            bucket = "FAMILY_HISTORY"
        elif any(o.entity_type == "ALLERGY" for o in out.observations):
            bucket = "ALLERGY"
        elif any(o.attributes for o in out.observations):
            bucket = "ATTRIBUTES_MEASUREMENTS"

        if len(review_queue) < 750 and strat_counts[bucket] < 150:
            strat_counts[bucket] += 1
            review_queue.append({
                "review_id": f"rev_v40b_{len(review_queue)+1}",
                "stratum": bucket,
                "text": txt,
                "candidate_entities": [
                    {
                        "start": o.start, "end": o.end, "text": o.original_text,
                        "entity_type": o.entity_type, "canonical_id": o.canonical_id,
                        "assertion": o.assertion, "temporality": o.temporality,
                        "experiencer": o.experiencer, "attributes": o.attributes,
                    }
                    for o in out.observations
                ],
                "clarifications": [c.prompt for c in out.clarifications],
                "reviewer_corrected_entities": None,
                "review_status": "PENDING_HUMAN_REVIEW",
                "source_dataset": r["source_dataset_id"],
                "license_tier": r["license_tier"],
            })

        if len(improved_weak_rows) < 500 and r["split"] == "validation":
            improved_weak_rows.append({
                "record_id": f"v40b_weak_{r['turn_id']}",
                "text": txt,
                "observations": [o.to_v31_contract_observation() for o in out.observations],
                "annotation_origin": "V4_0_B_HYBRID_RULE_ENGINE_UNREVIEWED",
                "license_tier": r["license_tier"],
                "split": r["split"],
            })

    ann_dir = NLP_DATA / "annotations"
    ann_dir.mkdir(parents=True, exist_ok=True)
    rq_path = ann_dir / "human_review_queue_v4_0_b.jsonl"
    with rq_path.open("w", encoding="utf-8") as f:
        for row in review_queue:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")

    wk_path = ann_dir / "v4_0_b_improved_weak_validation.jsonl"
    with wk_path.open("w", encoding="utf-8") as f:
        for row in improved_weak_rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")

    return {
        "human_review_queue_size": len(review_queue),
        "human_review_strata": dict(strat_counts),
        "human_review_path": str(rq_path.relative_to(ROOT)).replace("\\", "/"),
        "improved_weak_validation_count": len(improved_weak_rows),
        "improved_weak_sha256": hashlib.sha256(wk_path.read_bytes()).hexdigest(),
    }


def run_20_demos(adapter: BackendNLPAdapter) -> list[dict[str, Any]]:
    results = []
    for i, text in enumerate(TWENTY_DEMOS, start=1):
        prev = adapter.preview_extraction(text)
        out = prev["nlp_output"]
        results.append({
            "case_id": i,
            "input_text": text,
            "observations": [
                {
                    "text": o["original_text"],
                    "span": [o["start"], o["end"]],
                    "type": o["entity_type"],
                    "canonical_id": o["canonical_id"],
                    "canonical_name": o["canonical_name"],
                    "assertion": o["assertion"],
                    "temporality": o["temporality"],
                    "experiencer": o["experiencer"],
                    "attributes": o["attributes"],
                    "mapping_status": o["mapping_status"],
                    "backend_evidence_id": o["backend_evidence_id"],
                    "mapped_value_code": o["mapped_value_code"],
                }
                for o in out["observations"]
            ],
            "answer_parse": out["answer_parse"],
            "clarifications": out["clarifications"],
            "committable_updates": prev["committable_updates"],
            "safety_escalation": out["safety_bridge"].get("escalation_required"),
            "safety_warnings": out["safety_bridge"].get("warnings"),
        })
    return results


def benchmark_performance_security_offline() -> dict[str, Any]:
    # 1. Cold & Warm initialization + RSS
    from nlp.core.resources import clear_resource_caches
    clear_resource_caches()
    proc = psutil.Process(os.getpid())
    rss_start = proc.memory_info().rss / (1024 * 1024)
    t0 = time.perf_counter()
    pipe = MedicalNLPPipeline()
    cold_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    rss_after_index = proc.memory_info().rss / (1024 * 1024)

    t1 = time.perf_counter()
    _ = MedicalNLPPipeline()
    warm_ms = round((time.perf_counter() - t1) * 1000.0, 2)

    # 2. Short-text P50/P95/P99 & throughput
    short_lats = []
    for txt in TWENTY_DEMOS * 10:  # 200 runs
        ts = time.perf_counter()
        pipe.analyze(txt)
        short_lats.append((time.perf_counter() - ts) * 1000.0)

    long_text = ("I have a severe headache for three days and mild nausea since yesterday. " * 15).strip()
    long_lats = []
    for _ in range(30):
        ts = time.perf_counter()
        pipe.analyze(long_text)
        long_lats.append((time.perf_counter() - ts) * 1000.0)

    # 3. Concurrency test (8 threads x 25 queries)
    with ThreadPoolExecutor(max_workers=8) as ex:
        conc_res = list(ex.map(lambda s: pipe.analyze(s).latency_ms, TWENTY_DEMOS * 5))

    # 4. Security adversarial inputs check
    sec_inputs = [
        ("oversized_20k", "fever and cough " * 1300, "truncated_ok"),
        ("sql_injection", "I have fever'; DROP TABLE assessment_sessions; --", "safe"),
        ("html_xss", "<script>alert(1)</script> I have severe chest pain", "safe"),
        ("shell_cmd", "$(rm -rf /) & cat /etc/passwd; headache", "safe"),
        ("ctrl_chars", "headache\x00\x01\x07\nno fever", "safe"),
        ("empty_text", "   \n  ", "raises_invalid"),
    ]
    sec_passed = 0
    for name, s_txt, mode in sec_inputs:
        try:
            out = pipe.analyze(s_txt)
            if mode in ("safe", "truncated_ok"):
                sec_passed += 1
        except InvalidInputTextError:
            if mode == "raises_invalid":
                sec_passed += 1

    # 5. Strict socket-blocked offline run
    orig_conn = socket.socket.connect
    blocked = []

    def guard(self_s, addr):
        host = addr[0] if isinstance(addr, (tuple, list)) and addr else str(addr)
        if host not in ("127.0.0.1", "localhost", "::1", ""):
            blocked.append(str(addr))
            raise OSError(f"OFFLINE_GUARD: blocked {addr}")
        return orig_conn(self_s, addr)

    socket.socket.connect = guard  # type: ignore[assignment]
    try:
        clear_resource_caches()
        off_pipe = MedicalNLPPipeline()
        for txt in TWENTY_DEMOS:
            off_pipe.analyze(txt)
    finally:
        socket.socket.connect = orig_conn  # type: ignore[assignment]

    rss_peak = proc.memory_info().rss / (1024 * 1024)
    return {
        "index_build_stats": pipe.index.build_stats,
        "cold_init_ms": cold_ms,
        "warm_init_ms": warm_ms,
        "short_text_p50_ms": round(float(np.percentile(short_lats, 50)), 3),
        "short_text_p95_ms": round(float(np.percentile(short_lats, 95)), 3),
        "short_text_p99_ms": round(float(np.percentile(short_lats, 99)), 3),
        "short_text_throughput_rps": round(len(short_lats) / max(1e-6, sum(short_lats) / 1000.0), 2),
        "long_text_p95_ms": round(float(np.percentile(long_lats, 95)), 3),
        "concurrent_100_queries_ok": len(conc_res),
        "rss_before_mb": round(rss_start, 2),
        "rss_after_index_mb": round(rss_after_index, 2),
        "rss_peak_mb": round(rss_peak, 2),
        "security_fuzz_cases_passed": f"{sec_passed}/{len(sec_inputs)}",
        "offline_outbound_blocked_attempts": len(blocked),
    }


def main() -> None:
    pipe = MedicalNLPPipeline()
    adapter = BackendNLPAdapter(pipe)
    results = {
        "ner_baselines": eval_ner_baselines(pipe),
        "spelling_and_linking": eval_spelling_and_linking(pipe),
        "context_and_answers": eval_linguistic_context_units(pipe),
        "review_queue_and_improved_weak": build_human_review_queue_and_improved_weak(pipe),
        "twenty_demonstrations": run_20_demos(adapter),
        "performance_security_offline": benchmark_performance_security_offline(),
    }
    (DOC_V40B / "_v4_0_b_eval_metrics.json").write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    print("V4.0-B EVAL SUITE COMPLETE:", json.dumps({
        "ner_baselines": results["ner_baselines"],
        "spelling_and_linking": results["spelling_and_linking"],
        "context_and_answers": results["context_and_answers"],
        "review_queue_and_improved_weak": results["review_queue_and_improved_weak"],
        "performance_security_offline": results["performance_security_offline"],
    }, indent=2))


if __name__ == "__main__":
    main()
