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
        """Stage NL answer & extracted observations STRICTLY as pending proposals (zero auto-commit bypass)."""
        preview = self.preview_extraction(user_text, active_question=active_question)
        resp = assessment_service.submit_answer_nl(
            session_id=session_id,
            session_token=session_token,
            user_text=user_text,
            preview_only=False,
            expected_revision=expected_revision,
            idempotency_key=idempotency_key,
        )
        return {
            "preview": preview,
            "committed_count": 0,
            "confirmation_required": bool(resp.get("confirmation_required")),
            "pending_proposals": resp.get("pending_proposals", []),
            "backend_responses": [resp],
        }
