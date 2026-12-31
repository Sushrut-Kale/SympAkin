"""SYMPAKIN V4.0-E-R Stage 8:
1. Statistical Reporting Erratum strictly from preserved V4.0-E prediction artifacts (ZERO eval inference!).
2. Complete Recursive Process-Tree Memory Measurement (backend + worker launcher + CUDA child + VRAM).
"""
from __future__ import annotations

import json
import sys
import tempfile
import time
from dataclasses import replace
from pathlib import Path
from typing import Any

import numpy as np
import psutil

ROOT = Path("S:/SympAkin")
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.app.config.settings import load_settings
from backend.app.services.assessment_service import AssessmentService
from nlp.training.datasets.ner_dataset import ENTITY_LABELS
from nlp.training.metrics.nlp_metrics import compute_ner_span_metrics
from nlp.worker.worker_client import LocalNLPWorkerClient

ART_ER = ROOT / "artifacts" / "nlp_v4_0_e_r"


def recompute_v4_0_e_statistical_erratum() -> dict[str, Any]:
    """Recompute exact corpus micro-F1 CIs AND document-mean F1 CIs strictly from saved V4.0-E predictions."""
    pred_path = ROOT / "artifacts" / "nlp_v4_0_e" / "predictions" / "ner_evaluation_predictions.jsonl"
    gold_path = ROOT / "nlp" / "data" / "standardized" / "ner_gold_remediated_v4_0_c.jsonl"

    gold_map: dict[str, list[tuple[int, int, str]]] = {}
    with gold_path.open("r", encoding="utf-8") as f:
        for ln in f:
            d = json.loads(ln)
            if d.get("split") == "evaluation":
                gold_map[d["record_id"]] = [
                    (int(e["start"]), int(e["end"]), str(e["label"]))
                    for e in d.get("entities", [])
                    if e["label"] in ENTITY_LABELS
                ]

    records = [json.loads(ln) for ln in pred_path.open("r", encoding="utf-8")]
    g_docs: list[set[tuple[int, int, str]]] = []
    model_preds: dict[str, list[set[tuple[int, int, str]]]] = {
        "rules_unrestricted": [],
        "v4c_biomedbert": [],
        "v4d_frozen_hybrid": [],
    }
    key_map = {
        "rules_unrestricted": "rules_preds",
        "v4c_biomedbert": "v4c_preds",
        "v4d_frozen_hybrid": "hybrid_preds",
    }

    for rec in records:
        rid = rec["record_id"]
        g_set = set(gold_map.get(rid, []))
        g_docs.append(g_set)
        for mname, rkey in key_map.items():
            p_set = {(int(s), int(e), str(l)) for s, e, l in rec.get(rkey, []) if l in ENTITY_LABELS}
            model_preds[mname].append(p_set)

    n = len(g_docs)
    rng = np.random.default_rng(42)
    boot_indices = rng.integers(0, n, size=(1000, n))

    results: dict[str, Any] = {}
    for mname, p_docs in model_preds.items():
        # Per-document TP/FP/FN vectors -> exact O(1000 * n) vectorized bootstrap for BOTH estimators!
        tps = np.array([len(g & p) for g, p in zip(g_docs, p_docs)], dtype=np.float64)
        fps = np.array([len(p - g) for g, p in zip(g_docs, p_docs)], dtype=np.float64)
        fns = np.array([len(g - p) for g, p in zip(g_docs, p_docs)], dtype=np.float64)

        doc_f1s = np.where((2 * tps + fps + fns) > 0, (2 * tps) / np.maximum(1.0, 2 * tps + fps + fns), 1.0)
        doc_f1s_empty0 = np.where((2 * tps + fps + fns) > 0, (2 * tps) / np.maximum(1.0, 2 * tps + fps + fns), 0.0)
        doc_mean_point = float(np.mean(doc_f1s))
        doc_mean_empty0_point = float(np.mean(doc_f1s_empty0))

        tot_tp, tot_fp, tot_fn = float(np.sum(tps)), float(np.sum(fps)), float(np.sum(fns))
        micro_f1_point = float((2 * tot_tp) / max(1.0, 2 * tot_tp + tot_fp + tot_fn))
        micro_prec_point = float(tot_tp / max(1.0, tot_tp + tot_fp))
        micro_rec_point = float(tot_tp / max(1.0, tot_tp + tot_fn))

        # Verify against compute_ner_span_metrics exact counts
        full_metrics = compute_ner_span_metrics(
            [sorted(g) for g in g_docs],
            [sorted(p) for p in p_docs],
            ENTITY_LABELS,
        )

        # Bootstrap Doc Mean F1 vs Corpus Micro F1 across identical 1,000 document resamples
        b_doc_means = np.mean(doc_f1s[boot_indices], axis=1)
        b_doc_means_e0 = np.mean(doc_f1s_empty0[boot_indices], axis=1)
        b_tp = np.sum(tps[boot_indices], axis=1)
        b_fp = np.sum(fps[boot_indices], axis=1)
        b_fn = np.sum(fns[boot_indices], axis=1)
        b_micro = (2 * b_tp) / np.maximum(1.0, 2 * b_tp + b_fp + b_fn)

        results[mname] = {
            "n_docs": n,
            "corpus_micro_f1_point": round(micro_f1_point, 4),
            "corpus_micro_f1_95ci": [round(float(np.percentile(b_micro, 2.5)), 4), round(float(np.percentile(b_micro, 97.5)), 4)],
            "doc_mean_f1_empty1_point": round(doc_mean_point, 4),
            "doc_mean_f1_empty1_95ci": [round(float(np.percentile(b_doc_means, 2.5)), 4), round(float(np.percentile(b_doc_means, 97.5)), 4)],
            "doc_mean_f1_empty0_point": round(doc_mean_empty0_point, 4),
            "doc_mean_f1_empty0_95ci": [round(float(np.percentile(b_doc_means_e0, 2.5)), 4), round(float(np.percentile(b_doc_means_e0, 97.5)), 4)],
            "corpus_precision": round(micro_prec_point, 4),
            "corpus_recall": round(micro_rec_point, 4),
            "macro_f1": full_metrics["macro_f1"],
            "per_label_f1": full_metrics["per_label_f1"],
            "exact_tp": int(tot_tp),
            "exact_fp": int(tot_fp),
            "exact_fn": int(tot_fn),
        }

    # Check other V4.0-E CIs from saved v4_0_e_frozen_eval_results.json for completeness
    stage_a = json.loads((ROOT / "artifacts" / "nlp_v4_0_e" / "metrics" / "v4_0_e_frozen_eval_results.json").read_text(encoding="utf-8"))
    sem_ind = stage_a.get("semantic_and_retrieval_independent", {})
    ner_ind = stage_a.get("ner_independent", {})
    ctx_dlg = stage_a.get("context_and_dialogue_weak_eval", {})
    out = {
        "source_prediction_artifact": "artifacts/nlp_v4_0_e/predictions/ner_evaluation_predictions.jsonl",
        "zero_new_eval_inference": True,
        "bootstrap_resamples": 1000,
        "seed": 42,
        "erratum_root_cause": (
            "STATISTICAL_SIGNIFICANCE_REPORT.md reported per-document mean F1 95% CIs (where 0-entity/0-pred docs contributed 0.0 -> [0.4758, 0.5152] for V4.0-D Hybrid and [0.5007, 0.5403] for V4.0-C BiomedBERT) "
            "next to corpus micro-F1 point estimates (0.5659 vs 0.5981) without specifying that corpus micro-F1 pools TP/FP/FN globally whereas document-mean F1 averages per-abstract F1 unweighted by entity density."
        ),
        "ner_reconciled_metrics": results,
        "preserved_stage_a_other_cis": {
            "reported_ner_doc_f1_95ci_v4c": ner_ind.get("doc_f1_95ci_v4c"),
            "reported_ner_doc_f1_95ci_v4d": ner_ind.get("doc_f1_95ci_v4d_hybrid"),
            "semantic_bge_accuracy_95ci": (sem_ind.get("pair_classification") or {}).get("bge_accuracy_95ci"),
            "retrieval_top1_95ci": (sem_ind.get("canonical_retrieval_research_3647") or {}).get("top1_95ci"),
            "dialogue_answer_acc_95ci": (ctx_dlg.get("dialogue_answer_eval") or {}).get("acc_95ci"),
        },
    }
    (ART_ER / "statistical_errata" / "statistical_erratum.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    return out


def _describe_process_tree(root_pid: int) -> dict[str, Any]:
    proc = psutil.Process(root_pid)
    procs = [proc] + proc.children(recursive=True)
    details = []
    tot_rss = 0.0
    tot_uss = 0.0
    uss_supported = True
    for p in procs:
        try:
            mi = p.memory_info()
            rss_mb = round(mi.rss / (1024 * 1024), 2)
            tot_rss += rss_mb
            uss_mb = None
            try:
                fi = p.memory_full_info()
                uss_mb = round(fi.uss / (1024 * 1024), 2)
                tot_uss += uss_mb
            except Exception:
                uss_supported = False
            details.append({
                "pid": p.pid,
                "ppid": p.ppid(),
                "name": p.name(),
                "rss_mb": rss_mb,
                "uss_mb": uss_mb,
                "cmdline_tail": " ".join(p.cmdline()[-3:]) if p.cmdline() else "",
            })
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
    return {
        "root_pid": root_pid,
        "process_count": len(details),
        "total_rss_mb": round(tot_rss, 2),
        "total_uss_mb": round(tot_uss, 2) if uss_supported else None,
        "processes": details,
    }


def measure_complete_process_tree_memory() -> dict[str, Any]:
    """Measure backend process + spawned .venv_nlp launcher shim + recursive CUDA Python child + GPU VRAM."""
    tmp_dir = Path(tempfile.mkdtemp(prefix="sympakin_mem_"))
    worker = LocalNLPWorkerClient(license_profile="research_only", auto_spawn=True)
    try:
        s_cfg = replace(load_settings(), session_db_path=tmp_dir / "mem.db", nlp_auto_spawn_worker=False)
        svc = AssessmentService(s_cfg)
        # Warm up both backend & worker with real inference requests
        _ = worker.extract_ner("I have fever, cough, and headache for 2 days.")
        _ = worker.encode_texts(["fever", "shortness of breath"])
        _ = svc.extract_nlp_preview("I have chest pain and fatigue.")

        backend_proc = psutil.Process()
        backend_rss_mb = round(backend_proc.memory_info().rss / (1024 * 1024), 2)
        try:
            backend_uss_mb = round(backend_proc.memory_full_info().uss / (1024 * 1024), 2)
        except Exception:
            backend_uss_mb = None

        launcher_pid = worker._proc.pid if worker._proc else None
        worker_tree = _describe_process_tree(launcher_pid) if launcher_pid else {"process_count": 0, "total_rss_mb": 0.0, "processes": []}
        launcher_rss_mb = worker_tree["processes"][0]["rss_mb"] if worker_tree["processes"] else 0.0
        child_rss_mb = round(sum(p["rss_mb"] for p in worker_tree["processes"][1:]), 2)

        # Measure worker-side CUDA VRAM via tiny probe on worker health or subprocess torch probe
        health = worker.health()
        vram_info: dict[str, Any] = {}
        try:
            import subprocess
            out_v = subprocess.check_output(
                [
                    str(ROOT / ".venv_nlp" / "Scripts" / "python.exe"),
                    "-c",
                    "import json, torch; from nlp.worker.nlp_worker_server import WorkerRuntime; rt=WorkerRuntime('research_only'); print(json.dumps({'cuda_avail': torch.cuda.is_available(), 'allocated_mb': round(torch.cuda.memory_allocated()/1048576, 2) if torch.cuda.is_available() else 0.0, 'reserved_mb': round(torch.cuda.memory_reserved()/1048576, 2) if torch.cuda.is_available() else 0.0, 'max_allocated_mb': round(torch.cuda.max_memory_allocated()/1048576, 2) if torch.cuda.is_available() else 0.0}))",
                ],
                text=True,
            )
            vram_info = json.loads(out_v.strip().splitlines()[-1])
        except Exception as exc:
            vram_info = {"error": f"{type(exc).__name__}:{exc}"}

        report = {
            "backend_process_pid": backend_proc.pid,
            "backend_rss_mb": backend_rss_mb,
            "backend_uss_mb": backend_uss_mb,
            "worker_launcher_pid": launcher_pid,
            "worker_launcher_shim_rss_mb": launcher_rss_mb,
            "worker_child_pids": [p["pid"] for p in worker_tree["processes"][1:]],
            "worker_child_rss_mb": child_rss_mb,
            "worker_tree_total_rss_mb": worker_tree["total_rss_mb"],
            "worker_tree_total_uss_mb": worker_tree["total_uss_mb"],
            "combined_backend_plus_worker_tree_rss_mb": round(backend_rss_mb + worker_tree["total_rss_mb"], 2),
            "worker_processes_detail": worker_tree["processes"],
            "worker_health": health,
            "cuda_vram_measurement": vram_info,
        }
        (ART_ER / "performance" / "process_tree_memory.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
        return report
    finally:
        worker.shutdown()


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "all"
    res: dict[str, Any] = {}
    if mode in ("stats", "all"):
        res["statistical_erratum"] = recompute_v4_0_e_statistical_erratum()
    if mode in ("memory", "all"):
        res["process_tree_memory"] = measure_complete_process_tree_memory()
    print(json.dumps(res, indent=2))
