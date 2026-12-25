"""V5.0-B Association Engine Adapter Preserving True Upstream Deduplication & Heuristic Semantics (Section 21)."""

from __future__ import annotations

import time
from typing import Any

from backend.app.reasoning.artifact_loader import BoundedRuntimeArtifactManager
from backend.app.reasoning.disease_identity import resolve_disease_identity
from backend.app.reasoning.evidence_projection import _load_canonical_symptom_bridge_candidates
from backend.app.reasoning.schemas import (
    CanonicalEvidenceObservation,
    CoordinatedQuestionProposal,
    EngineCandidateScore,
    EngineCoverageReport,
    EngineExecutionOutput,
    EvidenceState,
    ProjectedFeatureRecord,
    QuestionPriorityTier,
    RoutingStatus,
    ScoreType,
)


def execute_association_adapter(
    loader: BoundedRuntimeArtifactManager,
    license_profile: str,
    cohort: int,
    confirmed_obs: list[CanonicalEvidenceObservation],
    proj_records: list[ProjectedFeatureRecord],
    coverage: EngineCoverageReport,
    top_k: int = 10,
) -> dict[str, Any]:
    """Query V5.0-B CSR association bundle without ever converting relevance heuristics into probabilities."""
    t0 = time.perf_counter()
    eid = f"association_{license_profile}_cohort_{int(cohort)}"
    eng = loader.get_association_engine(license_profile=license_profile, cohort=int(cohort))

    obs_map = {obs.observation_id: obs for obs in confirmed_obs}
    cand_bridge = _load_canonical_symptom_bridge_candidates()
    ev_list: list[dict[str, Any]] = []
    seen_csids: set[str] = set()
    for r in proj_records:
        if not r.eligible or not r.target_feature:
            continue
        obs = obs_map.get(r.observation_id)
        if not obs:
            continue
        csid = r.target_feature
        if csid not in eng.bundle.symptom_to_idx:
            # Resolve indexed CANSYM_* node from verified DDXPlus crosswalk candidates without modifying frozen CSR bundles
            alt_cands = cand_bridge.get(obs.original_source_concept) or cand_bridge.get(str(obs.canonical_concept_id)) or []
            matched = next((c for c in alt_cands if c in eng.bundle.symptom_to_idx), None)
            if matched is None:
                continue
            csid = matched
        if csid in seen_csids:
            continue
        seen_csids.add(csid)
        ev_list.append({
            "canonical_evidence_id": csid,
            "evidence_state": obs.evidence_state.value,
            "confirmation_status": "CONFIRMED",
            "temporality": obs.temporality,
            "experiencer": obs.experiencer,
            "license_profile": license_profile,
        })

    resp = eng.rank_candidates(ev_list, top_k=top_k, include_questions=True)
    cands: list[EngineCandidateScore] = []
    for c in resp.candidates:
        ident = resolve_disease_identity(c.canonical_disease_id, eid, c.preferred_name)
        cands.append(
            EngineCandidateScore(
                raw_class_id=c.canonical_disease_id,
                canonical_disease_id=ident["canonical_disease_id"],
                display_name=ident["display_name"],
                disease_type=ident["disease_type"],
                score_value=round(float(c.association_score), 6),
                score_type=ScoreType.ASSOCIATION_RELEVANCE_SCORE,
                prior_semantics="NONE_ASSOCIATION_HEURISTIC_NOT_PROBABILITY",
                supporting_observations=list(c.matched_present_evidence),
                contradicting_observations=list(c.contradictory_excluded_evidence),
                missing_information=list(c.unknown_relationship_evidence),
                provenance=[p.model_dump() for p in c.source_provenance_traces[:8]],
                limitations=list(c.limitations),
            )
        )

    q_prop = None
    if resp.suggested_questions:
        sq = resp.suggested_questions[0]
        q_prop = CoordinatedQuestionProposal(
            question_id=sq.question_id,
            canonical_evidence_target=sq.canonical_symptom_id,
            question_text=sq.normalized_question,
            answer_schema={"data_type": "B", "possible_values": []},
            source_engine=eid,
            priority_tier=QuestionPriorityTier.ASSOCIATION_EXPLORATION,
            question_utility_type=ScoreType.HEURISTIC_QUESTION_UTILITY,
            utility_value=round(float(sq.discrimination_score), 6),
            prerequisites=[],
            expected_answerability=sq.answerability_class,
            license=license_profile,
            provenance=f"{eid}::heuristic_discrimination",
        )

    return {
        "output": EngineExecutionOutput(
            engine_id=eid,
            engine_version="5.0.0-b",
            eligibility_status=RoutingStatus.ELIGIBLE,
            execution_status="ABSTAINED" if resp.abstained else "EXECUTED",
            score_type=ScoreType.ASSOCIATION_RELEVANCE_SCORE,
            population_scope=f"Expanded medical KG ({license_profile} cohort {cohort})",
            class_set_size=len(eng.bundle.disease_ids),
            license_profile=license_profile,
            coverage=coverage,
            abstained=resp.abstained,
            abstention_reason=resp.abstention_reason,
            uncertainty={"open_set_status": resp.open_set_status.value},
            candidates=cands,
            explanations=[{"summary": f"Retrieved & ranked {len(cands)} expanded candidates via lineage-deduplicated CSR association heuristics."}],
            limitations=["Association relevance heuristics are NOT disease probabilities and NOT clinically validated."],
            model_evaluation_status="BLOCKED_PENDING_HUMAN_AND_CLINICAL_QUALIFICATION",
            latency_ms=round((time.perf_counter() - t0) * 1000.0, 2),
        ),
        "question_proposal": q_prop,
    }
