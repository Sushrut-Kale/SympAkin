"""Run SympAkin V4.0-C Medical NER architecture comparisons, class-weight & weak-supervision ablations."""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path("S:/SympAkin")
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from nlp.models.registry.nlp_registry import register_nlp_model
from nlp.training.trainers.train_ner import train_ner_model

GOLD_PATH = PROJECT_ROOT / "nlp" / "data" / "standardized" / "ner_gold_remediated_v4_0_c.jsonl"
WEAK_TRAIN_PATH = PROJECT_ROOT / "nlp" / "data" / "standardized" / "ner_weak_filtered_train_v4_0_c.jsonl"
PRETRAINED_ROOT = PROJECT_ROOT / "artifacts" / "nlp_v4_0_c" / "pretrained"
CKPT_ROOT = PROJECT_ROOT / "artifacts" / "nlp_v4_0_c" / "checkpoints" / "ner"
EXP_OUT = PROJECT_ROOT / "nlp" / "experiments" / "ner" / "ner_experiments_summary.json"
SELECTED_NER_DIR = PROJECT_ROOT / "artifacts" / "nlp_v4_0_c" / "selected_models" / "ner_medical"
PRETRAINED_MANIFEST = PROJECT_ROOT / "artifacts" / "nlp_v4_0_c" / "manifests" / "pretrained_models_manifest.json"


def main() -> int:
    EXP_OUT.parent.mkdir(parents=True, exist_ok=True)
    log_dir = PROJECT_ROOT / "nlp" / "experiments" / "ner" / "logs"

    runs: list[dict[str, Any]] = []

    # 1. General-domain compact encoder: DistilBERT (Gold-only)
    runs.append(
        train_ner_model(
            run_name="distilbert_gold_s42",
            pretrained_dir=PRETRAINED_ROOT / "distilbert-base-uncased",
            train_sources=[(GOLD_PATH, 1.0)],
            eval_source_path=GOLD_PATH,
            output_dir=CKPT_ROOT / "distilbert_gold_s42",
            log_dir=log_dir,
            epochs=4,
            batch_size=8,
            grad_accum=2,
            lr=3e-5,
            seed=42,
            use_class_weights=False,
        )
    )

    # 2. Class-weighted ablation on DistilBERT (Gold-only)
    runs.append(
        train_ner_model(
            run_name="distilbert_gold_weighted_s42",
            pretrained_dir=PRETRAINED_ROOT / "distilbert-base-uncased",
            train_sources=[(GOLD_PATH, 1.0)],
            eval_source_path=GOLD_PATH,
            output_dir=CKPT_ROOT / "distilbert_gold_weighted_s42",
            log_dir=log_dir,
            epochs=4,
            batch_size=8,
            grad_accum=2,
            lr=3e-5,
            seed=42,
            use_class_weights=True,
        )
    )

    # 3. Domain-pretrained biomedical encoder: BiomedBERT-base (Gold-only)
    runs.append(
        train_ner_model(
            run_name="biomedbert_gold_s42",
            pretrained_dir=PRETRAINED_ROOT / "biomedbert-base-uncased",
            train_sources=[(GOLD_PATH, 1.0)],
            eval_source_path=GOLD_PATH,
            output_dir=CKPT_ROOT / "biomedbert_gold_s42",
            log_dir=log_dir,
            epochs=4,
            batch_size=8,
            grad_accum=2,
            lr=3e-5,
            seed=42,
            use_class_weights=False,
        )
    )

    # 4. Gold + Filtered Weak Supervision ablation (0.35 weak sample weight, train-only!)
    runs.append(
        train_ner_model(
            run_name="biomedbert_gold_plus_weak_s42",
            pretrained_dir=PRETRAINED_ROOT / "biomedbert-base-uncased",
            train_sources=[(GOLD_PATH, 1.0), (WEAK_TRAIN_PATH, 0.35)],
            eval_source_path=GOLD_PATH,
            output_dir=CKPT_ROOT / "biomedbert_gold_plus_weak_s42",
            log_dir=log_dir,
            epochs=3,
            batch_size=8,
            grad_accum=2,
            lr=3e-5,
            seed=42,
            use_class_weights=False,
        )
    )

    # Select strictly using validation micro_f1 (never evaluation!)
    best_run = max(runs, key=lambda r: r["best_validation_span_metrics"]["micro_f1"])
    selected_src = Path(best_run["output_dir"])
    if SELECTED_NER_DIR.exists():
        shutil.rmtree(SELECTED_NER_DIR)
    shutil.copytree(selected_src, SELECTED_NER_DIR)

    # Lookup base model revision SHA & license from pretrained manifest
    pre_man = json.loads(PRETRAINED_MANIFEST.read_text(encoding="utf-8"))
    pre_map = {m["alias"]: m for m in pre_man["models"]}
    base_alias = Path(best_run["pretrained_dir"]).name
    base_info = pre_map.get(base_alias, {})

    register_nlp_model(
        SELECTED_NER_DIR,
        {
            "model_id": f"sympakin_ner_{best_run['run_name']}",
            "task": "medical_ner",
            "architecture": f"{base_alias}-token-classification-bio",
            "model_version": "4.0.0-c",
            "base_model_id": base_info.get("repo_id", base_alias),
            "base_model_revision": base_info.get("commit_sha", "local"),
            "training_dataset_version": "SYMPAKIN_NLP_DATA_V4_0_C_REMEDIATED",
            "training_data_license_tier": "RESEARCH_ONLY_MIXED_MEDMENTIONS_AND_PUBLIC_NCBI",
            "training_configuration": {
                "epochs": best_run["epochs"],
                "batch_size": best_run["batch_size"],
                "grad_accum": best_run["grad_accum"],
                "lr": best_run["lr"],
                "max_length": best_run["max_length"],
                "stride": best_run["stride"],
                "use_class_weights": best_run["use_class_weights"],
                "train_docs": best_run["train_docs"],
                "val_docs": best_run["val_docs"],
            },
            "training_seed": best_run["seed"],
            "validation_metrics": best_run["best_validation_span_metrics"],
            "hardware_requirements": {
                "cpu_compatible": True,
                "gpu_recommended": True,
                "peak_training_vram_mb": best_run["peak_vram_mb"],
            },
            "inference_latency_ms": "PENDING_BENCHMARK",
            "known_limitations": [
                "Gold NER trained on biomedical literature (MedMentions + NCBI Disease), not patient dialogue.",
                "Zero gold ALLERGY or RISK_FACTOR spans available; 7 core entity classes supported.",
                "Patient conversational language coverage requires V4.0-D hybrid rule+neural fusion.",
            ],
            "deployment_eligibility": "RESEARCH_AND_INTERNAL_BENCHMARK_ONLY",
            "independent_evaluation_status": "NOT_RUN_RESERVED_FOR_V4_0_E",
        },
    )

    exp_payload = {
        "selected_run_name": best_run["run_name"],
        "selected_model_dir": str(SELECTED_NER_DIR).replace("\\", "/"),
        "gold_vs_weak_delta_micro_f1": round(
            runs[3]["best_validation_span_metrics"]["micro_f1"] - runs[2]["best_validation_span_metrics"]["micro_f1"], 4
        ),
        "runs": runs,
    }
    EXP_OUT.write_text(json.dumps(exp_payload, indent=2), encoding="utf-8")
    print(f"[NER Experiments] Selected: {best_run['run_name']} (val micro_f1={best_run['best_validation_span_metrics']['micro_f1']})", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
