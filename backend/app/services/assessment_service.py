"""Phase 9 Assessment Service: Deterministic State Machine, Probabilistic Inference, EIG, Safety & KG."""

from __future__ import annotations

import hashlib
import json
import sys
from dataclasses import asdict
from pathlib import Path
from typing import Any

import numpy as np

ROOT = Path(r"S:\SympAkin")
sys.path.insert(0, str(ROOT))

from backend.app.config.settings import Settings  # noqa: E402
from backend.app.core.exceptions import (  # noqa: E402
    InvalidStateTransitionError,
    ModelArtifactError,
    SafetySubsystemUnavailableError,
    ValidationInputError,
)
from backend.app.explainability.explainer import build_assessment_explanation  # noqa: E402
from backend.app.inference.math_engine import (  # noqa: E402
    EPS,
    apply_temperature_scaling_log_probs,
    binary_evidence_log_likelihood,
    shannon_entropy_bits,
)
from backend.app.knowledge_graph.retriever import KnowledgeGraphRetriever  # noqa: E402
from backend.app.questioning.eig_policy import (  # noqa: E402
    evaluate_stopping_criteria,
    filter_eligible_evidences,
    select_next_question_eig,
)
from backend.app.safety.screener import SafetyScreener, SafetySubsystemError  # noqa: E402
from backend.app.schemas.assessment import (  # noqa: E402
    ALLOWED_TRANSITIONS,
    AssessmentState,
    TERMINAL_STATES,
)
from backend.app.sessions.repository import SessionRepository  # noqa: E402
from backend.app.terminology.resolver import TerminologyResolver  # noqa: E402
from ml.model_registry.registry import ModelCompatibilityError, load_verified_bayesian_artifact  # noqa: E402
from nlp.hybrid.hybrid_pipeline import HybridMedicalNLPPipeline  # noqa: E402
from nlp.integration.evidence_mapper import CANONICAL_TO_DDXPLUS  # noqa: E402
from nlp.worker.worker_client import LocalNLPWorkerClient, WorkerUnavailableError  # noqa: E402


RESEARCH_DISCLAIMER = (
    "SympAkin V3 is an adaptive medical assessment research prototype only. "
    "Calibrated benchmark scores reflect DDXPlus synthetic pathology priors and are NOT clinical diagnostic probabilities."
)


