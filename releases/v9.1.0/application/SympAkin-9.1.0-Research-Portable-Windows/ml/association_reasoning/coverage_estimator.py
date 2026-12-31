"""Per-Candidate Evidence Coverage & Capabilities Mapper (Sections 7 & 29)."""

from __future__ import annotations

from typing import Any

from ml.association_reasoning.candidate_index import CohortBundle
from ml.association_reasoning.schemas import ReasoningCapability


def get_disease_capabilities(meta: dict[str, Any]) -> list[ReasoningCapability]:
    caps: list[ReasoningCapability] = []
    tier = str(meta.get("eligibility_tier") or "TIER_C")
    if tier == "TIER_A1":
        caps.append(ReasoningCapability.PATIENT_LEVEL_PROBABILISTIC_RESEARCH)
    if tier in ("TIER_A1", "TIER_A2") or int(meta.get("quantitative_relationship_count", 0)) > 0:
        caps.append(ReasoningCapability.QUANTITATIVE_ASSOCIATION_RESEARCH)
    if tier in ("TIER_A1", "TIER_A2", "TIER_B"):
        caps.append(ReasoningCapability.QUALITATIVE_ASSOCIATION_RESEARCH)
    if not caps:
        caps.append(ReasoningCapability.KNOWLEDGE_RETRIEVAL_ONLY)
    return caps


def inspect_candidate_coverage(
    bundle: CohortBundle,
    disease_id: str,
    confirmed_present_ids: list[str],
    confirmed_absent_ids: list[str],
) -> dict[str, Any]:
    """Compute matched, unmatched, contradictory & unknown-relationship observations for one candidate disease."""
    edges = bundle.dis_to_edges.get(disease_id, [])
    pos_set = {str(e["canonical_symptom_id"]) for e in edges if e["evidence_polarity"] != "ABSENT"}
    excl_set = {str(e["canonical_symptom_id"]) for e in edges if e["evidence_polarity"] == "ABSENT"}

    matched_pos = [s for s in confirmed_present_ids if s in pos_set]
    unmatched_pos = [s for s in confirmed_present_ids if s not in pos_set and s not in excl_set]
    contradictory = [s for s in confirmed_present_ids if s in excl_set]
    unknown_rel = [s for s in confirmed_absent_ids if s not in pos_set and s not in excl_set]

    matched_edges = [e for e in edges if str(e["canonical_symptom_id"]) in set(matched_pos) | set(contradictory)]
    indep_fams = len({str(e.get("independent_upstream_family")) for e in matched_edges})
    return {
        "matched_present": matched_pos,
        "unmatched_present": unmatched_pos,
        "contradictory_excluded": contradictory,
        "unknown_relationship": unknown_rel,
        "independent_lineages_supporting": indep_fams,
        "matched_edges": matched_edges,
    }
