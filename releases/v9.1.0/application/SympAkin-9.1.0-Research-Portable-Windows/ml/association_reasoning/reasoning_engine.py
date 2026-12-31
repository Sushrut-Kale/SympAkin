"""Typed Offline AssociationReasoningEngine & Future V5.0-D Contract (Sections 11, 51, 54)."""

from __future__ import annotations

import threading
import time
from functools import lru_cache
from pathlib import Path
from typing import Any

from ml.association_reasoning.abstention_policy import apply_abstention_policy
from ml.association_reasoning.candidate_index import CohortBundle, load_verified_cohort_bundle
from ml.association_reasoning.candidate_ranker import rank_disease_candidates
from ml.association_reasoning.configuration import load_v5_0_b_config
from ml.association_reasoning.evidence_normalizer import validate_and_partition_evidence
from ml.association_reasoning.explanation_generator import build_candidate_explanation, validate_explanation_provenance
from ml.association_reasoning.graph_store import bounded_traverse_disease_neighborhood
from ml.association_reasoning.license_policy import validate_license_profile
from ml.association_reasoning.question_selector import suggest_association_questions
from ml.association_reasoning.schemas import AssociationRankingResponse, ConfirmedEvidenceItem

_BUNDLE_LOCK = threading.Lock()


@lru_cache(maxsize=12)
def _cached_load_bundle(license_profile: str, cohort: int, artifacts_dir_str: str) -> CohortBundle:
    return load_verified_cohort_bundle(
        license_profile=license_profile,
        cohort=cohort,
        artifacts_dir=Path(artifacts_dir_str),
        verify_checksums=True,
    )


