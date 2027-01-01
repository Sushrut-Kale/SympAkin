"""Versioned FastAPI routes for health, system metadata, and adaptive assessment sessions."""

from __future__ import annotations

from backend.app import RELEASE_ID, VERSION

from fastapi import APIRouter, Depends, Header, Request

from backend.app.core.exceptions import SessionOwnershipError
from backend.app.schemas.anatomy import AnatomyObserveRequest, AnatomyObserveResponse, AnatomyRegionsResponse
from backend.app.schemas.language import (
    LanguageAnalyzeRequest,
    LanguageAnalyzeResponse,
    LanguageLocalizeRequest,
    LanguagePreferencesRequest,
)
from backend.app.schemas.voice import (
    VoiceCancelRequest,
    VoiceSynthesizeRequest,
    VoiceSynthesizeResponse,
    VoiceTranscribeJsonRequest,
    VoiceTranscribeResponse,
)
from backend.app.schemas.assessment import (
    ClarifyObservationRequest,
    ConfirmEvidenceBatchRequest,
    DifferentialResponse,
    FinishAssessmentResponse,
    NLPExtractRequest,
    ReasoningPreviewRequest,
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
from nlp.conversation.conversation_engine import ConversationEngine
from nlp.conversation.schemas import (
    ConversationActionRequest,
    ConversationMessageRequest,
    ConversationStartRequest,
)

router = APIRouter()


def get_service(request: Request) -> AssessmentService:
    return request.app.state.assessment_service


def get_conversation_engine(request: Request) -> ConversationEngine:
    eng = getattr(request.app.state, "conversation_engine", None)
    if eng is None:
        eng = ConversationEngine(request.app.state.assessment_service)
        request.app.state.conversation_engine = eng
    return eng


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
        "association_readiness": svc.get_association_readiness(),
    }


