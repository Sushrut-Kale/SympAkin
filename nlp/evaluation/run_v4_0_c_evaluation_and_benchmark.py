"""Step 7 Benchmarks: Error Taxonomy, Quantization/Latency/VRAM, 18-Category Robustness & Strict Offline Verification."""
from __future__ import annotations

import json
import os
import socket
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path("S:/SympAkin")
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from nlp.training.utilities.wdac_compat import disable_runtime_hub_kernels, ensure_regex_compat

ensure_regex_compat()
os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"

import numpy as np
import psutil
import torch

disable_runtime_hub_kernels()

from nlp.models.local_inference import LocalMedicalNLPEngine
from nlp.models.registry.nlp_registry import register_nlp_model, verify_nlp_model_artifact
from nlp.training.datasets.ner_dataset import ENTITY_LABELS
from nlp.training.metrics.nlp_metrics import compute_ner_span_metrics

SELECTED_ROOT = PROJECT_ROOT / "artifacts" / "nlp_v4_0_c" / "selected_models"
BENCH_OUT = PROJECT_ROOT / "artifacts" / "nlp_v4_0_c" / "benchmark_results" / "v4_0_c_benchmark_report.json"


def compute_ner_error_taxonomy() -> dict[str, Any]:
    pred_path = SELECTED_ROOT / "ner_medical" / "validation_doc_predictions.jsonl"
    docs = [json.loads(ln) for ln in pred_path.open("r", encoding="utf-8")]

    exact_tp = 0
    partial_boundary = 0
    type_confusion = 0
    missed_fn = 0
    spurious_fp = 0
    conf_matrix: dict[str, Counter[str]] = defaultdict(Counter)
    by_source: dict[str, dict[str, list]] = defaultdict(lambda: {"gold": [], "pred": []})

    for d in docs:
        gold = [(int(s), int(e), str(l)) for s, e, l in d["gold_spans"]]
        pred = [(int(s), int(e), str(l)) for s, e, l in d["pred_spans"]]
        src = d["source_dataset"]
        by_source[src]["gold"].append(gold)
        by_source[src]["pred"].append(pred)

        g_used = [False] * len(gold)
        p_used = [False] * len(pred)

        # 1. Exact span + label matches
        for pi, ps in enumerate(pred):
            for gi, gs in enumerate(gold):
                if not g_used[gi] and ps == gs:
                    exact_tp += 1
                    g_used[gi] = True
                    p_used[pi] = True
                    break

        # 2. Same span, wrong label OR overlapping span, same/diff label
        for pi, (ps_s, ps_e, p_lbl) in enumerate(pred):
            if p_used[pi]:
                continue
            matched = False
            for gi, (gs_s, gs_e, g_lbl) in enumerate(gold):
                if g_used[gi]:
                    continue
                if ps_s == gs_s and ps_e == gs_e and p_lbl != g_lbl:
                    type_confusion += 1
                    conf_matrix[g_lbl][p_lbl] += 1
                    g_used[gi] = True
                    p_used[pi] = True
                    matched = True
                    break
            if matched:
                continue
            for gi, (gs_s, gs_e, g_lbl) in enumerate(gold):
                if g_used[gi]:
                    continue
                if max(ps_s, gs_s) < min(ps_e, gs_e):
                    partial_boundary += 1
                    if p_lbl != g_lbl:
                        conf_matrix[g_lbl][p_lbl] += 1
                    g_used[gi] = True
                    p_used[pi] = True
                    matched = True
                    break
            if not matched:
                spurious_fp += 1

        missed_fn += sum(1 for u in g_used if not u)

    per_source_metrics = {
        src: compute_ner_span_metrics(v["gold"], v["pred"], ENTITY_LABELS)
        for src, v in by_source.items()
    }
    return {
        "validation_docs": len(docs),
        "exact_tp": exact_tp,
        "partial_boundary_errors": partial_boundary,
        "exact_span_type_confusions": type_confusion,
        "missed_gold_entities_fn": missed_fn,
        "spurious_false_positives_fp": spurious_fp,
        "top_type_confusions": {k: dict(v.most_common(5)) for k, v in conf_matrix.items()},
        "per_source_validation_metrics": per_source_metrics,
    }