class AssociationReasoningEngine:
    """Offline, read-only research association reasoning engine (NEVER mutates patient sessions)."""

    def __init__(self, license_profile: str = "unrestricted", cohort: int = 1, artifacts_dir: Path | None = None) -> None:
        self.cfg = load_v5_0_b_config()
        self.license_profile = validate_license_profile(license_profile)
        self.cohort = int(cohort)
        self.art_dir = artifacts_dir or Path(self.cfg["artifacts_dir"])
        with _BUNDLE_LOCK:
            self.bundle = _cached_load_bundle(self.license_profile, self.cohort, str(self.art_dir))

    @classmethod
    def load_engine(cls, profile: str = "unrestricted", cohort: int = 1, artifacts_dir: Path | None = None) -> "AssociationReasoningEngine":
        return cls(license_profile=profile, cohort=cohort, artifacts_dir=artifacts_dir)

    def validate_evidence(self, evidence: list[dict[str, Any] | ConfirmedEvidenceItem]) -> dict[str, Any]:
        return validate_and_partition_evidence(evidence, set(self.bundle.symptom_ids), self.license_profile)

    def retrieve_candidates(
        self,
        evidence: list[dict[str, Any] | ConfirmedEvidenceItem],
        strategy: str = "combined",
        max_candidates: int = 500,
    ) -> dict[str, Any]:
        from ml.association_reasoning.candidate_retriever import retrieve_candidates as _ret
        val = self.validate_evidence(evidence)
        idx, sc = _ret(self.bundle, val["confirmed_present"], strategy=strategy, max_candidates=max_candidates)
        return {
            "candidate_disease_ids": [self.bundle.disease_ids[int(i)] for i in idx],
            "retrieval_scores": [round(float(x), 6) for x in sc],
            "evidence_coverage": val["coverage"].model_dump(),
        }

    def rank_candidates(
        self,
        evidence: list[dict[str, Any] | ConfirmedEvidenceItem],
        top_k: int = 10,
        retrieval_strategy: str = "combined",
        ranking_method: str = "combined_conflict_aware",
        is_hypothetical_preview: bool = False,
        include_questions: bool = True,
        **ablation_kwargs: bool,
    ) -> AssociationRankingResponse:
        t0 = time.perf_counter()
        val = self.validate_evidence(evidence)
        pos_ids = val["confirmed_present"]
        neg_ids = val["confirmed_absent"]
        ranked = rank_disease_candidates(
            self.bundle,
            pos_ids,
            neg_ids,
            retrieval_strategy=retrieval_strategy,
            ranking_method=ranking_method,
            top_k=top_k,
            max_candidates=int(self.cfg["scoring"]["retrieval_max_candidates"]),
            cfg=self.cfg,
            **ablation_kwargs,
        )
        r_idx = ranked["ranked_indices"]
        r_scores = ranked.get("ranked_scores", [])
        comps = ranked.get("components", {})

        # Map dense index -> candidate_indices row position to read per-candidate components cleanly
        cand_pos = {int(d_i): p_i for p_i, d_i in enumerate(ranked["candidate_indices"])}
        pos_rel_arr = comps.get("positive_relevance")
        cov_arr = comps.get("coverage_ratio")
        freq_arr = comps.get("freq_support")
        neg_arr = comps.get("negative_penalty")
        confl_arr = comps.get("conflict_penalty")
        warn_map = comps.get("conflict_warnings", {})

        cands_out = []
        top1_has_conflict = False
        for k_i, d_idx in enumerate(r_idx):
            ci = cand_pos[int(d_idx)]
            did = self.bundle.disease_ids[int(d_idx)]
            warns = list(warn_map.get(int(d_idx), []))
            if k_i == 0 and warns:
                top1_has_conflict = True
            cands_out.append(
                build_candidate_explanation(
                    self.bundle,
                    did,
                    float(r_scores[k_i]),
                    float(pos_rel_arr[ci]) if pos_rel_arr is not None else float(r_scores[k_i]),
                    float(cov_arr[ci]) if cov_arr is not None else 0.0,
                    float(freq_arr[ci]) if freq_arr is not None else 0.0,
                    float(neg_arr[ci]) if neg_arr is not None else 0.0,
                    float(confl_arr[ci]) if confl_arr is not None else 0.0,
                    warns,
                    pos_ids,
                    neg_ids,
                )
            )

        abst = apply_abstention_policy(val, r_scores, len(ranked["candidate_indices"]), has_conflict_top1=top1_has_conflict, cfg=self.cfg)
        q_sugs = []
        if include_questions and len(r_idx) >= 2:
            asked_set = set(pos_ids) | set(neg_ids) | set(val["uncertain_or_unknown"])
            q_sugs = suggest_association_questions(self.bundle, ranked["candidate_indices"], asked_set, method="combined", top_n=5)

        return AssociationRankingResponse(
            engine_id=self.cfg["engine_id"],
            engine_version=self.cfg["version"],
            cohort_id=f"COHORT_{self.cohort}",
            license_profile=self.license_profile,
            activation_status=self.cfg["activation_status"],
            is_hypothetical_preview=is_hypothetical_preview,
            open_set_status=abst["open_set_status"],
            abstained=abst["abstained"],
            abstention_reason=abst["abstention_reason"],
            evidence_coverage=val["coverage"],
            candidates=cands_out,
            suggested_questions=q_sugs,
            latency_ms=round((time.perf_counter() - t0) * 1000.0, 2),
        )

    def explain_candidate(self, disease_id: str, evidence: list[dict[str, Any] | ConfirmedEvidenceItem]) -> dict[str, Any]:
        if disease_id not in self.bundle.disease_to_idx:
            return {"found": False, "disease_id": disease_id, "reason": "NOT_IN_INDEXED_COHORT_OR_UNPERMITTED_LICENSE"}
        val = self.validate_evidence(evidence)
        d_idx = self.bundle.disease_to_idx[disease_id]
        import numpy as np
        from ml.association_reasoning.association_scorer import score_candidates
        sc = score_candidates(self.bundle, np.array([d_idx], dtype=np.int32), val["confirmed_present"], val["confirmed_absent"], cfg=self.cfg)
        comps = sc["components"]
        expl = build_candidate_explanation(
            self.bundle,
            disease_id,
            float(sc["scores"][0]) if len(sc["scores"]) else 0.0,
            float(comps.get("positive_relevance", [0.0])[0]) if comps else 0.0,
            float(comps.get("coverage_ratio", [0.0])[0]) if comps else 0.0,
            float(comps.get("freq_support", [0.0])[0]) if comps else 0.0,
            float(comps.get("negative_penalty", [0.0])[0]) if comps else 0.0,
            float(comps.get("conflict_penalty", [0.0])[0]) if comps else 0.0,
            list(comps.get("conflict_warnings", {}).get(d_idx, [])),
            val["confirmed_present"],
            val["confirmed_absent"],
        )
        prov_check = validate_explanation_provenance(expl)
        trav = bounded_traverse_disease_neighborhood(self.bundle, disease_id, max_depth=2, max_nodes=80)
        return {"found": True, "explanation": expl.model_dump(), "provenance_valid": prov_check, "bounded_graph": trav}

    def suggest_question(self, evidence: list[dict[str, Any] | ConfirmedEvidenceItem], top_n: int = 5, method: str = "combined") -> list[dict[str, Any]]:
        val = self.validate_evidence(evidence)
        from ml.association_reasoning.candidate_retriever import retrieve_candidates
        idx, _ = retrieve_candidates(self.bundle, val["confirmed_present"], strategy="combined", max_candidates=500)
        asked = set(val["confirmed_present"]) | set(val["confirmed_absent"]) | set(val["uncertain_or_unknown"])
        return [q.model_dump() for q in suggest_association_questions(self.bundle, idx, asked, method=method, top_n=top_n)]

    def get_coverage_status(self) -> dict[str, Any]:
        return {
            "cohort": self.cohort,
            "license_profile": self.license_profile,
            "indexed_diseases": len(self.bundle.disease_ids),
            "indexed_symptoms": len(self.bundle.symptom_ids),
            "dedup_edges": self.bundle.manifest["dedup_edges_count"],
            "load_ms": self.bundle.load_ms,
        }

    def get_engine_metadata(self) -> dict[str, Any]:
        return {
            "engine_id": self.cfg["engine_id"],
            "version": self.cfg["version"],
            "activation_status": self.cfg["activation_status"],
            "manifest": self.bundle.manifest,
        }
