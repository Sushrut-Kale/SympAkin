"""Stages 8-22 Runner: Statistical, Bridge, Security, Open-Set, NLP, 320 Conversations & Safety Evaluation."""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path("S:/SympAkin")
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ml.evaluation.v5_0_e.configuration import ensure_v5_0_e_dirs, load_v5_0_e_config, sanitize_json, write_clean_json
from ml.evaluation.v5_0_e.nlp_conversation_safety_evaluator import (
    evaluate_320_conversations_and_e2e_reliability,
    evaluate_nlp_regression_and_human_queue,
    evaluate_safety_and_explanations,
)
from ml.evaluation.v5_0_e.projection_and_security_evaluators import (
    evaluate_bridge_projection_and_ledger,
    evaluate_confirmation_security_routing_and_identity,
    evaluate_open_set_8_categories,
)
from ml.evaluation.v5_0_e.statistical_evaluators import (
    evaluate_association_and_coverage,
    evaluate_bayesian_and_questioning,
    evaluate_source_models_and_phenotypes,
)


def main() -> None:
    t0 = time.perf_counter()
    cfg = load_v5_0_e_config()
    dirs = ensure_v5_0_e_dirs(cfg)
    res_dir = dirs["artifacts"] / "results"

    bayes_q = evaluate_bayesian_and_questioning(cfg)
    write_clean_json(res_dir / "bayesian_and_questioning.json", bayes_q)

    assoc_cov = evaluate_association_and_coverage()
    write_clean_json(res_dir / "association_and_coverage.json", assoc_cov)

    src_pheno = evaluate_source_models_and_phenotypes()
    write_clean_json(res_dir / "source_models_and_phenotypes.json", src_pheno)

    bridge_proj = evaluate_bridge_projection_and_ledger()
    write_clean_json(res_dir / "bridge_projection_ledger.json", bridge_proj)

    sec_route = evaluate_confirmation_security_routing_and_identity()
    write_clean_json(res_dir / "security_routing_identity.json", sec_route)

    open_set = evaluate_open_set_8_categories()
    write_clean_json(res_dir / "open_set_8_categories.json", open_set)

    nlp_reg = evaluate_nlp_regression_and_human_queue()
    write_clean_json(res_dir / "nlp_regression_human_queue.json", nlp_reg)

    conv_320 = evaluate_320_conversations_and_e2e_reliability(
        int(cfg["statistical_protocol"].get("conversation_scenarios_target", 320))
    )
    write_clean_json(res_dir / "conversation_320_and_e2e.json", conv_320)

    saf_exp = evaluate_safety_and_explanations()
    write_clean_json(res_dir / "safety_and_explanations.json", saf_exp)

    print(json.dumps(sanitize_json({
        "status": "OK",
        "elapsed_s": round(time.perf_counter() - t0, 2),
        "validate_top1": bayes_q["validate_full_info"]["top1"],
        "cohort4_res_recall10": assoc_cov["patient_level_ddx_retrieval_eval"]["cohort_4_research_only"]["recall_at_k"]["top10"],
        "conv_320_loops": conv_320["infinite_loops"],
        "confirm_override_status": sec_route["confirmation_security"]["confirm_with_overridden_polarity_status"],
        "defects_detected_stage13": len(sec_route["defects_detected"]),
        "safety_urgent_pass": f"{saf_exp['urgent_regression_passed']}/{saf_exp['urgent_regression_total']}",
    }), indent=2))


if __name__ == "__main__":
    main()
