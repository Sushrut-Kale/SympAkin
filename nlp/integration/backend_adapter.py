"""Stage 32: Clean Offline Adapter Connecting V4.0-B NLP Pipeline to V3.1 AssessmentService."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

ROOT = Path(r"S:\SympAkin")
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from nlp.core.pipeline import MedicalNLPPipeline  # noqa: E402
from nlp.integration.evidence_validator import validate_for_inference  # noqa: E402


class BackendNLPAdapter:
    """Bridges untrusted patient free text -> validated structured evidence without mutating V3.1 state directly."""

    def __init__(self, pipeline: MedicalNLPPipeline | None = None) -> None:
        self.pipeline = pipeline or MedicalNLPPipeline()

    def preview_extraction(
        self,
        user_text: str,
        active_question: dict[str, Any] | None = None,
        recent_symptoms: list[str] | None = None,
    ) -> dict[str, Any]:
        out = self.pipeline.analyze(
            user_text,
            active_question=active_question,
            recent_symptoms=recent_symptoms,
        )
        val = validate_for_inference(
            out.observations,
            self.pipeline.index,
            confidence_threshold=self.pipeline.config.clarification_confidence_threshold,
        )
        return {
            "nlp_output": out.to_dict(),
            "committable_updates": val.committable_updates,
            "blocked_clarifications": [c.to_v31_contract_observation() for c in val.blocked_clarifications],
            "skipped_unsupported": [u.to_v31_contract_observation() for u in val.skipped_unsupported],
            "rejected_invalid": val.rejected_invalid,
        }

    def apply_answer_turn(
        self,
        assessment_service: Any,
        session_id: str,
        session_token: str,
        user_text: str,
        active_question: dict[str, Any] | None = None,
        expected_revision: int | None = None,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        """Submit ONLY validated, high-confidence, unambiguous updates to V3.1 AssessmentService."""
        preview = self.preview_extraction(user_text, active_question=active_question)
        nlp_dict = preview["nlp_output"]
        ans_parse = nlp_dict.get("answer_parse") or {}

        # If structured answer was parsed against an active_question, submit it first via AssessmentService
        responses: list[dict[str, Any]] = []
        cur_rev = expected_revision
        if active_question and ans_parse.get("presence_status"):
            eid = active_question["evidence_id"]
            st = ans_parse["presence_status"]
            val = ans_parse.get("value")
            is_corr = bool(ans_parse.get("is_correction", False))
            r = assessment_service.submit_answer(
                session_id=session_id,
                session_token=session_token,
                evidence_id=eid,
                presence_status=st,
                value=val,
                free_text_note=user_text,
                expected_revision=cur_rev,
                idempotency_key=f"{idempotency_key}:active" if idempotency_key else None,
                is_correction=is_corr,
            )
            responses.append(r)
            cur_rev = r["revision"]

        # Submit additional non-conflicting validated observations if session is still QUESTION_PENDING
        for idx, upd in enumerate(preview["committable_updates"]):
            if active_question and upd["evidence_id"] == active_question["evidence_id"]:
                continue
            if responses and responses[-1]["state"] != "QUESTION_PENDING":
                break
            try:
                r = assessment_service.submit_answer(
                    session_id=session_id,
                    session_token=session_token,
                    evidence_id=upd["evidence_id"],
                    presence_status=upd["presence_status"],
                    value=upd["value"],
                    free_text_note=None,
                    expected_revision=cur_rev,
                    idempotency_key=f"{idempotency_key}:extra:{idx}" if idempotency_key else None,
                    is_correction=bool(ans_parse.get("is_correction", False)),
                )
                responses.append(r)
                cur_rev = r["revision"]
            except Exception:
                # Duplicate or terminal-state rejections do not crash batch extra symptoms
                break

        return {
            "preview": preview,
            "committed_count": len(responses),
            "backend_responses": responses,
        }
