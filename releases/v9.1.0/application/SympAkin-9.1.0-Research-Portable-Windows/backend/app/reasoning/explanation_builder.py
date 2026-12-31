"""Stage 18a: Grounded Evidence-Aware Multi-Engine Explanation Builder (Section 39)."""

from __future__ import annotations

from typing import Any

from backend.app.reasoning.schemas import EngineExecutionOutput
from backend.app.reasoning.score_semantics import describe_score_type


def build_grounded_explanations(
    engine_outputs: dict[str, EngineExecutionOutput],
    unsupported_observations: list[str],
) -> list[dict[str, Any]]:
    """Generate strictly factual, source-grounded explanations avoiding fabricated causal claims."""
    explanations: list[dict[str, Any]] = []
    for eid, out in engine_outputs.items():
        if out.execution_status == "FAILED":
            explanations.append({
                "engine_id": eid,
                "status": "FAILED",
                "explanation": f"Engine '{eid}' failed safely ({out.error_detail}); independent safety & remaining engines unaffected.",
            })
            continue
        if out.execution_status == "SKIPPED":
            explanations.append({
                "engine_id": eid,
                "status": "SKIPPED",
                "score_meaning": describe_score_type(out.score_type),
                "explanation": f"Engine '{eid}' was not executed ({out.abstention_reason or out.eligibility_status.value}).",
            })
            continue
        top_c = out.candidates[0] if out.candidates else None
        explanations.append({
            "engine_id": eid,
            "score_type": out.score_type.value,
            "score_meaning": describe_score_type(out.score_type),
            "what_score_does_not_mean": "Does NOT constitute a clinically validated medical diagnosis, general population prevalence, or causal proof.",
            "top_candidate": {
                "display_name": top_c.display_name,
                "score_value": top_c.score_value,
                "supporting_observations": top_c.supporting_observations,
                "contradicting_observations": top_c.contradicting_observations,
                "missing_information": top_c.missing_information,
                "source_provenance": top_c.provenance,
            } if top_c else None,
            "unsupported_observations": unsupported_observations,
            "abstained": out.abstained,
            "abstention_reason": out.abstention_reason,
            "limitations": out.limitations,
        })
    return explanations
