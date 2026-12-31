"""Stages 13-14: Canonical Candidate Organization, Agreement & Disagreement Analysis Without Score Fusion (Sections 28-30)."""

from __future__ import annotations

from collections import defaultdict
from typing import Any

from backend.app.reasoning.schemas import (
    EngineExecutionOutput,
    ScoreType,
    UnifiedCandidateEntry,
)


def organize_candidates_without_fusion(
    engine_outputs: dict[str, EngineExecutionOutput],
) -> dict[str, Any]:
    """Group candidate diseases by canonical identity while keeping score types strictly un-fused."""
    grouped: dict[str, dict[str, Any]] = {}
    top_by_engine: dict[str, str] = {}

    for eid, out in engine_outputs.items():
        if out.execution_status != "EXECUTED" or not out.candidates:
            continue
        top_by_engine[eid] = str(out.candidates[0].canonical_disease_id or out.candidates[0].raw_class_id)
        for rank_i, cand in enumerate(out.candidates, start=1):
            cid = str(cand.canonical_disease_id or cand.raw_class_id)
            if cid.startswith("GENETIC_SUSCEPTIBILITY"):
                continue
            ent = grouped.setdefault(
                cid,
                {
                    "canonical_disease_id": cid,
                    "display_name": cand.display_name,
                    "synonyms": set(),
                    "disease_type": cand.disease_type,
                    "supporting_engines": [],
                    "per_engine_outputs": {},
                    "score_types": {},
                    "supporting_observations": set(),
                    "contradicting_observations": set(),
                    "missing_information": set(),
                    "evidence_provenance": [],
                    "license": out.license_profile,
                    "evaluation_status": out.model_evaluation_status,
                },
            )
            ent["synonyms"].add(cand.raw_class_id)
            ent["supporting_engines"].append(eid)
            ent["per_engine_outputs"][eid] = {
                "rank": rank_i,
                "score_value": cand.score_value,
                "score_type": cand.score_type.value,
                "prior_semantics": cand.prior_semantics,
            }
            ent["score_types"][eid] = cand.score_type
            ent["supporting_observations"].update(cand.supporting_observations)
            ent["contradicting_observations"].update(cand.contradicting_observations)
            ent["missing_information"].update(cand.missing_information)
            ent["evidence_provenance"].extend(cand.provenance[:3])

    organized = [
        UnifiedCandidateEntry(
            canonical_disease_id=v["canonical_disease_id"],
            display_name=v["display_name"],
            synonyms=sorted(v["synonyms"]),
            disease_type=v["disease_type"],
            supporting_engines=list(dict.fromkeys(v["supporting_engines"])),
            per_engine_outputs=v["per_engine_outputs"],
            score_types=v["score_types"],
            supporting_observations=sorted(v["supporting_observations"]),
            contradicting_observations=sorted(v["contradicting_observations"]),
            missing_information=sorted(v["missing_information"]),
            evidence_provenance=v["evidence_provenance"][:8],
            license=v["license"],
            evaluation_status=v["evaluation_status"],
        )
        for v in grouped.values()
    ]
    # Sort deterministically by engine support count then canonical ID (never summing incompatible numerical scores!)
    organized.sort(key=lambda c: (-len(c.supporting_engines), c.canonical_disease_id))

    # Cross-engine agreement & structured disagreement diagnostics (Section 29 & 30)
    multi_supported = [c.canonical_disease_id for c in organized if len(c.supporting_engines) >= 2]
    disagreements: list[dict[str, Any]] = []
    if len(top_by_engine) >= 2 and len(set(top_by_engine.values())) > 1:
        disagreements.append({
            "type": "TOP_CANDIDATE_DIVERGENCE_ACROSS_ENGINES",
            "top_candidates_by_engine": top_by_engine,
            "causes": [
                "Distinct score semantics & class sets (49 synthetic DDXPlus vs 14 ED billing vs 13,079 KG associations).",
                "Distinct projection coverage across DDX_* vs NAMCS_RFV vs CANSYM_* features.",
                "Agreement among DDXPlus-trained models shares upstream training lineage and is NOT independent corroboration.",
            ],
        })

    # Shared-lineage caution note
    ddx_active = [e for e in top_by_engine if "ddxplus" in e]
    shared_lineage_note = (
        f"Engines {ddx_active} share identical upstream DDXPlus synthetic data lineage."
        if len(ddx_active) >= 2
        else "Each active engine uses distinct score semantics; scores are never normalized or summed across engines."
    )

    return {
        "organized_candidates": organized,
        "cross_engine_analysis": {
            "executed_engines_with_candidates": sorted(top_by_engine.keys()),
            "top_candidate_by_engine": top_by_engine,
            "overlapping_canonical_diseases_count": len(multi_supported),
            "overlapping_canonical_diseases": multi_supported[:15],
            "disagreements": disagreements,
            "independence_warning": shared_lineage_note,
            "incompatible_score_fusion_performed": False,
        },
    }