class AssessmentService:
    """Stateful orchestrator enforcing state machine, safety, privacy, and leakage boundaries."""

    def __init__(
        self,
        settings: Settings,
        safety_screener: SafetyScreener | None = None,
        nlp_pipeline: HybridMedicalNLPPipeline | None = None,
    ) -> None:
        self.settings = settings
        try:
            arrays, manifest = load_verified_bayesian_artifact(
                settings.model_dir,
                expected_dataset_version=settings.dataset_snapshot_version,
            )
        except ModelCompatibilityError as exc:
            raise ModelArtifactError(str(exc)) from exc

        meta_p = settings.model_dir / "ddxplus_metadata.json"
        if not meta_p.exists():
            raise ModelArtifactError(f"Missing model metadata file: {meta_p}")
        meta = json.loads(meta_p.read_text(encoding="utf-8"))

        self.manifest = manifest
        self.diseases: list[dict[str, Any]] = meta["diseases"]
        self.vocab_tokens: list[str] = meta["vocab_tokens"]
        self.token_to_idx: dict[str, int] = meta["token_to_idx"]
        self.base_evidences: list[str] = meta["base_evidences"]
        self.base_ev_to_idx: dict[str, int] = meta["base_evidence_to_idx"]
        self.evidence_questions: dict[str, dict[str, Any]] = meta["evidence_questions"]

        self.prior_probs: np.ndarray = arrays["prior_probs"]
        self.log_prior: np.ndarray = arrays["log_prior"]
        self.p_tok_given_d: np.ndarray = arrays["p_tok_given_d"]
        self.p_base_given_d: np.ndarray = arrays["p_base_given_d"]
        self.p_sex_m_given_d: np.ndarray = arrays["p_sex_m_given_d"]
        self.p_age_b_given_d: np.ndarray = arrays["p_age_b_given_d"]
        self.age_edges: np.ndarray = arrays["age_edges"]
        self.temperature: float = float(arrays["temperature"][0])

        self.terminology = TerminologyResolver(meta_p)
        self.kg_retriever = KnowledgeGraphRetriever()
        self.safety = safety_screener if safety_screener is not None else SafetyScreener(initialized=True)
        self.sessions = SessionRepository(
            db_path=settings.session_db_path,
            ttl_seconds=settings.session_ttl_seconds,
        )
        self._owns_worker = False
        if nlp_pipeline is not None:
            self.nlp_pipeline = nlp_pipeline
        else:
            worker_client = None
            if settings.nlp_worker_url:
                worker_client = LocalNLPWorkerClient(
                    base_url=settings.nlp_worker_url,
                    token=settings.nlp_worker_token,
                    license_profile=settings.nlp_license_profile,
                )
            elif settings.nlp_auto_spawn_worker and settings.nlp_license_profile == "research_only":
                try:
                    worker_client = LocalNLPWorkerClient(
                        license_profile=settings.nlp_license_profile,
                        auto_spawn=True,
                    )
                    self._owns_worker = True
                except WorkerUnavailableError:
                    worker_client = None
            self.nlp_pipeline = HybridMedicalNLPPipeline(
                license_profile=settings.nlp_license_profile,
                worker_client=worker_client,
                allow_fallback_to_rules=True,
            )

    def shutdown(self) -> None:
        if self._owns_worker and getattr(self.nlp_pipeline, "worker_client", None) is not None:
            self.nlp_pipeline.worker_client.shutdown()

    def _assert_transition(self, cur: AssessmentState, target: AssessmentState) -> None:
        if target not in ALLOWED_TRANSITIONS[cur]:
            raise InvalidStateTransitionError(cur.value, target.value)

    def _initial_log_posterior(
        self,
        age: float | None,
        sex: str | None,
        observed_answers: dict[str, dict[str, Any]],
    ) -> np.ndarray:
        lp = self.log_prior.copy()
        if sex == "M":
            lp += np.log(np.clip(self.p_sex_m_given_d, EPS, 1.0 - EPS))
        elif sex == "F":
            lp += np.log(np.clip(1.0 - self.p_sex_m_given_d, EPS, 1.0 - EPS))
        if age is not None:
            ab = int(np.searchsorted(self.age_edges[1:-1], float(age), side="right"))
            lp += np.log(np.clip(self.p_age_b_given_d[ab, :], EPS, 1.0 - EPS))

        for eid, ans_obj in observed_answers.items():
            lp += self._delta_for_observation(eid, ans_obj["presence_status"], ans_obj.get("value"))
        return lp

    def _delta_for_observation(
        self,
        eid: str,
        presence_status: str,
        value: Any = None,
    ) -> np.ndarray:
        st = presence_status.upper()
        if st in ("UNKNOWN", "UNCERTAIN", "NOT_ASKED", "NOT_APPLICABLE"):
            return np.zeros(len(self.diseases), dtype=np.float64)

        # If categorical/multi-choice token exists in training vocab, use exact token likelihood when PRESENT
        if st == "PRESENT" and value is not None:
            tok = f"{eid}@{value}"
            if tok in self.token_to_idx:
                ti = self.token_to_idx[tok]
                return np.log(np.clip(self.p_tok_given_d[ti, :], EPS, 1.0 - EPS))

        b_idx = self.base_ev_to_idx.get(eid)
        if b_idx is None:
            return np.zeros(len(self.diseases), dtype=np.float64)
        return binary_evidence_log_likelihood(self.p_base_given_d[b_idx, :], st)

    def _format_question(self, qscore) -> dict[str, Any] | None:
        if qscore is None:
            return None
        em = self.evidence_questions.get(qscore.evidence_id, {})
        return {
            "evidence_id": qscore.evidence_id,
            "question_text": qscore.question_text,
            "data_type": qscore.data_type,
            "possible_values": em.get("possible_values", []),
            "expected_information_gain_bits": round(qscore.expected_information_gain, 6),
            "reason": qscore.reason,
        }

    def start_assessment(
        self,
        age: float | None,
        sex: str | None,
        chief_complaint: str,
        max_questions: int | None = None,
        include_kg_context: bool = True,
    ) -> dict[str, Any]:
        try:
            self.safety.verify_available()
        except SafetySubsystemError as exc:
            raise SafetySubsystemUnavailableError(str(exc)) from exc

        matches = self.terminology.resolve_ddxplus_evidence(chief_complaint, top_k=3)
        top_conf = float(matches[0]["confidence"]) if matches else 0.0
        observed_answers: dict[str, dict[str, Any]] = {}
        if matches and top_conf >= 0.5:
            init_eid = matches[0]["evidence_id"]
            observed_answers[init_eid] = {"presence_status": "PRESENT", "value": None}

        lp = self._initial_log_posterior(age, sex, observed_answers)
        probs = apply_temperature_scaling_log_probs(lp, self.temperature)
        entropy_bits = shannon_entropy_bits(probs)

        try:
            safety_res = self.safety.screen(
                free_text_inputs=[chief_complaint],
                observed_answers=observed_answers,
                posterior_probs=probs,
                mapped_initial_confidence=top_conf,
            )
        except SafetySubsystemError as exc:
            raise SafetySubsystemUnavailableError(str(exc)) from exc

        max_q = max_questions or self.settings.default_max_questions
        stopping_reason = None
        abstained = False
        next_q = None
        q_history: list[dict[str, Any]] = []

        cur_state = AssessmentState.CREATED
        self._assert_transition(cur_state, AssessmentState.SAFETY_SCREENING)
        cur_state = AssessmentState.SAFETY_SCREENING

        if safety_res.escalation_required:
            target_state = AssessmentState.ESCALATION_REQUIRED
            stopping_reason = "EMERGENCY_ESCALATION_TRIGGERED"
        elif safety_res.status == "UNSUPPORTED_PRESENTATION":
            target_state = AssessmentState.UNSUPPORTED_PRESENTATION
            stopping_reason = "UNSUPPORTED_PRESENTATION"
            abstained = True
        else:
            eligible = filter_eligible_evidences(self.base_evidences, self.evidence_questions, observed_answers, age, sex)
            qscore = select_next_question_eig(probs, eligible, self.base_ev_to_idx, self.p_base_given_d, self.evidence_questions)
            next_q = self._format_question(qscore)
            if next_q is None:
                target_state = AssessmentState.INSUFFICIENT_EVIDENCE
                stopping_reason = "ELIGIBLE_QUESTIONS_EXHAUSTED"
                abstained = True
            else:
                target_state = AssessmentState.QUESTION_PENDING
                q_history.append({"step": 1, "evidence_id": next_q["evidence_id"], "eig_bits": next_q["expected_information_gain_bits"], "reason": next_q["reason"]})

        self._assert_transition(cur_state, target_state)

        payload = {
            "age": age,
            "sex": sex,
            "chief_complaint": chief_complaint,
            "free_texts": [chief_complaint],
            "include_kg_context": include_kg_context,
            "max_questions": max_q,
            "mapped_initial_evidence": matches,
            "observed_answers": observed_answers,
            "log_posterior": lp.tolist(),
            "questions_asked": 0,
            "pending_question": next_q,
            "question_history": q_history,
            "stopping_reason": stopping_reason,
            "abstained": abstained,
            "safety_screen": asdict(safety_res),
        }

        sid, token, meta = self.sessions.create_session(
            model_version=f"{self.manifest['model_id']}:{self.manifest['model_version']}",
            dataset_version=self.manifest["training_dataset_version"],
            state=target_state.value,
            payload=payload,
        )

        return {
            "session_id": sid,
            "session_token": token,
            "state": target_state,
            "revision": meta["revision"],
            "model_version": f"{self.manifest['model_id']}:{self.manifest['model_version']}",
            "dataset_version": self.manifest["training_dataset_version"],
            "mapped_initial_evidence": matches,
            "safety_screen": asdict(safety_res),
            "next_question": next_q,
            "shannon_entropy_bits": round(entropy_bits, 4),
            "research_disclaimer": RESEARCH_DISCLAIMER,
        }

    def submit_answer(
        self,
        session_id: str,
        session_token: str,
        evidence_id: str,
        presence_status: str,
        value: Any = None,
        free_text_note: str | None = None,
        expected_revision: int | None = None,
        idempotency_key: str | None = None,
        is_correction: bool = False,
    ) -> dict[str, Any]:
        sess = self.sessions.get_session(session_id, session_token)
        eid = evidence_id.strip()
        pst_upper = presence_status.upper()
        req_hash = hashlib.sha256(
            json.dumps(
                {
                    "evidence_id": eid,
                    "presence_status": pst_upper,
                    "value": value,
                    "free_text_note": free_text_note,
                    "is_correction": bool(is_correction),
                },
                sort_keys=True,
                default=str,
            ).encode("utf-8")
        ).hexdigest()

        if idempotency_key:
            cached = self.sessions.check_idempotency(session_id, idempotency_key, request_hash=req_hash)
            if cached is not None:
                cached["idempotent_replay"] = True
                return cached

        cur_state = AssessmentState(sess["state"])
        if cur_state in TERMINAL_STATES:
            raise InvalidStateTransitionError(cur_state.value, AssessmentState.PROCESSING_ANSWER.value)

        rev = sess["revision"]
        if expected_revision is not None and expected_revision != rev:
            from backend.app.core.exceptions import OptimisticConcurrencyError
            raise OptimisticConcurrencyError(expected_revision)

        if eid not in self.evidence_questions:
            raise ValidationInputError(f"Unknown DDXPlus evidence_id '{eid}'.")

        if pst_upper == "PRESENT" and value is not None:
            em = self.evidence_questions[eid]
            dtype = str(em.get("data_type", "B")).upper()
            poss = [str(x) for x in (em.get("possible_values") or [])]
            if dtype in ("C", "M") and poss and str(value) not in poss:
                raise ValidationInputError(
                    f"Invalid value '{value}' for {dtype}-type evidence '{eid}'. Permitted values: {poss}"
                )

        self._assert_transition(cur_state, AssessmentState.PROCESSING_ANSWER)

        payload = sess["payload"]
        observed = payload["observed_answers"]
        was_observed = eid in observed
        if was_observed and not is_correction:
            raise ValidationInputError(f"Evidence '{eid}' was already submitted in this session; set is_correction=true to revise it.")

        observed[eid] = {"presence_status": pst_upper, "value": value}
        if free_text_note:
            payload["free_texts"].append(free_text_note)

        if is_correction and was_observed:
            lp = self._initial_log_posterior(payload["age"], payload["sex"], observed)
            q_asked = int(payload["questions_asked"])
        else:
            lp = np.asarray(payload["log_posterior"], dtype=np.float64)
            lp = lp + self._delta_for_observation(eid, pst_upper, value)
            q_asked = int(payload["questions_asked"]) + 1
        probs = apply_temperature_scaling_log_probs(lp, self.temperature)
        entropy_bits = shannon_entropy_bits(probs)

        try:
            safety_res = self.safety.screen(
                free_text_inputs=payload["free_texts"],
                observed_answers=observed,
                posterior_probs=probs,
                mapped_initial_confidence=1.0,
                min_likelihood_ratio_support=float(np.max(lp)),
            )
        except SafetySubsystemError as exc:
            raise SafetySubsystemUnavailableError(str(exc)) from exc

        eligible = filter_eligible_evidences(self.base_evidences, self.evidence_questions, observed, payload["age"], payload["sex"])
        cand_q = select_next_question_eig(probs, eligible, self.base_ev_to_idx, self.p_base_given_d, self.evidence_questions)

        stop_dec = evaluate_stopping_criteria(
            posterior_probs=probs,
            questions_asked=q_asked,
            max_questions=int(payload["max_questions"]),
            best_eig=cand_q.expected_information_gain if cand_q else None,
            min_eig_threshold=self.settings.min_eig_threshold,
            abstain_confidence_threshold=self.settings.confidence_abstention_threshold,
            abstain_entropy_threshold=self.settings.entropy_abstention_threshold,
            safety_escalation_triggered=safety_res.escalation_required,
        )

        self._assert_transition(AssessmentState.PROCESSING_ANSWER, AssessmentState.SAFETY_SCREENING)

        next_q = None
        if stop_dec.should_stop:
            if safety_res.escalation_required:
                target_state = AssessmentState.ESCALATION_REQUIRED
            elif stop_dec.abstain:
                target_state = AssessmentState.INSUFFICIENT_EVIDENCE
            else:
                target_state = AssessmentState.ASSESSMENT_COMPLETE
            stopping_reason = stop_dec.reason
        else:
            target_state = AssessmentState.QUESTION_PENDING
            stopping_reason = None
            next_q = self._format_question(cand_q)
            if next_q:
                payload["question_history"].append(
                    {"step": q_asked + 1, "evidence_id": next_q["evidence_id"], "eig_bits": next_q["expected_information_gain_bits"], "reason": next_q["reason"]}
                )

        self._assert_transition(AssessmentState.SAFETY_SCREENING, target_state)

        payload["log_posterior"] = lp.tolist()
        payload["questions_asked"] = q_asked
        payload["pending_question"] = next_q
        payload["stopping_reason"] = stopping_reason
        payload["abstained"] = stop_dec.abstain
        payload["safety_screen"] = asdict(safety_res)

        resp = {
            "session_id": session_id,
            "state": target_state,
            "revision": rev + 1,
            "questions_asked": q_asked,
            "shannon_entropy_bits": round(entropy_bits, 4),
            "safety_screen": asdict(safety_res),
            "next_question": next_q,
            "stopping_reason": stopping_reason,
            "idempotent_replay": False,
        }
        upd = self.sessions.atomic_update(
            session_id=session_id,
            expected_revision=rev,
            new_state=target_state.value,
            new_payload=payload,
            idempotency_key=idempotency_key,
            idempotent_response={**resp, "state": target_state.value},
            request_hash=req_hash,
        )
        resp["revision"] = upd["revision"]
        return resp

    def get_next_question(self, session_id: str, session_token: str) -> dict[str, Any]:
        sess = self.sessions.get_session(session_id, session_token)
        return {
            "session_id": session_id,
            "state": AssessmentState(sess["state"]),
            "next_question": sess["payload"].get("pending_question"),
            "stopping_reason": sess["payload"].get("stopping_reason"),
        }

    def get_state(self, session_id: str, session_token: str) -> dict[str, Any]:
        sess = self.sessions.get_session(session_id, session_token)
        payload = sess["payload"]
        probs = apply_temperature_scaling_log_probs(np.asarray(payload["log_posterior"], dtype=np.float64), self.temperature)
        return {
            "session_id": session_id,
            "state": AssessmentState(sess["state"]),
            "revision": sess["revision"],
            "model_version": sess["model_version"],
            "dataset_version": sess["dataset_version"],
            "questions_asked": int(payload["questions_asked"]),
            "observed_evidence_count": len(payload["observed_answers"]),
            "shannon_entropy_bits": round(shannon_entropy_bits(probs), 4),
            "safety_screen": payload["safety_screen"],
            "created_at": sess["created_at"],
            "updated_at": sess["updated_at"],
            "expires_at": sess["expires_at"],
        }

    def get_differential(self, session_id: str, session_token: str, top_k: int = 5) -> dict[str, Any]:
        sess = self.sessions.get_session(session_id, session_token)
        payload = sess["payload"]
        probs = apply_temperature_scaling_log_probs(np.asarray(payload["log_posterior"], dtype=np.float64), self.temperature)
        ranked_idx = np.argsort(-probs)[:top_k]

        candidates = []
        for rank, idx in enumerate(ranked_idx, start=1):
            d = self.diseases[int(idx)]
            kg_prof = self.kg_retriever.get_disease_profile(d["disease_id"]) if payload.get("include_kg_context", True) else None
            candidates.append(
                {
                    "rank": rank,
                    "disease_id": d["disease_id"],
                    "canonical_name": d["canonical_name"],
                    "calibrated_benchmark_score": round(float(probs[int(idx)]), 6),
                    "score_semantics": "CALIBRATED_BENCHMARK_POSTERIOR_NOT_CLINICAL_PROBABILITY",
                    "kg_profile": kg_prof,
                }
            )

        tier_b = []
        if payload.get("include_kg_context", True):
            tier_b = self.kg_retriever.retrieve_tier_b_associations([payload["chief_complaint"]], limit=5)

        return {
            "session_id": session_id,
            "state": AssessmentState(sess["state"]),
            "shannon_entropy_bits": round(shannon_entropy_bits(probs), 4),
            "abstained": bool(payload.get("abstained", False)),
            "stopping_reason": payload.get("stopping_reason"),
            "candidates": candidates,
            "tier_b_associations": tier_b,
            "research_disclaimer": RESEARCH_DISCLAIMER,
        }

    def get_explanation(self, session_id: str, session_token: str) -> dict[str, Any]:
        sess = self.sessions.get_session(session_id, session_token)
        payload = sess["payload"]
        probs = apply_temperature_scaling_log_probs(np.asarray(payload["log_posterior"], dtype=np.float64), self.temperature)
        return build_assessment_explanation(
            posterior_probs=probs,
            diseases=self.diseases,
            observed_answers=payload["observed_answers"],
            base_ev_to_idx=self.base_ev_to_idx,
            p_base_given_d=self.p_base_given_d,
            prior_probs=self.prior_probs,
            evidence_meta=self.evidence_questions,
            question_history=payload["question_history"],
            stopping_reason=payload.get("stopping_reason"),
            safety_result=payload["safety_screen"],
        )

    def finish_assessment(self, session_id: str, session_token: str) -> dict[str, Any]:
        sess = self.sessions.get_session(session_id, session_token)
        cur_state = AssessmentState(sess["state"])
        if cur_state in TERMINAL_STATES:
            return {
                "session_id": session_id,
                "state": cur_state,
                "revision": sess["revision"],
                "stopping_reason": sess["payload"].get("stopping_reason") or "ALREADY_FINALIZED",
            }
        payload = sess["payload"]
        probs = apply_temperature_scaling_log_probs(np.asarray(payload["log_posterior"], dtype=np.float64), self.temperature)
        h = shannon_entropy_bits(probs)
        top_p = float(np.max(probs))
        abstain = top_p < self.settings.confidence_abstention_threshold or h > self.settings.entropy_abstention_threshold
        target = AssessmentState.INSUFFICIENT_EVIDENCE if abstain else AssessmentState.ASSESSMENT_COMPLETE
        self._assert_transition(cur_state, target)
        payload["pending_question"] = None
        payload["stopping_reason"] = "USER_TERMINATED"
        payload["abstained"] = abstain
        upd = self.sessions.atomic_update(session_id, sess["revision"], target.value, payload)
        return {
            "session_id": session_id,
            "state": target,
            "revision": upd["revision"],
            "stopping_reason": "USER_TERMINATED",
        }

    def delete_session(self, session_id: str, session_token: str) -> dict[str, str]:
        self.sessions.delete_session(session_id, session_token)
        return {"session_id": session_id, "status": "DELETED"}

    # --- V4.0-D Natural-Language Assessment Endpoints Backing Methods ---

    def get_nlp_status(self) -> dict[str, Any]:
        return self.nlp_pipeline.runtime_status()

    def extract_nlp_preview(self, text: str, active_question: dict[str, Any] | None = None) -> dict[str, Any]:
        return self.nlp_pipeline.analyze(text, active_question=active_question)

    def _validate_ddxplus_observation(self, eid: str, pst_upper: str, value: Any) -> None:
        if eid not in self.evidence_questions:
            raise ValidationInputError(f"Unknown DDXPlus evidence_id '{eid}'.")
        if pst_upper not in ("PRESENT", "ABSENT", "UNKNOWN", "UNCERTAIN", "NOT_ASKED", "NOT_APPLICABLE"):
            raise ValidationInputError(f"Invalid presence_status '{pst_upper}'.")
        if pst_upper == "PRESENT" and value is not None:
            em = self.evidence_questions[eid]
            dtype = str(em.get("data_type", "B")).upper()
            poss = [str(x) for x in (em.get("possible_values") or [])]
            if dtype in ("C", "M") and poss and str(value) not in poss:
                raise ValidationInputError(
                    f"Invalid value '{value}' for {dtype}-type evidence '{eid}'. Permitted values: {poss}"
                )

    def start_assessment_nl(
        self,
        age: float | None,
        sex: str | None,
        chief_complaint_text: str,
        max_questions: int | None = None,
        include_kg_context: bool = True,
    ) -> dict[str, Any]:
        try:
            self.safety.verify_available()
        except SafetySubsystemError as exc:
            raise SafetySubsystemUnavailableError(str(exc)) from exc

        nlp_out = self.nlp_pipeline.analyze(chief_complaint_text)
        observed_answers: dict[str, dict[str, Any]] = {}
        mapped_initial: list[dict[str, Any]] = []

        for upd in nlp_out.get("accepted_evidence", []):
            eid = upd["evidence_id"]
            pst = upd["presence_status"]
            val = upd.get("value")
            self._validate_ddxplus_observation(eid, pst, val)
            observed_answers[eid] = {"presence_status": pst, "value": val}
            mapped_initial.append({"evidence_id": eid, "presence_status": pst, "value": val, "source": "hybrid_nlp"})

        # Fallback to terminology resolver if zero accepted_evidence and high-confidence lexical match exists
        top_conf = 1.0 if observed_answers else 0.0
        if not observed_answers and not nlp_out.get("clarification_requests"):
            matches = self.terminology.resolve_ddxplus_evidence(chief_complaint_text, top_k=3)
            if matches and float(matches[0]["confidence"]) >= 0.65:
                top_conf = float(matches[0]["confidence"])
                observed_answers[matches[0]["evidence_id"]] = {"presence_status": "PRESENT", "value": None}
                mapped_initial.extend(matches[:1])

        lp = self._initial_log_posterior(age, sex, observed_answers)
        probs = apply_temperature_scaling_log_probs(lp, self.temperature)
        entropy_bits = shannon_entropy_bits(probs)

        try:
            safety_res = self.safety.screen(
                free_text_inputs=[chief_complaint_text],
                observed_answers=observed_answers,
                posterior_probs=probs,
                mapped_initial_confidence=top_conf,
            )
        except SafetySubsystemError as exc:
            raise SafetySubsystemUnavailableError(str(exc)) from exc

        nlp_safety = nlp_out.get("safety_screen") or {}
        if nlp_safety.get("escalation_required") and not safety_res.escalation_required:
            safety_res.escalation_required = True
            safety_res.status = "ESCALATION_REQUIRED"

        max_q = max_questions or self.settings.default_max_questions
        stopping_reason = None
        abstained = False
        next_q = None
        q_history: list[dict[str, Any]] = []

        cur_state = AssessmentState.CREATED
        self._assert_transition(cur_state, AssessmentState.SAFETY_SCREENING)
        if safety_res.escalation_required:
            target_state = AssessmentState.ESCALATION_REQUIRED
            stopping_reason = "EMERGENCY_ESCALATION_TRIGGERED"
        elif safety_res.status == "UNSUPPORTED_PRESENTATION":
            target_state = AssessmentState.UNSUPPORTED_PRESENTATION
            stopping_reason = "UNSUPPORTED_PRESENTATION"
            abstained = True
        else:
            eligible = filter_eligible_evidences(self.base_evidences, self.evidence_questions, observed_answers, age, sex)
            qscore = select_next_question_eig(probs, eligible, self.base_ev_to_idx, self.p_base_given_d, self.evidence_questions)
            next_q = self._format_question(qscore)
            if next_q is None:
                target_state = AssessmentState.INSUFFICIENT_EVIDENCE
                stopping_reason = "ELIGIBLE_QUESTIONS_EXHAUSTED"
                abstained = True
            else:
                target_state = AssessmentState.QUESTION_PENDING
                q_history.append({"step": 1, "evidence_id": next_q["evidence_id"], "eig_bits": next_q["expected_information_gain_bits"], "reason": next_q["reason"]})
        self._assert_transition(AssessmentState.SAFETY_SCREENING, target_state)

        pending_clars = list(nlp_out.get("clarification_requests") or [])
        payload = {
            "age": age,
            "sex": sex,
            "chief_complaint": chief_complaint_text,
            "free_texts": [chief_complaint_text],
            "include_kg_context": include_kg_context,
            "max_questions": max_q,
            "mapped_initial_evidence": mapped_initial,
            "observed_answers": observed_answers,
            "log_posterior": lp.tolist(),
            "questions_asked": 0,
            "pending_question": next_q,
            "question_history": q_history,
            "stopping_reason": stopping_reason,
            "abstained": abstained,
            "safety_screen": asdict(safety_res),
            "pending_clarifications": pending_clars,
            "asked_clarification_keys": [],
        }

        sid, token, meta = self.sessions.create_session(
            model_version=f"{self.manifest['model_id']}:{self.manifest['model_version']}",
            dataset_version=self.manifest["training_dataset_version"],
            state=target_state.value,
            payload=payload,
        )
        return {
            "session_id": sid,
            "session_token": token,
            "state": target_state,
            "revision": meta["revision"],
            "model_version": f"{self.manifest['model_id']}:{self.manifest['model_version']}",
            "dataset_version": self.manifest["training_dataset_version"],
            "mapped_initial_evidence": mapped_initial,
            "safety_screen": asdict(safety_res),
            "next_question": next_q,
            "shannon_entropy_bits": round(entropy_bits, 4),
            "nlp_preview": nlp_out,
            "clarification_requests": pending_clars,
            "research_disclaimer": RESEARCH_DISCLAIMER,
        }

    def _apply_atomic_nl_updates(
        self,
        session_id: str,
        sess: dict[str, Any],
        updates: list[tuple[str, str, Any, bool]],
        free_text_note: str | None,
        new_clarifications: list[dict[str, Any]],
        asked_clar_keys_add: list[str],
        clear_clar_id: str | None,
        increment_q: int,
        req_hash: str,
        idempotency_key: str | None,
        extra_response: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Validate ALL observations upfront & commit entire state update in ONE atomic SQLite write."""
        cur_state = AssessmentState(sess["state"])
        rev = sess["revision"]
        payload = json.loads(json.dumps(sess["payload"]))  # deep copy so aborted update never mutates memory!
        observed = payload["observed_answers"]

        for eid, pst, val, _ in updates:
            self._validate_ddxplus_observation(eid, pst, val)

        self._assert_transition(cur_state, AssessmentState.PROCESSING_ANSWER)
        for eid, pst, val, _ in updates:
            observed[eid] = {"presence_status": pst, "value": val}

        if free_text_note:
            payload["free_texts"].append(free_text_note)

        # Full exact log-posterior recompute guarantees consistency across corrections + multi-evidence turns
        lp = self._initial_log_posterior(payload["age"], payload["sex"], observed)
        probs = apply_temperature_scaling_log_probs(lp, self.temperature)
        entropy_bits = shannon_entropy_bits(probs)
        q_asked = int(payload["questions_asked"]) + increment_q

        try:
            safety_res = self.safety.screen(
                free_text_inputs=payload["free_texts"],
                observed_answers=observed,
                posterior_probs=probs,
                mapped_initial_confidence=1.0,
                min_likelihood_ratio_support=float(np.max(lp)),
            )
        except SafetySubsystemError as exc:
            raise SafetySubsystemUnavailableError(str(exc)) from exc

        eligible = filter_eligible_evidences(self.base_evidences, self.evidence_questions, observed, payload["age"], payload["sex"])
        cand_q = select_next_question_eig(probs, eligible, self.base_ev_to_idx, self.p_base_given_d, self.evidence_questions)
        stop_dec = evaluate_stopping_criteria(
            posterior_probs=probs,
            questions_asked=q_asked,
            max_questions=int(payload["max_questions"]),
            best_eig=cand_q.expected_information_gain if cand_q else None,
            min_eig_threshold=self.settings.min_eig_threshold,
            abstain_confidence_threshold=self.settings.confidence_abstention_threshold,
            abstain_entropy_threshold=self.settings.entropy_abstention_threshold,
            safety_escalation_triggered=safety_res.escalation_required,
        )

        self._assert_transition(AssessmentState.PROCESSING_ANSWER, AssessmentState.SAFETY_SCREENING)
        next_q = None
        if stop_dec.should_stop:
            target_state = AssessmentState.ESCALATION_REQUIRED if safety_res.escalation_required else (
                AssessmentState.INSUFFICIENT_EVIDENCE if stop_dec.abstain else AssessmentState.ASSESSMENT_COMPLETE
            )
            stopping_reason = stop_dec.reason
        else:
            target_state = AssessmentState.QUESTION_PENDING
            stopping_reason = None
            next_q = self._format_question(cand_q)
            if next_q:
                payload["question_history"].append(
                    {"step": q_asked + 1, "evidence_id": next_q["evidence_id"], "eig_bits": next_q["expected_information_gain_bits"], "reason": next_q["reason"]}
                )
        self._assert_transition(AssessmentState.SAFETY_SCREENING, target_state)

        existing_clars = [c for c in (payload.get("pending_clarifications") or []) if c.get("clarification_id") != clear_clar_id]
        existing_clars.extend(new_clarifications)
        asked_set = list(dict.fromkeys(list(payload.get("asked_clarification_keys") or []) + asked_clar_keys_add))

        payload["log_posterior"] = lp.tolist()
        payload["questions_asked"] = q_asked
        payload["pending_question"] = next_q
        payload["stopping_reason"] = stopping_reason
        payload["abstained"] = stop_dec.abstain
        payload["safety_screen"] = asdict(safety_res)
        payload["pending_clarifications"] = existing_clars
        payload["asked_clarification_keys"] = asked_set

        resp = {
            "session_id": session_id,
            "state": target_state,
            "revision": rev + 1,
            "questions_asked": q_asked,
            "shannon_entropy_bits": round(entropy_bits, 4),
            "safety_screen": asdict(safety_res),
            "next_question": next_q,
            "stopping_reason": stopping_reason,
            "clarification_requests": existing_clars,
            "idempotent_replay": False,
            **(extra_response or {}),
        }
        upd = self.sessions.atomic_update(
            session_id=session_id,
            expected_revision=rev,
            new_state=target_state.value,
            new_payload=payload,
            idempotency_key=idempotency_key,
            idempotent_response={**resp, "state": target_state.value},
            request_hash=req_hash,
        )
        resp["revision"] = upd["revision"]
        return resp

    def submit_answer_nl(
        self,
        session_id: str,
        session_token: str,
        user_text: str,
        preview_only: bool = False,
        expected_revision: int | None = None,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        sess = self.sessions.get_session(session_id, session_token)
        req_hash = hashlib.sha256(
            json.dumps({"user_text": user_text, "preview_only": bool(preview_only)}, sort_keys=True).encode("utf-8")
        ).hexdigest()
        if idempotency_key and not preview_only:
            cached = self.sessions.check_idempotency(session_id, idempotency_key, request_hash=req_hash)
            if cached is not None:
                cached["idempotent_replay"] = True
                return cached

        cur_state = AssessmentState(sess["state"])
        if cur_state in TERMINAL_STATES and not preview_only:
            raise InvalidStateTransitionError(cur_state.value, AssessmentState.PROCESSING_ANSWER.value)
        if expected_revision is not None and expected_revision != sess["revision"]:
            from backend.app.core.exceptions import OptimisticConcurrencyError
            raise OptimisticConcurrencyError(expected_revision)

        payload = sess["payload"]
        pending_q = payload.get("pending_question")
        asked_keys = set(payload.get("asked_clarification_keys") or [])
        nlp_out = self.nlp_pipeline.analyze(user_text, active_question=pending_q, asked_clarifications=asked_keys)

        ans_p = nlp_out.get("answer_parse") or {}
        proposed: list[tuple[str, str, Any, bool]] = []
        seen_eids: set[str] = set()
        if pending_q and ans_p.get("presence_status"):
            peid = pending_q["evidence_id"]
            proposed.append((peid, ans_p["presence_status"], ans_p.get("value"), bool(ans_p.get("is_correction", False))))
            seen_eids.add(peid)

        for upd in nlp_out.get("accepted_evidence", []):
            eid = upd["evidence_id"]
            if eid not in seen_eids:
                proposed.append((eid, upd["presence_status"], upd.get("value"), bool(ans_p.get("is_correction", False))))
                seen_eids.add(eid)

        if preview_only:
            return {
                "session_id": session_id,
                "preview_only": True,
                "revision": sess["revision"],
                "proposed_updates": [{"evidence_id": e, "presence_status": s, "value": v, "is_correction": c} for e, s, v, c in proposed],
                "nlp_preview": nlp_out,
            }

        inc_q = 1 if (pending_q and any(e == pending_q["evidence_id"] for e, _, _, _ in proposed)) else 0
        new_clars = list(nlp_out.get("clarification_requests") or [])
        return self._apply_atomic_nl_updates(
            session_id=session_id,
            sess=sess,
            updates=proposed,
            free_text_note=user_text,
            new_clarifications=new_clars,
            asked_clar_keys_add=[f"{c['reason']}:{c['trigger_text'].lower()}" for c in new_clars],
            clear_clar_id=None,
            increment_q=inc_q,
            req_hash=req_hash,
            idempotency_key=idempotency_key,
            extra_response={"nlp_preview": nlp_out, "committed_count": len(proposed)},
        )

    def clarify_observation(
        self,
        session_id: str,
        session_token: str,
        clarification_id: str,
        presence_status: str = "PRESENT",
        evidence_id: str | None = None,
        selected_concept_id: str | None = None,
        value: Any = None,
        expected_revision: int | None = None,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        sess = self.sessions.get_session(session_id, session_token)
        req_hash = hashlib.sha256(
            json.dumps({"clarification_id": clarification_id, "presence_status": presence_status, "evidence_id": evidence_id, "selected_concept_id": selected_concept_id, "value": value}, sort_keys=True, default=str).encode("utf-8")
        ).hexdigest()
        if idempotency_key:
            cached = self.sessions.check_idempotency(session_id, idempotency_key, request_hash=req_hash)
            if cached is not None:
                cached["idempotent_replay"] = True
                return cached
        cur_state = AssessmentState(sess["state"])
        if cur_state in TERMINAL_STATES:
            raise InvalidStateTransitionError(cur_state.value, AssessmentState.PROCESSING_ANSWER.value)
        if expected_revision is not None and expected_revision != sess["revision"]:
            from backend.app.core.exceptions import OptimisticConcurrencyError
            raise OptimisticConcurrencyError(expected_revision)

        payload = sess["payload"]
        matching = [c for c in (payload.get("pending_clarifications") or []) if c.get("clarification_id") == clarification_id]
        if not matching:
            raise ValidationInputError(f"Clarification '{clarification_id}' does not exist or already resolved in this session.")

        target_clar = matching[0]
        asked_key = f"{target_clar.get('reason','')}:{target_clar.get('trigger_text','').lower()}"

        resolved_eid = evidence_id
        resolved_val = value
        if resolved_eid is None and selected_concept_id and selected_concept_id in CANONICAL_TO_DDXPLUS:
            resolved_eid, def_val = CANONICAL_TO_DDXPLUS[selected_concept_id]
            resolved_val = resolved_val or def_val

        updates: list[tuple[str, str, Any, bool]] = []
        if resolved_eid:
            updates.append((resolved_eid.strip(), presence_status.upper(), resolved_val, False))

        return self._apply_atomic_nl_updates(
            session_id=session_id,
            sess=sess,
            updates=updates,
            free_text_note=None,
            new_clarifications=[],
            asked_clar_keys_add=[asked_key],
            clear_clar_id=clarification_id,
            increment_q=0,
            req_hash=req_hash,
            idempotency_key=idempotency_key,
            extra_response={"resolved_clarification_id": clarification_id, "resolved_evidence_id": resolved_eid},
        )

    def confirm_evidence_batch(
        self,
        session_id: str,
        session_token: str,
        items: list[dict[str, Any]],
        expected_revision: int | None = None,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        sess = self.sessions.get_session(session_id, session_token)
        req_hash = hashlib.sha256(json.dumps(items, sort_keys=True, default=str).encode("utf-8")).hexdigest()
        if idempotency_key:
            cached = self.sessions.check_idempotency(session_id, idempotency_key, request_hash=req_hash)
            if cached is not None:
                cached["idempotent_replay"] = True
                return cached
        cur_state = AssessmentState(sess["state"])
        if cur_state in TERMINAL_STATES:
            raise InvalidStateTransitionError(cur_state.value, AssessmentState.PROCESSING_ANSWER.value)
        if expected_revision is not None and expected_revision != sess["revision"]:
            from backend.app.core.exceptions import OptimisticConcurrencyError
            raise OptimisticConcurrencyError(expected_revision)

        updates = [
            (str(it["evidence_id"]).strip(), str(it["presence_status"]).upper(), it.get("value"), bool(it.get("is_correction", False)))
            for it in items
        ]
        return self._apply_atomic_nl_updates(
            session_id=session_id,
            sess=sess,
            updates=updates,
            free_text_note=None,
            new_clarifications=[],
            asked_clar_keys_add=[],
            clear_clar_id=None,
            increment_q=0,
            req_hash=req_hash,
            idempotency_key=idempotency_key,
            extra_response={"confirmed_items_count": len(updates)},
        )
