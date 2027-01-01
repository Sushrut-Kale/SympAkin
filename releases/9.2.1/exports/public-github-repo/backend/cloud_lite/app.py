"""Minimal Cloud Lite FastAPI application (zero PyTorch/CUDA/DuckDB/ONNX/PyMuPDF imports)."""

from __future__ import annotations

import hashlib
import hmac
import os
import secrets
import time
from collections import deque
from contextlib import asynccontextmanager
from typing import Any

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from backend.app.system.capabilities import OperatingMode, build_capability_registry
from backend.cloud_lite.demo_model import (
    DEMO_CONDITIONS,
    DEMO_VERSION,
    PREDEFINED_SCENARIOS,
    compute_posterior,
    entropy_bits,
    extract_demo_proposals,
    screen_safety,
    select_next_demo_question,
)

MAX_SESSIONS = int(os.environ.get("SYMPAKIN_CLOUD_MAX_SESSIONS", "100"))
SESSION_TTL_S = int(os.environ.get("SYMPAKIN_CLOUD_SESSION_TTL_S", "900"))
RATE_LIMIT_PER_MIN = int(os.environ.get("SYMPAKIN_CLOUD_RATE_LIMIT_PER_MIN", "60"))
MAX_BODY_BYTES = int(os.environ.get("SYMPAKIN_CLOUD_MAX_BODY_BYTES", "16384"))
START_TIME = time.monotonic()


class StartRequest(BaseModel):
    initial_message: str | None = Field(default=None, max_length=500)
    scenario_id: str | None = Field(default=None, max_length=64)
    age: int | None = Field(default=None, ge=0, le=120)
    sex: str | None = Field(default="UNKNOWN", max_length=16)


class ProposalAction(BaseModel):
    action: str = Field(..., pattern="^(CONFIRM|REJECT)$")
    proposal_id: str = Field(..., max_length=80)
    hmac_tag: str | None = Field(default=None, max_length=128)


class MessageRequest(BaseModel):
    message: str = Field(default="", max_length=500)
    expected_revision: int | None = Field(default=None, ge=1)
    proposal_actions: list[ProposalAction] = Field(default_factory=list, max_length=16)
    question_answer: dict[str, str] | None = None


def _sign_proposal(secret_key: bytes, session_id: str, proposal_id: str, evidence_id: str, assertion: str) -> str:
    msg = f"{session_id}|{proposal_id}|{evidence_id}|{assertion}".encode("utf-8")
    return hmac.new(secret_key, msg, hashlib.sha256).hexdigest()


