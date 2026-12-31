"""Stage 12: Fault-Isolated Deterministic Multi-Engine Reasoning Coordinator (Sections 27, 40, 48)."""

from __future__ import annotations

import json
import threading
import time
import uuid
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from typing import Any

from backend.app.reasoning.artifact_loader import BoundedRuntimeArtifactManager
from backend.app.reasoning.association_adapter import execute_association_adapter
from backend.app.reasoning.bayesian_adapter import execute_frozen_bayesian_adapter
from backend.app.reasoning.candidate_organizer import organize_candidates_without_fusion
from backend.app.reasoning.capability_registry import discover_engine_capabilities
from backend.app.reasoning.configuration import load_v5_0_d_config
from backend.app.reasoning.engine_router import route_engines
from backend.app.reasoning.evidence_ledger import build_ledger_from_session_payload, ledger_confirmed_only
from backend.app.reasoning.evidence_projection import project_ledger_for_engine
from backend.app.reasoning.explanation_builder import build_grounded_explanations
from backend.app.reasoning.knowledge_graph_adapter import execute_knowledge_graph_adapter
from backend.app.reasoning.license_guard import validate_session_license
from backend.app.reasoning.phenotype_adapter import execute_phenotype_adapter
from backend.app.reasoning.probabilistic_adapter import execute_v5c_probabilistic_adapter
from backend.app.reasoning.question_coordinator import coordinate_questions
from backend.app.reasoning.safety_coordinator import run_independent_safety_screen
from backend.app.reasoning.schemas import (
    CoordinatedQuestionProposal,
    EngineCoverageReport,
    EngineExecutionOutput,
    EngineRoutingDecision,
    EvidenceState,
    ReasoningOrchestrationResponse,
    ResearchAssessmentSummary,
    ResearchMode,
    RoutingStatus,
    ScoreType,
)
from backend.app.reasoning.stopping_policy import determine_stopping_and_abstention


