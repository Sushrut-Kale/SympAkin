"""Stage 21b: Local Research CLI for SYMPAKIN V5.0-C (Section 49)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import pandas as pd

from ml.probabilistic_expansion.adaptive_questioning import select_next_question_mixed_eig
from ml.probabilistic_expansion.bayesian_model import stable_log_posterior
from ml.probabilistic_expansion.configuration import load_v5_0_c_config, sanitize_json
from ml.probabilistic_expansion.inference_engine import ProbabilisticResearchEngine


def main() -> None:
    parser = argparse.ArgumentParser(description="SYMPAKIN V5.0-C Offline Probabilistic Research CLI")
    parser.add_argument("--action", required=True, choices=["status", "models", "tasks", "metadata", "inspect-bridge", "inspect-disease", "infer", "phenotype", "suggest-question", "calibration"])
    parser.add_argument("--model-id", default="ddxplus_mixed_parent_nb_v5c")
    parser.add_argument("--evidence-id", action="append", default=[], help="Confirmed PRESENT evidence_id (repeatable)")
    parser.add_argument("--absent-id", action="append", default=[], help="Confirmed ABSENT evidence_id (repeatable)")
    parser.add_argument("--omim-id", default="OMIM:612164")
    parser.add_argument("--age", type=float, default=None)
    parser.add_argument("--sex", default=None)
    parser.add_argument("--top-k", type=int, default=5)
    parser.add_argument("--uniform-prior", action="store_true")
    parser.add_argument("--export-json", default=None)
    args = parser.parse_args()

    cfg = load_v5_0_c_config()
    art = Path(cfg["artifacts_dir"])
    docs = Path(cfg["docs_dir"])
    reg = json.loads((art / "registry" / "PROBABILISTIC_MODEL_REGISTRY.json").read_text(encoding="utf-8"))

    payload: Any
    if args.action == "status":
        sp = docs / "FINAL_PROBABILISTIC_STATUS_V5_0_C.json"
        payload = json.loads(sp.read_text(encoding="utf-8")) if sp.is_file() else {"registry_version": reg["registry_version"], "models": len(reg["models"])}
    elif args.action == "models":
        payload = [{"model_id": m["model_id"], "task": m["prediction_task"], "classes": m["supported_classes_count"], "activation_status": m["activation_status"]} for m in reg["models"]]
    elif args.action == "tasks":
        payload = json.loads((docs / "PREDICTION_TASK_REGISTRY.json").read_text(encoding="utf-8"))
    elif args.action == "metadata":
        payload = next((m for m in reg["models"] if m["model_id"] == args.model_id), {"error": "unknown model_id"})
    elif args.action == "inspect-bridge":
        payload = json.loads((docs / "DDXPLUS_EVIDENCE_CROSSWALK_MANIFEST.json").read_text(encoding="utf-8"))["summary"]
    elif args.action == "inspect-disease":
        df = pd.read_parquet(art / "bridges" / "ddxplus_49_disease_identity_bridge.parquet")
        payload = df[df["identity_status"] != "CONFIRMED_DISEASE_ENTITY"].to_dict("records")
    elif args.action == "phenotype":
        eng = ProbabilisticResearchEngine("phenopacket_conditional_phenotype_v5c", cfg=cfg)
        payload = eng.query_conditional_phenotype(args.omim_id).model_dump()
    elif args.action == "infer":
        eng = ProbabilisticResearchEngine(args.model_id, cfg=cfg)
        items = [{"evidence_id": e, "evidence_state": "PRESENT", "confirmation_status": "CONFIRMED", "license_profile": eng.license_profile} for e in args.evidence_id]
        items += [{"evidence_id": e, "evidence_state": "ABSENT", "confirmation_status": "CONFIRMED", "license_profile": eng.license_profile} for e in args.absent_id]
        payload = eng.predict(items, age=args.age, sex=args.sex, top_k=args.top_k, use_uniform_prior=args.uniform_prior).model_dump()
    elif args.action == "calibration":
        m = next((m for m in reg["models"] if m["model_id"] == args.model_id), {})
        payload = m.get("calibration_results", {})
    elif args.action == "suggest-question":
        eng = ProbabilisticResearchEngine("ddxplus_mixed_parent_nb_v5c", cfg=cfg)
        obs = {e: "PRESENT" for e in args.evidence_id}
        obs.update({e: "ABSENT" for e in args.absent_id})
        post = stable_log_posterior(eng.model.predict_log_scores_observed(obs, age=args.age))
        nxt = select_next_question_mixed_eig(eng.model, post, set(obs.keys()), set(args.evidence_id), set(args.absent_id))
        payload = {"model_id": eng.model_id, "suggested_question": nxt}

    out_str = json.dumps(sanitize_json(payload), indent=2)
    if args.export_json:
        Path(args.export_json).write_text(out_str, encoding="utf-8")
    try:
        print(out_str, flush=True)
    except BrokenPipeError:
        import os
        try:
            sys.stdout.close()
        except Exception:
            pass
        os._exit(0)


if __name__ == "__main__":
    main()
