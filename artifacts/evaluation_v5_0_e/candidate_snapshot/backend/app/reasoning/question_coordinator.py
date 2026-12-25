"""Stages 14-15: 7-Tier Adaptive Question Coordinator with Cross-Engine Deduplication (Sections 31-35)."""

from __future__ import annotations

from typing import Any

from backend.app.reasoning.evidence_dependency_graph import load_ddxplus_crosswalk_lookup
from backend.app.reasoning.evidence_ledger import ledger_confirmed_only
from backend.app.reasoning.schemas import (
    CanonicalEvidenceObservation,
    CoordinatedQuestionProposal,
    EvidenceState,
    QuestionPriorityTier,
    ResearchMode,
    ScoreType,
)


def coordinate_questions(
    research_mode: ResearchMode,
    safety_res: dict[str, Any],
    pending_clarifications: list[dict[str, Any]],
    pending_proposals: list[dict[str, Any]],
    ledger: list[CanonicalEvidenceObservation],
    engine_proposals: list[CoordinatedQuestionProposal],
    declined_or_unknown_targets: set[str] | None = None,
) -> dict[str, Any]:
    """Select highest-priority non-duplicate question honoring 7-tier hierarchy & preserving V3.1 in LEGACY_BAYESIAN."""
    # Tier 1: Urgent Safety Interruption halts non-urgent questioning immediately
    if safety_res.get("escalation_required"):
        return {
            "next_question": None,
            "candidates": [],
            "deduplicated_count": 0,
            "reason": "TIER_1_URGENT_SAFETY_ESCALATION_ACTIVE",
        }
    if safety_res.get("status") == "UNSUPPORTED_PRESENTATION":
        return {
            "next_question": None,
            "candidates": [],
            "deduplicated_count": 0,
            "reason": "UNSUPPORTED_PRESENTATION_ABSTAIN",
        }

    confirmed = ledger_confirmed_only(ledger)
    answered_targets = {obs.original_source_concept for obs in confirmed} | {obs.canonical_concept_id for obs in confirmed}
    active_present = {obs.original_source_concept for obs in confirmed if obs.evidence_state == EvidenceState.PRESENT}
    blocked_targets = set(declined_or_unknown_targets or set())
    for obs in confirmed:
        if obs.evidence_state in (EvidenceState.UNKNOWN, EvidenceState.UNCERTAIN):
            blocked_targets.add(obs.original_source_concept)
            blocked_targets.add(obs.canonical_concept_id)

    cw_lk = load_ddxplus_crosswalk_lookup()
    all_proposals: list[CoordinatedQuestionProposal] = []

    # Tier 2: Ambiguous / Contradictory Clarification
    for cl in pending_clarifications:
        tgt = str(cl.get("target_evidence_id") or cl.get("trigger_text") or cl.get("clarification_id"))
        all_proposals.append(
            CoordinatedQuestionProposal(
                question_id=str(cl.get("clarification_id") or f"CLAR_{tgt}"),
                canonical_evidence_target=tgt,
                question_text=str(cl.get("prompt") or cl.get("question_text") or f"Please clarify: {tgt}"),
                answer_schema={"data_type": "CLARIFICATION", "options": cl.get("options", [])},
                source_engine="conversation_clarification_manager",
                priority_tier=QuestionPriorityTier.CONTRADICTION_OR_AMBIGUITY_CLARIFICATION,
                question_utility_type=ScoreType.HEURISTIC_QUESTION_UTILITY,
                utility_value=1.0,
                license="unrestricted",
                provenance="clarification_manager",
            )
        )

    # Tier 3: Pending NLP Evidence Confirmation
    active_props = [p for p in pending_proposals if p.get("status") in ("AWAITING_CONFIRMATION", "PROPOSED")]
    if active_props:
        p0 = active_props[0]
        tgt = str(p0.get("evidence_id") or p0.get("canonical_id") or p0.get("proposal_id"))
        all_proposals.append(
            CoordinatedQuestionProposal(
                question_id=f"CONFIRM_{p0.get('proposal_id', tgt)}",
                canonical_evidence_target=tgt,
                question_text=f"Please confirm whether '{p0.get('display_name') or p0.get('trigger_text') or tgt}' is {p0.get('proposed_assertion', 'PRESENT')}.",
                answer_schema={"data_type": "CONFIRMATION", "proposal_id": p0.get("proposal_id")},
                source_engine="confirmation_first_gate",
                priority_tier=QuestionPriorityTier.PENDING_PROPOSAL_CONFIRMATION,
                question_utility_type=ScoreType.HEURISTIC_QUESTION_UTILITY,
                utility_value=1.0,
                license="unrestricted",
                provenance="confirmation_first_manager",
            )
        )

    # Tier 4-6: Engine proposals (Legacy Bayesian EIG preserved first in LEGACY_BAYESIAN!)
    for qp in engine_proposals:
        # Check Tier 4 prerequisite injection if child proposed before confirmed parent
        missing_pars = [par for par in qp.prerequisites if par not in active_present and par not in blocked_targets]
        if missing_pars and qp.source_engine != "ddxplus_bayesian_eig_v3":
            par0 = missing_pars[0]
            rec = cw_lk["by_eid"].get(par0, {})
            all_proposals.append(
                CoordinatedQuestionProposal(
                    question_id=f"PREREQ_{par0}",
                    canonical_evidence_target=par0,
                    question_text=str(rec.get("english_label") or f"Prerequisite check for {par0}"),
                    answer_schema={"data_type": str(rec.get("data_type") or "B"), "possible_values": list(rec["possible_values"]) if rec.get("possible_values") is not None else []},
                    source_engine="evidence_dependency_resolver",
                    priority_tier=QuestionPriorityTier.REQUIRED_PREREQUISITE,
                    question_utility_type=qp.question_utility_type,
                    utility_value=qp.utility_value,
                    prerequisites=[],
                    license=qp.license,
                    provenance="evidence_dependency_graph",
                )
            )
        all_proposals.append(qp)

    # Cross-engine deduplication preserving distinct score scales cleanly
    seen_canonical_targets: set[str] = set()
    kept: list[CoordinatedQuestionProposal] = []
    dedup_cnt = 0

    # Sort strictly by (priority_tier asc, same-tier utility desc, question_id) WITHOUT comparing EIG vs heuristic across tiers!
    all_proposals.sort(key=lambda q: (int(q.priority_tier), -float(q.utility_value), q.question_id))
    for q in all_proposals:
        norm_tgt = q.canonical_evidence_target
        # Canonical bridge equivalence check for dedup
        canon_equiv = norm_tgt
        if norm_tgt in cw_lk["by_eid"]:
            raw_cs = cw_lk["by_eid"][norm_tgt].get("canonical_symptom_ids")
            cids = list(raw_cs) if raw_cs is not None else []
            if len(cids) > 0:
                canon_equiv = str(cids[0])
        is_answered_or_blocked = (
            norm_tgt in answered_targets
            or canon_equiv in answered_targets
            or norm_tgt in blocked_targets
            or canon_equiv in blocked_targets
        )
        # Never block Tier 2 clarification or Tier 3 pending confirmation!
        if q.priority_tier.value >= QuestionPriorityTier.REQUIRED_PREREQUISITE.value and is_answered_or_blocked:
            dedup_cnt += 1
            continue
        dedup_key = f"{int(q.priority_tier)}::{canon_equiv}"
        if canon_equiv in seen_canonical_targets:
            dedup_cnt += 1
            continue
        seen_canonical_targets.add(canon_equiv)
        kept.append(q)

    # In LEGACY_BAYESIAN without pending safety/clarification, guarantee exact frozen V3.1 question proposal!
    if research_mode == ResearchMode.LEGACY_BAYESIAN:
        v3_qs = [q for q in kept if q.source_engine == "ddxplus_bayesian_eig_v3"]
        if v3_qs and not pending_clarifications and not active_props:
            return {
                "next_question": v3_qs[0],
                "candidates": kept,
                "deduplicated_count": dedup_cnt,
                "reason": "LEGACY_BAYESIAN_PRESERVED",
            }

    return {
        "next_question": kept[0] if kept else None,
        "candidates": kept,
        "deduplicated_count": dedup_cnt,
        "reason": f"SELECTED_TIER_{kept[0].priority_tier.name}" if kept else "NO_ELIGIBLE_QUESTIONS",
    }
