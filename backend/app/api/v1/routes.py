"""Versioned FastAPI routes for health, system metadata, and adaptive assessment sessions."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Header, Request

from backend.app.core.exceptions import SessionOwnershipError
from backend.app.schemas.assessment import (
    ClarifyObservationRequest,
    ConfirmEvidenceBatchRequest,
    DifferentialResponse,
    FinishAssessmentResponse,
    NLPExtractRequest,
    SessionStateResponse,
    StartAssessmentRequest,
    StartAssessmentResponse,
    StartNLAssessmentRequest,
    SubmitAnswerRequest,
    SubmitAnswerResponse,
    SubmitNLAnswerRequest,
)
from backend.app.security.auth_and_limits import verify_admin_key
from backend.app.services.assessment_service import AssessmentService

router = APIRouter()


def get_service(request: Request) -> AssessmentService:
    return request.app.state.assessment_service


def require_session_token(x_session_token: str | None = Header(default=None, alias="X-Session-Token")) -> str:
    if not x_session_token:
        raise SessionOwnershipError()
    return x_session_token


@router.get("/health/live")
def health_live() -> dict[str, str]:
    return {"status": "alive"}


@router.get("/health/ready")
def health_ready(svc: AssessmentService = Depends(get_service)) -> dict[str, object]:
    svc.safety.verify_available()
    db_ok = svc.sessions.check_integrity()
    return {
        "status": "ready" if db_ok else "degraded",
        "sqlite_integrity_ok": db_ok,
        "safety_subsystem": "active",
        "model_loaded": f"{svc.manifest['model_id']}:{svc.manifest['model_version']}",
    }


@router.get("/api/v1/system/version")
def system_version(svc: AssessmentService = Depends(get_service)) -> dict[str, str]:
    return {
        "backend_version": "3.0.0",
        "dataset_snapshot_version": svc.manifest["training_dataset_version"],
        "model_version": f"{svc.manifest['model_id']}:{svc.manifest['model_version']}",
        "calibration_version": svc.manifest["calibration_version"],
    }


@router.get("/api/v1/models/status")
def models_status(
    svc: AssessmentService = Depends(get_service),
    x_admin_key: str | None = Header(default=None, alias="X-Admin-Key"),
) -> dict[str, object]:
    # Administrative model manifest details protected behind X-Admin-Key
    verify_admin_key(x_admin_key, svc.settings.admin_key)
    return {
        "model_id": svc.manifest["model_id"],
        "model_version": svc.manifest["model_version"],
        "algorithm_name": svc.manifest["algorithm_name"],
        "training_dataset_version": svc.manifest["training_dataset_version"],
        "artifact_checksum": svc.manifest["artifact_checksum"],
        "applicable_licenses": svc.manifest["applicable_licenses"],
        "known_limitations": svc.manifest["known_limitations"],
    }


@router.post("/api/v1/assessment/start", response_model=StartAssessmentResponse)
def assessment_start(req: StartAssessmentRequest, svc: AssessmentService = Depends(get_service)):
    return svc.start_assessment(
        age=req.age,
        sex=req.sex,
        chief_complaint=req.chief_complaint,
        max_questions=req.max_questions,
        include_kg_context=req.include_kg_context,
    )


@router.post("/api/v1/assessment/{session_id}/answer", response_model=SubmitAnswerResponse)
def assessment_answer(
    session_id: str,
    req: SubmitAnswerRequest,
    token: str = Depends(require_session_token),
    svc: AssessmentService = Depends(get_service),
):
    return svc.submit_answer(
        session_id=session_id,
        session_token=token,
        evidence_id=req.evidence_id,
        presence_status=req.presence_status,
        value=req.value,
        free_text_note=req.free_text_note,
        expected_revision=req.expected_revision,
        idempotency_key=req.idempotency_key,
        is_correction=req.is_correction,
    )


@router.get("/api/v1/assessment/{session_id}/next-question")
def assessment_next_question(
    session_id: str,
    token: str = Depends(require_session_token),
    svc: AssessmentService = Depends(get_service),
):
    return svc.get_next_question(session_id, token)


@router.get("/api/v1/assessment/{session_id}/state", response_model=SessionStateResponse)
def assessment_state(
    session_id: str,
    token: str = Depends(require_session_token),
    svc: AssessmentService = Depends(get_service),
):
    return svc.get_state(session_id, token)


@router.get("/api/v1/assessment/{session_id}/differential", response_model=DifferentialResponse)
def assessment_differential(
    session_id: str,
    top_k: int = 5,
    token: str = Depends(require_session_token),
    svc: AssessmentService = Depends(get_service),
):
    return svc.get_differential(session_id, token, top_k=max(1, min(top_k, 20)))


@router.get("/api/v1/assessment/{session_id}/explanation")
def assessment_explanation(
    session_id: str,
    token: str = Depends(require_session_token),
    svc: AssessmentService = Depends(get_service),
):
    return svc.get_explanation(session_id, token)


@router.post("/api/v1/assessment/{session_id}/finish", response_model=FinishAssessmentResponse)
def assessment_finish(
    session_id: str,
    token: str = Depends(require_session_token),
    svc: AssessmentService = Depends(get_service),
):
    return svc.finish_assessment(session_id, token)


@router.delete("/api/v1/assessment/{session_id}")
def assessment_delete(
    session_id: str,
    token: str = Depends(require_session_token),
    svc: AssessmentService = Depends(get_service),
):
    return svc.delete_session(session_id, token)


@router.get("/api/v1/nlp/status")
def nlp_status(svc: AssessmentService = Depends(get_service)):
    return svc.get_nlp_status()


@router.post("/api/v1/nlp/extract")
def nlp_extract_preview(req: NLPExtractRequest, svc: AssessmentService = Depends(get_service)):
    return svc.extract_nlp_preview(req.text, active_question=req.active_question)


@router.post("/api/v1/assessment/start-nl")
def assessment_start_nl(req: StartNLAssessmentRequest, svc: AssessmentService = Depends(get_service)):
    return svc.start_assessment_nl(
        age=req.age,
        sex=req.sex,
        chief_complaint_text=req.chief_complaint_text,
        max_questions=req.max_questions,
        include_kg_context=req.include_kg_context,
        confirmation_mode=req.confirmation_mode,
    )


@router.post("/api/v1/assessment/{session_id}/answer-nl")
def assessment_answer_nl(
    session_id: str,
    req: SubmitNLAnswerRequest,
    token: str = Depends(require_session_token),
    svc: AssessmentService = Depends(get_service),
):
    return svc.submit_answer_nl(
        session_id=session_id,
        session_token=token,
        user_text=req.user_text,
        preview_only=req.preview_only,
        expected_revision=req.expected_revision,
        idempotency_key=req.idempotency_key,
        confirmation_mode=req.confirmation_mode,
    )


@router.post("/api/v1/assessment/{session_id}/clarify")
def assessment_clarify(
    session_id: str,
    req: ClarifyObservationRequest,
    token: str = Depends(require_session_token),
    svc: AssessmentService = Depends(get_service),
):
    return svc.clarify_observation(
        session_id=session_id,
        session_token=token,
        clarification_id=req.clarification_id,
        presence_status=req.presence_status,
        evidence_id=req.evidence_id,
        selected_concept_id=req.selected_concept_id,
        value=req.value,
        expected_revision=req.expected_revision,
        idempotency_key=req.idempotency_key,
    )


@router.get("/api/v1/assessment/{session_id}/proposals")
def assessment_proposals(
    session_id: str,
    token: str = Depends(require_session_token),
    svc: AssessmentService = Depends(get_service),
):
    return svc.get_pending_proposals(session_id, token)


@router.post("/api/v1/assessment/{session_id}/evidence-confirm")
def assessment_evidence_confirm(
    session_id: str,
    req: ConfirmEvidenceBatchRequest,
    token: str = Depends(require_session_token),
    svc: AssessmentService = Depends(get_service),
):
    return svc.confirm_evidence_batch(
        session_id=session_id,
        session_token=token,
        items=[it.model_dump() for it in req.items],
        batch_action=req.batch_action,
        expected_revision=req.expected_revision,
        idempotency_key=req.idempotency_key,
    )