def create_cloud_lite_app() -> FastAPI:
    signing_key = os.environ.get("SYMPAKIN_CLOUD_SIGNING_KEY", "").encode("utf-8") or secrets.token_bytes(32)
    origins_env = os.environ.get("SYMPAKIN_CLOUD_ALLOWED_ORIGINS", "http://127.0.0.1:5173,http://localhost:5173,http://127.0.0.1:4173,http://localhost:4173")
    allowed_origins = [o.strip() for o in origins_env.split(",") if o.strip() and o.strip() != "*"]

    sessions: dict[str, dict[str, Any]] = {}
    rate_buckets: dict[str, deque[float]] = {}

    def purge_expired() -> None:
        now = time.time()
        dead = [sid for sid, s in sessions.items() if now >= s["expires_at"]]
        for sid in dead:
            sessions.pop(sid, None)
        if len(sessions) > MAX_SESSIONS:
            oldest = sorted(sessions.items(), key=lambda kv: kv[1]["updated_at"])
            for sid, _ in oldest[: len(sessions) - MAX_SESSIONS]:
                sessions.pop(sid, None)

    def check_rate(client_key: str) -> None:
        now = time.monotonic()
        dq = rate_buckets.setdefault(client_key, deque())
        while dq and now - dq[0] > 60.0:
            dq.popleft()
        if len(dq) >= RATE_LIMIT_PER_MIN:
            raise HTTPException(status_code=429, detail={"error_code": "RATE_LIMITED", "message": "Too many requests."})
        dq.append(now)

    def require_session(session_id: str, x_session_token: str | None = Header(default=None)) -> dict[str, Any]:
        purge_expired()
        sess = sessions.get(session_id)
        if not sess:
            raise HTTPException(status_code=404, detail={"error_code": "SESSION_NOT_FOUND", "message": "Demonstration session expired or deleted."})
        if not x_session_token or not hmac.compare_digest(sess["token"], x_session_token):
            raise HTTPException(status_code=401, detail={"error_code": "SESSION_UNAUTHORIZED", "message": "Invalid or missing session token."})
        return sess

    def serialize_turn(sess: dict[str, Any], *, notes: list[str] | None = None, include_token: bool = False) -> dict[str, Any]:
        probs = compute_posterior(sess["confirmed"])
        asked = set(sess["confirmed"].keys()) | set(sess["skipped"])
        next_q = None if sess["dialogue_state"] in ("PAUSED", "COMPLETED", "SAFETY_ALERT") else select_next_demo_question(probs, asked)
        ranking = sorted(
            [
                {
                    "disease_id": c["id"],
                    "disease_name": c["name"],
                    "calibrated_benchmark_score": round(float(probs[i]), 4),
                    "score_semantics": "synthetic_cloud_lite_demo_only",
                }
                for i, c in enumerate(DEMO_CONDITIONS)
            ],
            key=lambda x: x["calibrated_benchmark_score"],
            reverse=True,
        )
        out: dict[str, Any] = {
            "session_id": sess["session_id"],
            "mode": OperatingMode.CLOUD_LITE.value,
            "revision": sess["revision"],
            "dialogue_state": sess["dialogue_state"],
            "confirmed_evidence_count": len(sess["confirmed"]),
            "confirmed_observations": [
                {"evidence_id": k, "status": v} for k, v in sorted(sess["confirmed"].items())
            ],
            "pending_proposals": [
                {
                    "proposal_id": p["proposal_id"],
                    "evidence_id": p["evidence_id"],
                    "label": p["label"],
                    "proposed_assertion": p["proposed_assertion"],
                    "hmac_tag": p["hmac_tag"],
                    "source_phrase": p["source_phrase"],
                }
                for p in sess["pending"].values()
            ],
            "current_pending_question": next_q,
            "entropy_bits": round(entropy_bits(probs), 4),
            "safety_status": sess["safety_status"],
            "notes": notes or [],
            "synthetic_ranking": ranking[:5],
            "research_notice": "Synthetic Cloud Lite demonstration only — not clinical diagnosis.",
            "expires_at": sess["expires_at"],
        }
        if include_token:
            out["session_token"] = sess["token"]
        return out

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        purge_expired()
        yield
        sessions.clear()

    app = FastAPI(
        title="SympAkin Cloud Lite (Synthetic Research Demo)",
        version=DEMO_VERSION,
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=allowed_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "DELETE"],
        allow_headers=["Content-Type", "X-Session-Token", "X-Correlation-ID"],
    )

    @app.middleware("http")
    async def cloud_security_mw(request: Request, call_next):
        corr_id = secrets.token_hex(8)
        cl = request.headers.get("content-length")
        if cl and cl.isdigit() and int(cl) > MAX_BODY_BYTES:
            return JSONResponse(status_code=413, content={"correlation_id": corr_id, "error_code": "PAYLOAD_TOO_LARGE", "message": "Request exceeds Cloud Lite 16 KB limit."})
        # True streamed body size enforcement (prevents chunked transfer bypass)
        if request.method in ("POST", "PUT", "PATCH"):
            chunks: list[bytes] = []
            total = 0
            async for chunk in request.stream():
                total += len(chunk)
                if total > MAX_BODY_BYTES:
                    return JSONResponse(status_code=413, content={"correlation_id": corr_id, "error_code": "PAYLOAD_TOO_LARGE", "message": "Streamed request exceeds Cloud Lite 16 KB limit."})
                chunks.append(chunk)
            request._body = b"".join(chunks)
        client_ip = request.client.host if request.client else "unknown"
        if request.url.path != "/health/live":
            try:
                check_rate(client_ip)
            except HTTPException as exc:
                return JSONResponse(status_code=exc.status_code, content={"correlation_id": corr_id, **(exc.detail if isinstance(exc.detail, dict) else {"message": str(exc.detail)})})
        resp = await call_next(request)
        resp.headers["X-Correlation-ID"] = corr_id
        resp.headers["X-Content-Type-Options"] = "nosniff"
        resp.headers["X-Frame-Options"] = "DENY"
        resp.headers["Referrer-Policy"] = "no-referrer"
        resp.headers["Cache-Control"] = "no-store"
        return resp

    @app.get("/health/live")
    def health_live() -> dict[str, Any]:
        return {"status": "alive", "mode": OperatingMode.CLOUD_LITE.value}

    @app.get("/health/ready")
    def health_ready() -> dict[str, Any]:
        purge_expired()
        return {
            "status": "ready",
            "mode": OperatingMode.CLOUD_LITE.value,
            "safety_subsystem": "active",
            "model_loaded": DEMO_VERSION,
            "active_demo_sessions": len(sessions),
            "max_demo_sessions": MAX_SESSIONS,
            "uptime_seconds": round(time.monotonic() - START_TIME, 1),
        }

    @app.get("/api/v1/system/version")
    def system_version() -> dict[str, Any]:
        return {"version": DEMO_VERSION, "mode": OperatingMode.CLOUD_LITE.value, "clinical_validation": False}

    @app.get("/api/v1/system/capabilities")
    def system_capabilities() -> dict[str, Any]:
        return build_capability_registry(mode=OperatingMode.CLOUD_LITE)

    @app.get("/api/v1/cloud/scenarios")
    def cloud_scenarios() -> dict[str, Any]:
        return {"mode": OperatingMode.CLOUD_LITE.value, "scenarios": PREDEFINED_SCENARIOS}

    @app.post("/api/v1/conversation/start")
    def conversation_start(body: StartRequest) -> dict[str, Any]:
        purge_expired()
        if len(sessions) >= MAX_SESSIONS:
            raise HTTPException(status_code=503, detail={"error_code": "DEMO_CAPACITY_REACHED", "message": "Cloud Lite session cap reached; retry shortly or use the Local Engine."})
        text = (body.initial_message or "").strip()
        if not text and body.scenario_id:
            scen = next((s for s in PREDEFINED_SCENARIOS if s["id"] == body.scenario_id), None)
            if not scen:
                raise HTTPException(status_code=404, detail={"error_code": "SCENARIO_NOT_FOUND", "message": "Unknown synthetic scenario."})
            text = scen["input"]

        now = time.time()
        sid = f"cloud_{secrets.token_hex(8)}"
        tok = secrets.token_urlsafe(24)
        safety = screen_safety(text) if text else {"triggered": False, "severity": "NONE", "message": None}
        extracted, notes = extract_demo_proposals(text) if text else ([], [])
        pending: dict[str, dict[str, Any]] = {}
        for item in extracted:
            pid = f"prop_{secrets.token_hex(6)}"
            pending[pid] = {
                **item,
                "proposal_id": pid,
                "hmac_tag": _sign_proposal(signing_key, sid, pid, item["evidence_id"], item["proposed_assertion"]),
            }
        sess: dict[str, Any] = {
            "session_id": sid,
            "token": tok,
            "revision": 1,
            "dialogue_state": "SAFETY_ALERT" if safety["triggered"] else ("AWAITING_CONFIRMATION" if pending else "IDLE"),
            "confirmed": {},
            "pending": pending,
            "skipped": set(),
            "safety_status": safety,
            "created_at": now,
            "updated_at": now,
            "expires_at": now + SESSION_TTL_S,
        }
        sessions[sid] = sess
        return serialize_turn(sess, notes=notes, include_token=True)

    @app.post("/api/v1/conversation/{session_id}/message")
    def conversation_message(session_id: str, body: MessageRequest, sess: dict[str, Any] = Depends(require_session)) -> dict[str, Any]:
        if body.expected_revision is not None and body.expected_revision != sess["revision"]:
            raise HTTPException(status_code=409, detail={"error_code": "REVISION_CONFLICT", "message": f"Expected revision {sess['revision']}."})

        notes: list[str] = []
        # 1. Explicit proposal actions (HMAC verified)
        for act in body.proposal_actions:
            prop = sess["pending"].get(act.proposal_id)
            if not prop:
                raise HTTPException(status_code=422, detail={"error_code": "PROPOSAL_NOT_FOUND", "message": "Proposal missing or already resolved."})
            if not act.hmac_tag or not hmac.compare_digest(prop["hmac_tag"], act.hmac_tag):
                raise HTTPException(status_code=422, detail={"error_code": "PROPOSAL_HMAC_INVALID", "message": "Missing or invalid proposal authenticity tag."})
            sess["pending"].pop(act.proposal_id, None)
            if act.action == "CONFIRM":
                sess["confirmed"][prop["evidence_id"]] = prop["proposed_assertion"]
            else:
                notes.append(f"Rejected proposal for {prop['label']}.")

        # 2. Explicit structured question answer
        if body.question_answer:
            eid = str(body.question_answer.get("evidence_id") or "")
            val = str(body.question_answer.get("value") or "").upper()
            if val in ("PRESENT", "ABSENT", "UNCERTAIN"):
                sess["confirmed"][eid] = val
            elif val == "UNKNOWN":
                sess["skipped"].add(eid)

        # 3. Free text staging (never auto-commits)
        msg = body.message.strip()
        if msg:
            safety = screen_safety(msg)
            if safety["triggered"]:
                sess["safety_status"] = safety
                sess["dialogue_state"] = "SAFETY_ALERT"
            else:
                extracted, ext_notes = extract_demo_proposals(msg)
                notes.extend(ext_notes)
                for item in extracted:
                    pid = f"prop_{secrets.token_hex(6)}"
                    sess["pending"][pid] = {
                        **item,
                        "proposal_id": pid,
                        "hmac_tag": _sign_proposal(signing_key, session_id, pid, item["evidence_id"], item["proposed_assertion"]),
                    }

        sess["revision"] += 1
        sess["updated_at"] = time.time()
        if sess["safety_status"]["triggered"]:
            sess["dialogue_state"] = "SAFETY_ALERT"
        elif sess["pending"]:
            sess["dialogue_state"] = "AWAITING_CONFIRMATION"
        elif sess["dialogue_state"] != "COMPLETED":
            sess["dialogue_state"] = "ASKING"
        return serialize_turn(sess, notes=notes)

    @app.get("/api/v1/conversation/{session_id}/state")
    def conversation_state(session_id: str, sess: dict[str, Any] = Depends(require_session)) -> dict[str, Any]:
        return serialize_turn(sess)

    @app.get("/api/v1/conversation/{session_id}/summary")
    def conversation_summary(session_id: str, sess: dict[str, Any] = Depends(require_session)) -> dict[str, Any]:
        return {
            **serialize_turn(sess),
            "disclaimer": "Illustrative synthetic Cloud Lite demonstration summary only. Not a medical diagnosis.",
        }

    @app.post("/api/v1/conversation/{session_id}/pause")
    def conversation_pause(session_id: str, sess: dict[str, Any] = Depends(require_session)) -> dict[str, Any]:
        sess["dialogue_state"] = "PAUSED"
        sess["revision"] += 1
        sess["updated_at"] = time.time()
        return serialize_turn(sess)

    @app.post("/api/v1/conversation/{session_id}/resume")
    def conversation_resume(session_id: str, sess: dict[str, Any] = Depends(require_session)) -> dict[str, Any]:
        sess["dialogue_state"] = "SAFETY_ALERT" if sess["safety_status"]["triggered"] else ("AWAITING_CONFIRMATION" if sess["pending"] else "IDLE")
        sess["revision"] += 1
        sess["updated_at"] = time.time()
        return serialize_turn(sess)

    @app.post("/api/v1/conversation/{session_id}/finish")
    def conversation_finish(session_id: str, sess: dict[str, Any] = Depends(require_session)) -> dict[str, Any]:
        sess["dialogue_state"] = "COMPLETED"
        sess["revision"] += 1
        sess["updated_at"] = time.time()
        return serialize_turn(sess)

    @app.delete("/api/v1/conversation/{session_id}")
    def conversation_delete(session_id: str, sess: dict[str, Any] = Depends(require_session)) -> dict[str, Any]:
        sessions.pop(session_id, None)
        return {"deleted": True, "session_id": session_id}

    @app.api_route("/api/v1/voice/{rest:path}", methods=["GET", "POST"])
    def voice_unavailable(rest: str) -> JSONResponse:
        return JSONResponse(
            status_code=501,
            content={"error_code": "CLOUD_LITE_UNSUPPORTED", "message": "Voice ASR/TTS is unavailable in Cloud Lite. Install the Local Engine and Voice Pack."},
        )

    @app.api_route("/api/v1/reasoning/preview", methods=["POST"])
    def research_reasoning_unavailable() -> JSONResponse:
        return JSONResponse(
            status_code=501,
            content={"error_code": "CLOUD_LITE_UNSUPPORTED", "message": "Research knowledge-graph reasoning is unavailable in Cloud Lite."},
        )

    return app


app = create_cloud_lite_app()