class ReasoningCoordinator:
    """Deterministic multi-engine orchestrator with strict license, safety, score-type & timeout isolation."""

    def __init__(self, assessment_service: Any, cfg: dict[str, Any] | None = None) -> None:
        self.svc = assessment_service
        self.cfg = cfg or load_v5_0_d_config()
        self.capabilities = discover_engine_capabilities()
        self.loader = BoundedRuntimeArtifactManager(
            max_cached_association=int(self.cfg.get("max_cached_association_bundles", 3))
        )
        self.timeout_s = float(self.cfg.get("per_engine_timeout_seconds", 5.0))
        self.default_assoc_cohort = int(self.cfg.get("association_cohort_default", 4))
        self._max_workers = int(self.cfg.get("max_worker_threads", 4))
        self._max_inflight_per_engine = int(self.cfg.get("max_inflight_per_engine", 4))
        self._pool = ThreadPoolExecutor(max_workers=self._max_workers, thread_name_prefix="sympakin-eng")
        self._pool_lock = threading.Lock()
        self._inflight_counts: dict[str, int] = {}
        self._late_discarded_count = 0

    def shutdown(self) -> None:
        with self._pool_lock:
            self._pool.shutdown(wait=False, cancel_futures=True)

    def runtime_pool_metrics(self) -> dict[str, Any]:
        with self._pool_lock:
            inflight_total = sum(self._inflight_counts.values())
            per_engine = {k: v for k, v in self._inflight_counts.items() if v > 0}
        return {
            "max_workers": self._max_workers,
            "inflight_total": inflight_total,
            "inflight_per_engine": per_engine,
            "late_results_discarded": self._late_discarded_count,
            "active_process_threads": threading.active_count(),
        }

    def orchestrate(
        self,
        session_id: str,
        session_payload: dict[str, Any],
        revision: int,
        research_mode: ResearchMode | str | None = None,
        license_profile: str | None = None,
        association_cohort: int | None = None,
        explicit_setting: str | None = None,
        top_k: int = 10,
        per_engine_timeout_override: float | None = None,
    ) -> dict[str, Any]:
        """Run complete 13-step deterministic multi-engine assessment preserving legacy & safety invariants."""
        t0 = time.perf_counter()
        raw_mode = research_mode or session_payload.get("research_mode") or ResearchMode.LEGACY_BAYESIAN.value
        mode = raw_mode if isinstance(raw_mode, ResearchMode) else ResearchMode(str(getattr(raw_mode, "value", raw_mode)))
        lic = validate_session_license(str(license_profile or session_payload.get("license_profile") or "unrestricted"))
        cohort = int(association_cohort if association_cohort is not None else self.default_assoc_cohort)
        timeout = float(per_engine_timeout_override if per_engine_timeout_override is not None else self.timeout_s)

        # Step 1: Canonical evidence ledger (CONFIRMED separated strictly from PENDING!)
        ledger = build_ledger_from_session_payload(session_id, session_payload, revision=revision, include_pending=True)
        confirmed = ledger_confirmed_only(ledger)

        # Step 2: Independent safety screening unconditionally (independent of model engines!)
        mapped_init = list(session_payload.get("mapped_initial_evidence") or [])
        obs_dict = dict(session_payload.get("observed_answers") or {})
        mapped_conf = float(mapped_init[0].get("confidence", 1.0)) if mapped_init else (1.0 if obs_dict else 0.0)
        safety_res = run_independent_safety_screen(
            self.svc.safety,
            free_texts=list(session_payload.get("free_texts") or []),
            observed_answers=obs_dict,
            prior_safety_screen=session_payload.get("safety_screen"),
            mapped_confidence=mapped_conf,
        )

        # Step 3: Project CONFIRMED observations per engine & compute engineering coverage
        projs: dict[str, Any] = {}
        coverages: dict[str, EngineCoverageReport] = {}
        for eid in self.capabilities:
            pr = project_ledger_for_engine(ledger, eid, target_license=lic)
            projs[eid] = pr
            coverages[eid] = pr["coverage"]

        # Step 4: Deterministic license/scope/feature-aware engine routing
        decisions = route_engines(
            requested_mode=mode,
            session_license=lic,
            capabilities=self.capabilities,
            coverages=coverages,
            association_cohort=cohort,
            explicit_setting=explicit_setting,
        )

        # Step 5: Execute eligible engines with bounded reusable pool, hard caller deadline, & stale/late-result isolation
        engine_outputs: dict[str, EngineExecutionOutput] = {}
        q_proposals: list[CoordinatedQuestionProposal] = []
        v3_raw_probs = None
        eligible_decisions = [d for d in decisions if d.eligible]
        # Snapshot read-only inputs so background threads NEVER race on session_payload
        frozen_obs = json.loads(json.dumps(obs_dict))
        frozen_age = session_payload.get("age")
        frozen_sex = session_payload.get("sex")
        frozen_payload_snap = json.loads(json.dumps({
            "age": frozen_age,
            "sex": frozen_sex,
            "observed_answers": frozen_obs,
            "log_posterior": session_payload.get("log_posterior"),
            "questions_asked": session_payload.get("questions_asked", 0),
            "max_questions": session_payload.get("max_questions", 15),
            "question_history": session_payload.get("question_history", []),
            "stopping_reason": session_payload.get("stopping_reason"),
            "pending_question": session_payload.get("pending_question"),
        }))

        def _execute_engine_snapshot(dec: EngineRoutingDecision) -> dict[str, Any]:
            eid = dec.engine_id
            pr = projs[eid]
            if eid == "ddxplus_bayesian_eig_v3":
                return execute_frozen_bayesian_adapter(
                    self.svc,
                    frozen_payload_snap,
                    pr["records"],
                    pr["coverage"],
                    observed_answers_override=frozen_obs,
                    top_k=top_k,
                )
            if eid == "phenopacket_conditional_phenotype_v5c":
                return execute_phenotype_adapter(self.loader, confirmed, pr["records"], pr["coverage"], top_k=top_k)
            if eid.startswith("association_"):
                return execute_association_adapter(
                    self.loader, lic, cohort, confirmed, pr["records"], pr["coverage"], top_k=top_k
                )
            if eid == "knowledge_graph_v5":
                return execute_knowledge_graph_adapter(self.svc, pr["records"], pr["coverage"], license_profile=lic)
            return execute_v5c_probabilistic_adapter(
                eid,
                self.loader,
                confirmed,
                pr["records"],
                pr["coverage"],
                age=frozen_age,
                sex=frozen_sex,
                license_profile=lic,
                top_k=top_k,
            )

        def _run_guarded(dec: EngineRoutingDecision, cancel_ev: threading.Event, exec_tok: str) -> dict[str, Any] | None:
            eid = dec.engine_id
            try:
                if cancel_ev.is_set():
                    with self._pool_lock:
                        self._late_discarded_count += 1
                    return None
                res = _execute_engine_snapshot(dec)
                # Cooperative late-result check: discard silently without touching any shared session state
                if cancel_ev.is_set():
                    with self._pool_lock:
                        self._late_discarded_count += 1
                    return None
                res["_exec_token"] = exec_tok
                return res
            finally:
                with self._pool_lock:
                    cur_c = self._inflight_counts.get(eid, 0)
                    if cur_c > 0:
                        self._inflight_counts[eid] = cur_c - 1

        cancel_ev = threading.Event()
        exec_token = uuid.uuid4().hex
        submitted: dict[Any, EngineRoutingDecision] = {}

        # Always prioritize V3.1 Bayesian deterministically when eligible, submit secondary engines within backpressure bounds
        prioritized = sorted(eligible_decisions, key=lambda d: (0 if d.engine_id == "ddxplus_bayesian_eig_v3" else 1, d.engine_id))
        for dec in prioritized:
            eid = dec.engine_id
            spec = self.capabilities[eid]
            # Primary V3.1 legacy safety/diagnostic path runs synchronously under lock-free NumPy (~1ms) unless explicitly fault-injected slow
            over_cap = False
            with self._pool_lock:
                cur_inf = self._inflight_counts.get(eid, 0)
                if cur_inf >= self._max_inflight_per_engine:
                    over_cap = True
                else:
                    self._inflight_counts[eid] = cur_inf + 1
            if over_cap:
                engine_outputs[eid] = EngineExecutionOutput(
                    engine_id=eid,
                    engine_version=spec.version,
                    eligibility_status=dec.status,
                    execution_status="SHED_BACKPRESSURE",
                    score_type=spec.score_type,
                    population_scope=spec.population_scope,
                    class_set_size=spec.supported_disease_count,
                    license_profile=spec.license,
                    coverage=coverages[eid],
                    abstained=True,
                    abstention_reason="ENGINE_SATURATED_BACKPRESSURE",
                    limitations=spec.known_limitations,
                    model_evaluation_status=spec.evaluation_status,
                    error_detail=f"Inflight limit ({self._max_inflight_per_engine}) reached for engine {eid}",
                )
                continue
            fut = self._pool.submit(_run_guarded, dec, cancel_ev, exec_token)
            submitted[fut] = dec

        # Wait strictly up to one bounded deadline without ever blocking on pool.shutdown(wait=True)
        deadline = time.perf_counter() + max(0.005, timeout)
        pending_futs = set(submitted.keys())
        while pending_futs:
            rem = deadline - time.perf_counter()
            if rem <= 0:
                break
            done_futs, pending_futs = wait(pending_futs, timeout=rem, return_when=FIRST_COMPLETED)
            for fut in done_futs:
                dec = submitted[fut]
                eid = dec.engine_id
                spec = self.capabilities[eid]
                try:
                    res = fut.result(timeout=0)
                    if res is not None and res.get("_exec_token") == exec_token:
                        engine_outputs[eid] = res["output"]
                        if res.get("question_proposal") is not None:
                            q_proposals.append(res["question_proposal"])
                        if eid == "ddxplus_bayesian_eig_v3" and "raw_probs" in res:
                            v3_raw_probs = res["raw_probs"]
                except Exception as exc:
                    engine_outputs[eid] = EngineExecutionOutput(
                        engine_id=eid,
                        engine_version=spec.version,
                        eligibility_status=RoutingStatus.ARTIFACT_INVALID if "Tamper" in str(exc) or "Checksum" in str(exc) else dec.status,
                        execution_status="FAILED",
                        score_type=spec.score_type,
                        population_scope=spec.population_scope,
                        class_set_size=spec.supported_disease_count,
                        license_profile=spec.license,
                        coverage=coverages[eid],
                        abstained=True,
                        abstention_reason=f"ENGINE_FAILURE:{type(exc).__name__}",
                        limitations=spec.known_limitations,
                        model_evaluation_status=spec.evaluation_status,
                        error_detail=f"{type(exc).__name__}: {exc}",
                    )

        # Deadline expired: signal cooperative cancellation & mark incomplete futures TIMED_OUT immediately without waiting!
        if pending_futs:
            cancel_ev.set()
            for fut in pending_futs:
                cancelled_queued = fut.cancel()
                dec = submitted[fut]
                eid = dec.engine_id
                if cancelled_queued:
                    with self._pool_lock:
                        cur_c = self._inflight_counts.get(eid, 0)
                        if cur_c > 0:
                            self._inflight_counts[eid] = cur_c - 1
                spec = self.capabilities[eid]
                engine_outputs[eid] = EngineExecutionOutput(
                    engine_id=eid,
                    engine_version=spec.version,
                    eligibility_status=dec.status,
                    execution_status="TIMED_OUT",
                    score_type=spec.score_type,
                    population_scope=spec.population_scope,
                    class_set_size=spec.supported_disease_count,
                    license_profile=spec.license,
                    coverage=coverages[eid],
                    abstained=True,
                    abstention_reason="ENGINE_TIMEOUT",
                    limitations=spec.known_limitations,
                    model_evaluation_status=spec.evaluation_status,
                    error_detail=f"Timed out at bounded deadline {timeout}s (queued_cancelled={cancelled_queued}; running native threads cooperatively discarded)",
                )

        # Record non-eligible decisions cleanly in engine_outputs summary for API contract transparency
        for dec in decisions:
            if dec.engine_id not in engine_outputs and dec.engine_id in {d.engine_id for d in decisions if d.status != RoutingStatus.RESEARCH_MODE_REQUIRED}:
                spec = self.capabilities[dec.engine_id]
                engine_outputs[dec.engine_id] = EngineExecutionOutput(
                    engine_id=dec.engine_id,
                    engine_version=spec.version,
                    eligibility_status=dec.status,
                    execution_status="SKIPPED",
                    score_type=ScoreType.UNSUPPORTED,
                    population_scope=spec.population_scope,
                    class_set_size=spec.supported_disease_count,
                    license_profile=spec.license,
                    coverage=coverages[dec.engine_id],
                    abstained=True,
                    abstention_reason=dec.reason,
                    limitations=spec.known_limitations,
                    model_evaluation_status=spec.evaluation_status,
                )

        # Re-check safety with V3 posterior probs when executed
        if v3_raw_probs is not None:
            safety_res = run_independent_safety_screen(
                self.svc.safety,
                free_texts=list(session_payload.get("free_texts") or []),
                observed_answers=dict(session_payload.get("observed_answers") or {}),
                prior_safety_screen=safety_res,
                posterior_probs=v3_raw_probs,
            )

        # Step 6: Organize canonical identities without fusing scores
        org = organize_candidates_without_fusion(engine_outputs)

        # Step 7: Coordinate next questions with strict 7-tier priority & dedup
        q_coord = coordinate_questions(
            research_mode=mode,
            safety_res=safety_res,
            pending_clarifications=list(session_payload.get("pending_clarifications") or []),
            pending_proposals=list(session_payload.get("pending_proposals") or []),
            ledger=ledger,
            engine_proposals=q_proposals,
        )
        if mode == ResearchMode.LEGACY_BAYESIAN and session_payload.get("stopping_reason") is not None and session_payload.get("pending_question") is None:
            q_coord["next_question"] = None
            q_coord["reason"] = f"LEGACY_STOPPING_PRESERVED:{session_payload.get('stopping_reason')}"

        # Step 8: Stopping & abstention evaluation
        stop_info = determine_stopping_and_abstention(
            research_mode=mode,
            safety_screen=safety_res,
            engine_outputs=engine_outputs,
            next_question_available=q_coord["next_question"] is not None,
            questions_asked=int(session_payload.get("questions_asked", 0)),
            max_questions=int(session_payload.get("max_questions", 15)),
        )

        # Step 9: Grounded explanations
        unsupported_all = sorted({
            r.observation_id
            for pr in projs.values()
            for r in pr["records"]
            if not r.eligible
        })
        explanations = build_grounded_explanations(engine_outputs, unsupported_all)

        orch = ReasoningOrchestrationResponse(
            session_id=session_id,
            revision=revision,
            research_mode=mode,
            license_profile=lic,
            activation_policy=str(self.cfg.get("activation_policy", "RESEARCH_INTEGRATION_AVAILABLE_NOT_CLINICALLY_ACTIVATED")),
            safety_screen=safety_res,
            routing_decisions=decisions,
            engine_outputs=engine_outputs,
            organized_candidates=org["organized_candidates"],
            cross_engine_analysis=org["cross_engine_analysis"],
            next_question=q_coord["next_question"],
            stopping_reason=stop_info["stopping_reason"],
            explanations=explanations,
            latency_ms=round((time.perf_counter() - t0) * 1000.0, 2),
            disclaimer="Research prototype only; incompatible score types are strictly un-fused and not clinically validated.",
        )

        # Complete Section 40 ResearchAssessmentSummary
        unresolved = [o.model_dump() for o in ledger if o.confirmation_status != "CONFIRMED" and o.supersession_status == "ACTIVE"]
        supp_rels = [c.evidence_provenance[0] for c in org["organized_candidates"] if c.evidence_provenance]
        summary = ResearchAssessmentSummary(
            session_id=session_id,
            research_mode=mode,
            license_profile=lic,
            safety_status=safety_res,
            confirmed_observations=[o.model_dump() for o in confirmed],
            unresolved_observations=unresolved,
            engine_routing_decisions=decisions,
            engine_specific_results=engine_outputs,
            candidate_identities=org["organized_candidates"],
            evidence_coverage={eid: coverages[eid] for eid in engine_outputs if eid in coverages},
            uncertainty={eid: out.uncertainty for eid, out in engine_outputs.items() if out.uncertainty},
            cross_engine_agreement=org["cross_engine_analysis"],
            supporting_relationships=supp_rels[:15],
            contradicting_relationships=[{"candidate": c.display_name, "contradictions": c.contradicting_observations} for c in org["organized_candidates"] if c.contradicting_observations],
            questions_asked=list(session_payload.get("question_history") or []),
            questions_remaining=q_coord["candidates"],
            stopping_reason=stop_info["stopping_reason"],
            known_limitations=["Source-specific models & association heuristics are research prototypes only; zero general population priors."],
            model_versions={eid: out.engine_version for eid, out in engine_outputs.items()},
            research_use_disclaimer="NOT A LICENSED DOCTOR OR CLINICAL DIAGNOSIS. Scores reflect isolated source-specific or heuristic algorithms.",
        )

        return {
            "orchestration": orch,
            "summary": summary,
            "ledger": ledger,
            "question_coordination": q_coord,
        }