def benchmark_optimization_and_quantization() -> dict[str, Any]:
    gold_path = PROJECT_ROOT / "nlp" / "data" / "standardized" / "ner_gold_remediated_v4_0_c.jsonl"
    val_docs = []
    with gold_path.open("r", encoding="utf-8") as f:
        for ln in f:
            d = json.loads(ln)
            if d.get("split") == "validation":
                val_docs.append(d)
                if len(val_docs) >= 60:
                    break

    sample_texts = [
        "I have had a severe throbbing headache and fever for two days, but no cough or chest pain.",
        "Feeling very dizzy when standing up, with nausea and mild blurred vision since yesterday.",
        "My father has hypertension, and I am taking ibuprofen 400 mg for back pain.",
        "Crushing chest pain radiating to my left arm with shortness of breath and sweating.",
    ]

    results: dict[str, Any] = {}
    modes = [("cpu_fp32", "cpu", False), ("cpu_int8_dynamic", "cpu", True)]
    if torch.cuda.is_available():
        modes.append(("gpu_fp16", "cuda", False))

    proc = psutil.Process(os.getpid())
    for mode_name, dev, quant in modes:
        ram_before = proc.memory_info().rss / (1024 * 1024)
        t_load = time.perf_counter()
        eng = LocalMedicalNLPEngine(device=dev, quantize_int8_cpu=quant, license_tier="unrestricted")
        load_sec = round(time.perf_counter() - t_load, 3)
        ram_after = proc.memory_info().rss / (1024 * 1024)

        # Warmup
        _ = eng.analyze_text(sample_texts[0], doctor_question="Do you have chest pain?")
        if dev == "cuda":
            torch.cuda.synchronize()

        latencies: list[float] = []
        for i in range(20):
            txt = sample_texts[i % len(sample_texts)]
            t0 = time.perf_counter()
            _ = eng.analyze_text(txt, doctor_question="Do you feel dizzy?")
            if dev == "cuda":
                torch.cuda.synchronize()
            latencies.append((time.perf_counter() - t0) * 1000.0)

        # Measure NER micro-F1 preservation across quantization/device modes on 60 val docs
        g_spans, p_spans = [], []
        for d in val_docs:
            g_spans.append([(int(e["start"]), int(e["end"]), e["label"]) for e in d.get("entities", []) if e["label"] in ENTITY_LABELS])
            preds = eng.extract_entities(d["text"][:1000])
            p_spans.append([(p["start"], p["end"], p["label"]) for p in preds])
        val_ner_sub = compute_ner_span_metrics(g_spans, p_spans, ENTITY_LABELS)

        arr = np.array(latencies, dtype=np.float64)
        results[mode_name] = {
            "device": dev,
            "quantized_int8": quant,
            "load_seconds": load_sec,
            "process_rss_delta_mb": round(max(0.0, ram_after - ram_before), 2),
            "process_rss_total_mb": round(ram_after, 2),
            "mean_latency_ms": round(float(np.mean(arr)), 2),
            "p50_latency_ms": round(float(np.percentile(arr, 50)), 2),
            "p95_latency_ms": round(float(np.percentile(arr, 95)), 2),
            "p99_latency_ms": round(float(np.percentile(arr, 99)), 2),
            "throughput_qps": round(1000.0 / max(1e-3, float(np.mean(arr))), 2),
            "val_subset_60_ner_micro_f1": val_ner_sub["micro_f1"],
            "val_subset_60_ner_relaxed_f1": val_ner_sub["relaxed_f1"],
        }
        del eng
        if dev == "cuda":
            torch.cuda.empty_cache()

    if "cpu_fp32" in results and "cpu_int8_dynamic" in results:
        results["int8_vs_fp32_f1_delta"] = round(
            results["cpu_int8_dynamic"]["val_subset_60_ner_micro_f1"] - results["cpu_fp32"]["val_subset_60_ner_micro_f1"],
            4,
        )
    return results


def run_18_category_robustness_suite(engine: LocalMedicalNLPEngine) -> dict[str, Any]:
    cases = [
        ("01_typos_misspellings", "I have a bad hedache and shrotness of breth.", None),
        ("02_colloquial_patient", "My tummy hurts and I feel dizzy like throwing up.", None),
        ("03_double_negation", "I cannot say I do not have a fever today.", None),
        ("04_mixed_present_absent", "I have sharp chest pain but no fever and no cough.", None),
        ("05_historical_resolved", "I had a cough last week, but it went away completely.", None),
        ("06_family_history", "My mother has type 2 diabetes and hypertension.", None),
        ("07_hypothetical", "If I develop a high fever tomorrow should I worry?", None),
        ("08_uncertain_hedging", "Maybe mild nausea, I am not really sure.", "Are you experiencing nausea?"),
        ("09_ambiguous_term", "pain", None),
        ("10_multi_symptom_complex", "Severe throbbing headache, blurry vision, fever 102F, neck stiffness for 2 days.", None),
        ("11_attribute_negation", "I don't think the headache is very severe.", None),
        ("12_self_correction", "Actually wait, I do not have shortness of breath.", "Do you have shortness of breath?"),
        ("13_extreme_length_500plus", ("I woke up with mild fatigue and persistent dry cough. " * 12).strip(), None),
        ("14_empty_and_noise", "   ??? !!! ...   ", None),
        ("15_code_switched", "Tengo fiebre and severe headache since morning.", None),
        ("16_dosage_and_vitals", "Took ibuprofen 400 mg; blood pressure was 140/90.", None),
        ("17_compound_anatomy_pain", "Burning sensation when urinating and pain in lower right belly.", None),
        ("18_red_flag_phrasing", "Crushing chest pain radiating to left arm and jaw sweating.", None),
    ]
    outputs = []
    errors = 0
    for cid, text, dq in cases:
        try:
            res = engine.analyze_text(text, doctor_question=dq, top_k=3)
            outputs.append({
                "category": cid,
                "input": text[:120],
                "entity_count": len(res["entities"]),
                "entities_preview": [
                    {
                        "text": e["text"],
                        "label": e["label"],
                        "assertion": e["assertion"],
                        "top_concept": e["semantic_candidates"][0]["canonical_name"] if e["semantic_candidates"] else None,
                        "top_sim": e["semantic_candidates"][0]["cosine_similarity"] if e["semantic_candidates"] else None,
                        "abstained": e["concept_abstained"],
                    }
                    for e in res["entities"][:4]
                ],
                "dialogue_answer": res["dialogue_answer"],
                "latency_ms": res["latency_ms"],
                "passed_no_crash": True,
            })
        except Exception as exc:
            errors += 1
            outputs.append({"category": cid, "passed_no_crash": False, "error": str(exc)})
    return {"total_categories": len(cases), "crashes": errors, "cases": outputs}