@router.get("/api/v1/system/version")
def system_version(svc: AssessmentService = Depends(get_service)) -> dict[str, str]:
    return {
        "backend_version": VERSION,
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
        research_mode=req.research_mode.value,
        license_profile=req.license_profile,
        explicit_setting=req.explicit_setting,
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
        research_mode=req.research_mode.value,
        license_profile=req.license_profile,
        explicit_setting=req.explicit_setting,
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


# --- V4.1 Offline Conversational Intelligence Endpoints ---


@router.get("/api/v1/conversation/status")
def conversation_status(eng: ConversationEngine = Depends(get_conversation_engine)):
    return eng.status()


@router.post("/api/v1/conversation/start")
def conversation_start(req: ConversationStartRequest, eng: ConversationEngine = Depends(get_conversation_engine)):
    return eng.start_conversation(
        age=req.age,
        sex=req.sex,
        initial_message=req.initial_message,
        max_questions=req.max_questions,
        include_kg_context=req.include_kg_context,
        research_mode=req.research_mode.value,
        license_profile=req.license_profile,
        explicit_setting=req.explicit_setting,
    )


@router.post("/api/v1/conversation/{session_id}/message")
def conversation_message(
    session_id: str,
    req: ConversationMessageRequest,
    token: str = Depends(require_session_token),
    eng: ConversationEngine = Depends(get_conversation_engine),
):
    return eng.process_message(
        session_id=session_id,
        session_token=token,
        message=req.message,
        expected_revision=req.expected_revision,
        idempotency_key=req.idempotency_key,
        proposal_actions=[a.model_dump() for a in req.proposal_actions] if req.proposal_actions else None,
    )


@router.get("/api/v1/conversation/{session_id}/state")
def conversation_state(
    session_id: str,
    token: str = Depends(require_session_token),
    eng: ConversationEngine = Depends(get_conversation_engine),
):
    return eng.get_state(session_id, token)


@router.get("/api/v1/conversation/{session_id}/summary")
def conversation_summary(
    session_id: str,
    token: str = Depends(require_session_token),
    eng: ConversationEngine = Depends(get_conversation_engine),
):
    return eng.get_summary(session_id, token)


@router.get("/api/v1/conversation/{session_id}/history")
def conversation_history(
    session_id: str,
    token: str = Depends(require_session_token),
    eng: ConversationEngine = Depends(get_conversation_engine),
):
    return eng.get_history(session_id, token)


@router.post("/api/v1/conversation/{session_id}/pause")
def conversation_pause(
    session_id: str,
    req: ConversationActionRequest | None = None,
    token: str = Depends(require_session_token),
    eng: ConversationEngine = Depends(get_conversation_engine),
):
    return eng.pause(
        session_id,
        token,
        expected_revision=req.expected_revision if req else None,
        idempotency_key=req.idempotency_key if req else None,
    )


@router.post("/api/v1/conversation/{session_id}/resume")
def conversation_resume(
    session_id: str,
    req: ConversationActionRequest | None = None,
    token: str = Depends(require_session_token),
    eng: ConversationEngine = Depends(get_conversation_engine),
):
    return eng.resume(
        session_id,
        token,
        expected_revision=req.expected_revision if req else None,
        idempotency_key=req.idempotency_key if req else None,
    )


@router.post("/api/v1/conversation/{session_id}/finish")
def conversation_finish(
    session_id: str,
    req: ConversationActionRequest | None = None,
    token: str = Depends(require_session_token),
    eng: ConversationEngine = Depends(get_conversation_engine),
):
    return eng.finish(
        session_id,
        token,
        expected_revision=req.expected_revision if req else None,
        idempotency_key=req.idempotency_key if req else None,
    )


@router.delete("/api/v1/conversation/{session_id}")
def conversation_delete(
    session_id: str,
    token: str = Depends(require_session_token),
    eng: ConversationEngine = Depends(get_conversation_engine),
):
    return eng.delete(session_id, token)


# --- V5.0-D Multi-Engine Reasoning Orchestration Endpoints ---


@router.get("/api/v1/reasoning/status")
def reasoning_status(svc: AssessmentService = Depends(get_service)):
    return svc.get_reasoning_status()


@router.get("/api/v1/reasoning/capabilities")
def reasoning_capabilities(svc: AssessmentService = Depends(get_service)):
    return svc.get_reasoning_capabilities()


@router.get("/api/v1/reasoning/models")
def reasoning_models(
    svc: AssessmentService = Depends(get_service),
    x_admin_key: str | None = Header(default=None, alias="X-Admin-Key"),
):
    verify_admin_key(x_admin_key, svc.settings.admin_key)
    return svc.get_reasoning_models()


@router.post("/api/v1/reasoning/preview")
def reasoning_preview(req: ReasoningPreviewRequest, svc: AssessmentService = Depends(get_service)):
    return svc.preview_reasoning(
        age=req.age,
        sex=req.sex,
        chief_complaint=req.chief_complaint,
        observed_answers=req.observed_answers,
        research_mode=req.research_mode.value,
        license_profile=req.license_profile,
        association_cohort=req.association_cohort,
        explicit_setting=req.explicit_setting,
        top_k=req.top_k,
    )


@router.get("/api/v1/assessment/{session_id}/reasoning")
def assessment_reasoning(
    session_id: str,
    cohort: int | None = None,
    setting: str | None = None,
    top_k: int = 10,
    token: str = Depends(require_session_token),
    svc: AssessmentService = Depends(get_service),
):
    return svc.get_session_reasoning(
        session_id=session_id,
        session_token=token,
        association_cohort=cohort,
        explicit_setting=setting,
        top_k=max(1, min(top_k, 50)),
    )


@router.get("/api/v1/assessment/{session_id}/evidence-ledger")
def assessment_evidence_ledger(
    session_id: str,
    token: str = Depends(require_session_token),
    svc: AssessmentService = Depends(get_service),
):
    return svc.get_session_evidence_ledger(session_id, token)


@router.get("/api/v1/assessment/{session_id}/research-summary")
def assessment_research_summary(
    session_id: str,
    cohort: int | None = None,
    setting: str | None = None,
    top_k: int = 10,
    token: str = Depends(require_session_token),
    svc: AssessmentService = Depends(get_service),
):
    return svc.get_session_research_summary(
        session_id=session_id,
        session_token=token,
        association_cohort=cohort,
        explicit_setting=setting,
        top_k=max(1, min(top_k, 50)),
    )


@router.get("/api/v1/assessment/{session_id}/engine-explanations")
def assessment_engine_explanations(
    session_id: str,
    cohort: int | None = None,
    setting: str | None = None,
    top_k: int = 10,
    token: str = Depends(require_session_token),
    svc: AssessmentService = Depends(get_service),
):
    return svc.get_session_engine_explanations(
        session_id=session_id,
        session_token=token,
        association_cohort=cohort,
        explicit_setting=setting,
        top_k=max(1, min(top_k, 50)),
    )


# --- V6.0-B Interactive 3D Patient Anatomy & Spatial Localization Endpoints ---


@router.get("/api/v1/anatomy/regions", response_model=AnatomyRegionsResponse)
def anatomy_regions(svc: AssessmentService = Depends(get_service)):
    return svc.get_anatomy_regions()


@router.post("/api/v1/anatomy/{session_id}/observe", response_model=AnatomyObserveResponse)
def anatomy_observe(
    session_id: str,
    req: AnatomyObserveRequest,
    token: str = Depends(require_session_token),
    svc: AssessmentService = Depends(get_service),
):
    return svc.observe_anatomy(
        session_id=session_id,
        session_token=token,
        req_data=req.model_dump(),
    )


# --- V7.0-A Offline Speech & Voice Interaction Endpoints ---


@router.get("/api/v1/voice/status")
def voice_status(svc: AssessmentService = Depends(get_service)):
    return svc.get_voice_status()


@router.get("/api/v1/voice/capabilities")
def voice_capabilities(svc: AssessmentService = Depends(get_service)):
    return svc.get_voice_capabilities()


@router.post("/api/v1/voice/transcribe", response_model=VoiceTranscribeResponse)
async def voice_transcribe(
    request: Request,
    token: str = Depends(require_session_token),
    svc: AssessmentService = Depends(get_service),
):
    import base64
    from backend.app.core.exceptions import ValidationInputError

    ct = (request.headers.get("content-type") or "").lower()
    if ct.startswith("multipart/form-data"):
        form = await request.form()
        session_id = str(form.get("session_id") or "").strip()
        language = str(form.get("language") or "en").strip()
        request_id = str(form.get("request_id") or "").strip() or None
        use_prompt = str(form.get("use_medical_prompt") or "true").lower() != "false"
        allow_experimental = str(form.get("allow_experimental") or "false").lower() == "true"
        up = form.get("audio_file")
        if up is None or not hasattr(up, "read"):
            raise ValidationInputError("audio_file upload part is required.")
        raw_bytes = await up.read(10 * 1024 * 1024 + 1)
        if len(raw_bytes) > 10 * 1024 * 1024:
            from backend.app.core.exceptions import SympAkinError
            raise SympAkinError(code="AUDIO_TOO_LARGE", message="Audio file exceeds 10 MB limit.", http_status=413)
        audio_b64 = base64.b64encode(raw_bytes).decode("ascii")
        up_ct = str(getattr(up, "content_type", None) or form.get("content_type") or "audio/wav")
    else:
        try:
            body_json = await request.json()
        except Exception as exc:
            raise ValidationInputError("Invalid voice transcribe JSON request.") from exc
        parsed = VoiceTranscribeJsonRequest.model_validate(body_json)
        session_id = parsed.session_id
        audio_b64 = parsed.audio_base64
        up_ct = parsed.content_type
        language = parsed.language
        use_prompt = parsed.use_medical_prompt
        allow_experimental = parsed.allow_experimental
        request_id = parsed.request_id

    if not session_id:
        raise ValidationInputError("session_id is required.")

    return svc.transcribe_session_audio(
        session_id=session_id,
        session_token=token,
        audio_base64=audio_b64,
        content_type=up_ct,
        language=language,
        use_medical_prompt=use_prompt,
        allow_experimental=allow_experimental,
        request_id=request_id,
    )


@router.post("/api/v1/voice/synthesize", response_model=VoiceSynthesizeResponse)
def voice_synthesize(
    req: VoiceSynthesizeRequest,
    token: str = Depends(require_session_token),
    svc: AssessmentService = Depends(get_service),
):
    return svc.synthesize_session_speech(
        session_id=req.session_id,
        session_token=token,
        text=req.text,
        engine=req.engine,
        voice_id=req.voice_id,
        speed=req.speed,
        request_id=req.request_id,
    )


@router.post("/api/v1/voice/cancel")
def voice_cancel(
    req: VoiceCancelRequest,
    token: str = Depends(require_session_token),
    svc: AssessmentService = Depends(get_service),
):
    return svc.cancel_session_voice(session_id=req.session_id, session_token=token, request_id=req.request_id)


# --- V7.1 Offline Multilingual Intelligence, Preferences & Localization Endpoints ---


@router.get("/api/v1/language/capabilities")
def language_capabilities(svc: AssessmentService = Depends(get_service)):
    from pathlib import Path
    import json
    from backend.app.config.paths import get_sympakin_root

    root = get_sympakin_root()
    idx = root / "artifacts" / "multilingual_v7_1" / "indexes"
    term_meta = {}
    if (idx / "multilingual_terminology_registry.json").is_file():
        d = json.loads((idx / "multilingual_terminology_registry.json").read_text(encoding="utf-8"))
        term_meta = {
            "ddxplus_evidence_count": d.get("ddxplus_evidence_count"),
            "ddxplus_evidence_with_hi_mr": d.get("ddxplus_evidence_with_hi_mr"),
            "anatomy_region_total": d.get("anatomy_region_total"),
            "anatomy_region_localized": d.get("anatomy_region_localized"),
        }
    cat_p = root / "artifacts" / "system_v8_0" / "indexes" / "categorical_value_localization_registry.json"
    if cat_p.is_file():
        cm = json.loads(cat_p.read_text(encoding="utf-8"))
        term_meta["categorical_value_token_total"] = cm.get("total_ev_token_entries")
        term_meta["categorical_value_token_localized"] = cm.get("localized_hi_mr")
    asr_qual = {}
    asr_ev_p = root / "artifacts" / "system_v8_0" / "evaluation" / "asr_independent_evaluation.json"
    if asr_ev_p.is_file():
        am = json.loads(asr_ev_p.read_text(encoding="utf-8"))
        asr_qual = am.get("qualification_by_language", {})
    live_voice = svc.get_voice_status()
    return {
        "schema_version": "2.1.0-v8.1",
        "offline_only": True,
        "supported_input_modes": ["AUTO", "ENGLISH", "HINDI", "MARATHI"],
        "supported_response_languages": ["en", "hi", "mr"],
        "supported_scripts": ["Latn", "Deva", "Mixed"],
        "code_switching_supported": ["hi-en", "mr-en", "hi-Latn", "mr-Latn"],
        "asr_qualification_by_language": asr_qual,
        "live_asr_identity": live_voice.get("asr_identity") or {"selected_model_id": live_voice.get("asr_model"), "worker_ready": bool(live_voice.get("asr_ready"))},
        "experimental_indic_voice_default_enabled": False,
        "question_display_policy": "BILINGUAL_EN_FALLBACK_FOR_UNREVIEWED_MT",
        "voices_by_language": {
            "en": [{"voice_id": "am_michael", "engine": "kokoro", "license": "Apache-2.0"}, {"voice_id": "bm_george", "engine": "kokoro", "license": "Apache-2.0"}, {"voice_id": "af_heart", "engine": "kokoro", "license": "Apache-2.0"}],
            "hi": [{"voice_id": "hm_omega", "engine": "kokoro", "license": "Apache-2.0"}, {"voice_id": "hf_alpha", "engine": "kokoro", "license": "Apache-2.0"}],
            "mr": [{"voice_id": "mm_vivek", "engine": "bol_tts_marathi", "license": "Apache-2.0"}, {"voice_id": "mf_asha", "engine": "bol_tts_marathi", "license": "Apache-2.0"}],
        },
        "terminology_coverage": term_meta,
    }


@router.get("/api/v1/language/categorical-values")
def language_categorical_values(evidence_id: str | None = None):
    """Return V8.0 localized DDXPlus categorical value tokens preserving canonical IDs and provenance."""
    from pathlib import Path
    import json
    from backend.app.config.paths import get_sympakin_root

    cat_p = get_sympakin_root() / "artifacts" / "system_v8_0" / "indexes" / "categorical_value_localization_registry.json"
    if not cat_p.is_file():
        return {"total_ev_token_entries": 0, "localized_hi_mr": 0, "entries": []}
    data = json.loads(cat_p.read_text(encoding="utf-8"))
    if evidence_id:
        data = {**data, "entries": [e for e in data.get("entries", []) if e.get("evidence_id") == evidence_id]}
    return data


@router.get("/api/v1/language/terminology")
def language_terminology():
    from pathlib import Path
    import json
    from backend.app.config.paths import get_sympakin_root

    idx = get_sympakin_root() / "artifacts" / "multilingual_v7_1" / "indexes"
    term_p = idx / "multilingual_terminology_registry.json"
    anat_p = idx / "anatomy_localization_registry.json"
    return {
        "terminology": json.loads(term_p.read_text(encoding="utf-8")) if term_p.is_file() else {"entries": []},
        "anatomy": json.loads(anat_p.read_text(encoding="utf-8")) if anat_p.is_file() else {"regions": []},
    }


@router.post("/api/v1/language/analyze", response_model=LanguageAnalyzeResponse)
def language_analyze(req: LanguageAnalyzeRequest):
    from nlp.multilingual.integration.pipeline import analyze_multilingual_turn

    return analyze_multilingual_turn(
        req.text,
        input_language=req.input_language,
        response_language=req.response_language,
    )


@router.post("/api/v1/language/localize-response")
def language_localize_response(req: LanguageLocalizeRequest):
    from backend.app.core.exceptions import SympAkinError
    from nlp.multilingual.dialogue.response_localizer import LOCALIZED_TEMPLATES, localize_template

    if req.template_key not in LOCALIZED_TEMPLATES["en"]:
        raise SympAkinError(code="UNKNOWN_TEMPLATE_KEY", message="Requested localization template key does not exist.", http_status=404)
    return {
        "template_key": req.template_key,
        "response_language": req.response_language,
        "text": localize_template(req.template_key, req.response_language),
    }


@router.post("/api/v1/language/{session_id}/preferences")
def language_update_preferences(
    session_id: str,
    req: LanguagePreferencesRequest,
    token: str = Depends(require_session_token),
    svc: AssessmentService = Depends(get_service),
):
    """Update session language preferences strictly WITHOUT altering evidence, posterior, or revision."""
    sess = svc.sessions.get_session(session_id, token)
    payload = dict(sess.get("payload") or {})
    prefs = dict(payload.get("language_preferences") or {})
    updates = req.model_dump(exclude_none=True)
    prefs.update(updates)
    payload["language_preferences"] = prefs
    # Store preferences inside session payload without bumping clinical revision or touching observed_answers
    svc.sessions.update_payload_only(session_id, payload) if hasattr(svc.sessions, "update_payload_only") else None
    return {
        "session_id": session_id,
        "language_preferences": prefs,
        "confirmed_evidence_count": len(payload.get("observed_answers") or {}),
        "evidence_mutated": False,
        "posterior_mutated": False,
        "clinical_revision_unchanged": True,
    }


# --- V9.0 System Hardware Profile, Privacy-Safe Diagnostics & Release Metadata ---


@router.get("/api/v1/system/hardware-profile")
def system_hardware_profile():
    """Detect local compute profile without network calls or telemetry."""
    import os
    import platform
    import shutil
    import subprocess

    cpu_count = os.cpu_count() or 1
    gpu_name = None
    has_nvidia = False
    nvidia_smi = shutil.which("nvidia-smi")
    if nvidia_smi:
        try:
            out = subprocess.check_output(
                [nvidia_smi, "--query-gpu=name", "--format=csv,noheader"],
                stderr=subprocess.DEVNULL,
                timeout=3,
                text=True,
            ).strip()
            if out:
                gpu_name = out.splitlines()[0].strip()
                has_nvidia = True
        except Exception:
            pass

    override = os.environ.get("SYMPAKIN_HARDWARE_PROFILE")
    if override in ("GPU_BALANCED", "CPU_ONLY", "LOW_RESOURCE", "2D_FALLBACK"):
        recommended = override
    elif has_nvidia:
        recommended = "GPU_BALANCED"
    elif cpu_count >= 8:
        recommended = "CPU_ONLY"
    else:
        recommended = "LOW_RESOURCE"

    return {
        "schema_version": "1.0.0",
        "release_version": VERSION,
        "platform": platform.platform(),
        "machine": platform.machine(),
        "cpu_count": cpu_count,
        "has_nvidia_gpu": has_nvidia,
        "gpu_name": gpu_name,
        "recommended_profile": recommended,
        "available_profiles": ["GPU_BALANCED", "CPU_ONLY", "LOW_RESOURCE", "2D_FALLBACK"],
        "offline_only": True,
    }


@router.get("/api/v1/system/about")
def system_about(svc: AssessmentService = Depends(get_service)):
    """Return V9.0.0 release identity, license boundary, and clinical research status."""
    return {
        "product_name": "SympAkin",
        "release_id": RELEASE_ID,
        "version": VERSION,
        "classification": "CONTROLLED_RESEARCH_RELEASE_WITH_CLINICAL_LIMITATIONS",
        "dataset_snapshot_version": svc.settings.dataset_snapshot_version,
        "offline_only": True,
        "external_ai_apis": False,
        "clinical_disclaimer": "Research and educational decision-support prototype only. Not a licensed physician or clinically validated diagnostic device.",
        "clinical_blockers": ["GATE_57 (0/750 clinician NLP reviews)", "GATE_58 (4 emergency rules pending clinician sign-off)", "GATE_59 (0 prospective clinical evaluations)"],
        "license_summary": "Permissive core (Apache-2.0 / MIT / CC-BY-4.0 / OFL-1.1); optional GPL-3.0 voice phonemization extension isolated in voice worker subprocess.",
    }


@router.get("/api/v1/system/diagnostics")
def system_diagnostics(svc: AssessmentService = Depends(get_service)):
    """Export privacy-safe system diagnostics (zero patient text, zero transcripts, zero session tokens)."""
    from datetime import datetime, timezone

    return {
        "schema_version": "1.0.0",
        "exported_at_utc": datetime.now(timezone.utc).isoformat(),
        "release_id": RELEASE_ID,
        "version": VERSION,
        "privacy_guarantee": "NO_PATIENT_TEXT_NO_TRANSCRIPTS_NO_TOKENS_NO_PII",
        "storage_scope": "LOCAL_USER",
        "voice_worker_configured": bool(svc.settings.voice_worker_url or svc.settings.voice_auto_spawn_worker),
        "rate_limit_per_minute": svc.settings.rate_limit_per_minute,
        "offline_only": True,
        "voice_status": {
            key: value for key, value in svc.get_voice_status().items()
            if key in ("status", "worker_available", "asr_available", "tts_available") and isinstance(value, (bool, str))
        },
        "hardware_profile": system_hardware_profile(),
    }