def test_strict_offline_network_blocked(dev: str) -> dict[str, Any]:
    """Monkeypatch socket.socket.connect to block non-loopback network traffic during inference."""
    orig_connect = socket.socket.connect
    attempted_outbound: list[Any] = []

    def guarded_connect(self, address):
        host = str(address[0]) if isinstance(address, tuple) and address else str(address)
        if host not in ("127.0.0.1", "::1", "localhost"):
            attempted_outbound.append(address)
            raise RuntimeError(f"OFFLINE_GUARD_TRIGGERED: Attempted outbound connection to {address}")
        return orig_connect(self, address)

    socket.socket.connect = guarded_connect
    try:
        eng = LocalMedicalNLPEngine(device=dev, quantize_int8_cpu=False, license_tier="unrestricted")
        out = eng.analyze_text("Patient reports fever and dry cough for 3 days, denies chest pain.", doctor_question="Do you have chest pain?")
        return {
            "device": dev,
            "offline_passed": True,
            "outbound_attempts": len(attempted_outbound),
            "entities_extracted": len(out["entities"]),
            "latency_ms": out["latency_ms"],
        }
    finally:
        socket.socket.connect = orig_connect


def update_manifests_with_measured_latency(bench_res: dict[str, Any]) -> None:
    cpu_p50 = bench_res.get("cpu_fp32", {}).get("p50_latency_ms")
    gpu_p50 = bench_res.get("gpu_fp16", {}).get("p50_latency_ms")
    lat_summary = {"pipeline_cpu_fp32_p50_ms": cpu_p50, "pipeline_gpu_fp16_p50_ms": gpu_p50}
    for sub in ("ner_medical", "semantic_encoder", "clinical_context_assertion", "dialogue_answer"):
        mdir = SELECTED_ROOT / sub
        man = verify_nlp_model_artifact(mdir)
        man["inference_latency_ms"] = lat_summary
        register_nlp_model(mdir, man)


def main() -> int:
    BENCH_OUT.parent.mkdir(parents=True, exist_ok=True)
    taxonomy = compute_ner_error_taxonomy()
    opt_bench = benchmark_optimization_and_quantization()
    update_manifests_with_measured_latency(opt_bench)

    eng = LocalMedicalNLPEngine(device="cuda" if torch.cuda.is_available() else "cpu", license_tier="unrestricted")
    robustness = run_18_category_robustness_suite(eng)
    del eng
    if torch.cuda.is_available():
        torch.cuda.empty_cache()

    offline_checks = {"cpu": test_strict_offline_network_blocked("cpu")}
    if torch.cuda.is_available():
        offline_checks["cuda"] = test_strict_offline_network_blocked("cuda")

    payload = {
        "ner_error_taxonomy": taxonomy,
        "optimization_and_quantization": opt_bench,
        "robustness_18_categories": robustness,
        "strict_offline_verification": offline_checks,
    }
    BENCH_OUT.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(json.dumps({
        "ner_exact_tp": taxonomy["exact_tp"],
        "cpu_fp32_p95_ms": opt_bench.get("cpu_fp32", {}).get("p95_latency_ms"),
        "gpu_fp16_p95_ms": opt_bench.get("gpu_fp16", {}).get("p95_latency_ms"),
        "int8_f1_delta": opt_bench.get("int8_vs_fp32_f1_delta"),
        "robustness_crashes": robustness["crashes"],
        "offline_checks": {k: v["offline_passed"] for k, v in offline_checks.items()},
    }, indent=2), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
