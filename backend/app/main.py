"""FastAPI application entrypoint with lifespan checksum verification, security headers, & centralized errors."""

from __future__ import annotations

from backend.app import VERSION

import secrets
import re
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from backend.app.api.v1.routes import router as v1_router
from backend.app.config.settings import Settings, load_settings
from backend.app.core.exceptions import SympAkinError
from backend.app.observability.logger import get_audit_logger
from backend.app.security.auth_and_limits import SlidingWindowRateLimiter
from backend.app.services.assessment_service import AssessmentService
from nlp.conversation.conversation_engine import ConversationEngine
from nlp.conversation.exceptions import ConversationValidationError, IllegalDialogueTransitionError


def create_app(settings_override: Settings | None = None) -> FastAPI:
    settings = settings_override or load_settings()
    logger = get_audit_logger()
    rate_limiter = SlidingWindowRateLimiter(max_requests_per_minute=settings.rate_limit_per_minute)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        import os
        app.state.settings = settings
        app.state.assessment_service = AssessmentService(settings)
        app.state.assessment_service.sessions.purge_expired_sessions()
        app.state.conversation_engine = ConversationEngine(app.state.assessment_service)
        if os.environ.get("SYMPAKIN_PREWARM_ASSOCIATION", "0") == "1":
            app.state.assessment_service.prewarm_association_async()
        logger.info("SympAkin V3+V4.1 backend initialized cleanly (dataset=%s)", settings.dataset_snapshot_version)
        try:
            yield
        finally:
            if hasattr(app.state, "assessment_service"):
                app.state.assessment_service.shutdown()
            logger.info("SympAkin V3 backend shutting down gracefully.")

    app = FastAPI(
        title="SympAkin V9.1 Adaptive Medical Assessment Research Backend",
        version=VERSION,
        description="Research-only adaptive symptom assessment and differential inference API.",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.allowed_origins),
        allow_credentials=False,
        allow_methods=["GET", "POST", "DELETE"],
        allow_headers=["Content-Type", "X-Session-Token", "X-Companion-Token", "X-Admin-Key", "X-Correlation-ID"],
    )

    @app.middleware("http")
    async def security_and_correlation_middleware(request: Request, call_next):
        supplied = request.headers.get("X-Correlation-ID", "")
        corr_id = supplied if re.fullmatch(r"[A-Za-z0-9_-]{1,64}", supplied) else secrets.token_hex(8)
        request.state.correlation_id = corr_id

        # Check Content-Length header AND true bounded streaming size (reject oversized stream without unbounded RAM buffering)
        body_limit = settings.max_voice_body_bytes if request.url.path == "/api/v1/voice/transcribe" else settings.max_body_bytes
        cl = request.headers.get("content-length")
        if cl and cl.isdigit() and int(cl) > body_limit:
            return JSONResponse(
                status_code=413,
                content={"correlation_id": corr_id, "error_code": "PAYLOAD_TOO_LARGE", "message": "Request body exceeds max_body_bytes limit."},
            )
        if request.method in ("POST", "PUT", "PATCH"):
            chunks: list[bytes] = []
            total_bytes = 0
            async for chunk in request.stream():
                total_bytes += len(chunk)
                if total_bytes > body_limit:
                    return JSONResponse(
                        status_code=413,
                        content={"correlation_id": corr_id, "error_code": "PAYLOAD_TOO_LARGE", "message": "Request body exceeds max_body_bytes limit."},
                    )
                chunks.append(chunk)
            request._body = b"".join(chunks)

        # Cross-origin non-loopback /api/v1/* enforcement (Section 51: never rely on CORS alone!)
        if request.method != "OPTIONS" and request.url.path.startswith("/api/v1/"):
            origin = request.headers.get("origin")
            if origin:
                from urllib.parse import urlparse as _urlparse
                o_host = (_urlparse(origin).hostname or "").lower()
                if o_host not in ("127.0.0.1", "localhost", "::1"):
                    from companion.pairing import validate_loopback_host as _val_host
                    if not _val_host(request.headers.get("host")):
                        return JSONResponse(status_code=403, content={"correlation_id": corr_id, "error_code": "HOST_REJECTED", "message": "Non-loopback Host header rejected."})
                    exempt = {
                        "/api/v1/companion/health",
                        "/api/v1/companion/version",
                        "/api/v1/companion/status",
                        "/api/v1/companion/pairing/start",
                        "/api/v1/companion/pairing/complete",
                    }
                    if request.url.path not in exempt:
                        pm = getattr(app.state, "pairing_manager", None)
                        if pm is None:
                            return JSONResponse(status_code=401, content={"correlation_id": corr_id, "error_code": "COMPANION_UNAUTHORIZED", "message": "Pairing manager unavailable."})
                        try:
                            pm.validate_token(request.headers.get("x-companion-token"), origin)
                        except Exception as exc:
                            code = getattr(exc, "status_code", 401)
                            det = getattr(exc, "detail", {"error_code": "COMPANION_UNAUTHORIZED", "message": "Cross-origin access requires paired companion token."})
                            return JSONResponse(status_code=code, content={"correlation_id": corr_id, **(det if isinstance(det, dict) else {"message": str(det)})})

        client_ip = request.client.host if request.client else "unknown"
        try:
            if not (request.method == "GET" and request.url.path.startswith("/assets/")):
                rate_limiter.check(client_ip)
        except SympAkinError as exc:
            return JSONResponse(
                status_code=exc.http_status,
                content={"correlation_id": corr_id, "error_code": exc.code, "message": exc.message},
            )

        response = await call_next(request)
        response.headers["X-Correlation-ID"] = corr_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        route = request.scope.get("route")
        logger.info("corr_id=%s method=%s route=%s status=%s", corr_id, request.method, getattr(route, "path", "static"), response.status_code)
        if request.url.path.startswith(("/api/", "/health/")):
            response.headers["Cache-Control"] = "no-store"
        if response.headers.get("content-type", "").startswith("text/html") and request.url.path not in ("/docs", "/redoc", "/docs/oauth2-redirect"):
            response.headers["Content-Security-Policy"] = (
                "default-src 'self'; script-src 'self' 'wasm-unsafe-eval'; style-src 'self' 'unsafe-inline'; "
                "img-src 'self' data: blob:; media-src 'self' blob: data:; "
                "worker-src 'self' blob:; object-src 'none'; frame-ancestors 'none'; base-uri 'self'"
            )
        return response

    @app.exception_handler(SympAkinError)
    async def sympakin_exception_handler(request: Request, exc: SympAkinError):
        corr_id = getattr(request.state, "correlation_id", "unknown")
        return JSONResponse(
            status_code=exc.http_status,
            content={"correlation_id": corr_id, "error_code": exc.code, "message": exc.message},
        )

    @app.exception_handler(IllegalDialogueTransitionError)
    async def illegal_dialogue_transition_handler(request: Request, exc: IllegalDialogueTransitionError):
        corr_id = getattr(request.state, "correlation_id", "unknown")
        return JSONResponse(
            status_code=409,
            content={"correlation_id": corr_id, "error_code": "INVALID_DIALOGUE_TRANSITION", "message": str(exc)},
        )

    @app.exception_handler(ConversationValidationError)
    async def conversation_validation_handler(request: Request, exc: ConversationValidationError):
        corr_id = getattr(request.state, "correlation_id", "unknown")
        return JSONResponse(
            status_code=422,
            content={"correlation_id": corr_id, "error_code": "INVALID_CONVERSATION_INPUT", "message": str(exc)},
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception):
        corr_id = getattr(request.state, "correlation_id", "unknown")
        logger.error("corr_id=%s unhandled_error=%s", corr_id, type(exc).__name__)
        return JSONResponse(
            status_code=500,
            content={"correlation_id": corr_id, "error_code": "INTERNAL_SERVER_ERROR", "message": "An unexpected internal server error occurred."},
        )

    app.include_router(v1_router)

    from backend.app.system.capabilities import OperatingMode, build_capability_registry
    from backend.app.config.paths import get_sympakin_root as _get_root
    from companion.pairing import PairingManager, build_companion_router

    def _local_capabilities():
        svc = getattr(app.state, "assessment_service", None)
        vs = None
        if svc is not None and hasattr(svc, "get_voice_status"):
            try:
                vs = svc.get_voice_status()
            except Exception:
                vs = None
        assoc_avail = False
        if svc is not None and hasattr(svc, "kg_retriever"):
            try:
                assoc_avail = bool(getattr(svc.kg_retriever, "available", False))
            except Exception:
                assoc_avail = False
        mode = OperatingMode.LOCAL_FULL if (vs and (vs.get("asr_ready") or vs.get("tts_ready"))) else OperatingMode.LOCAL_CORE
        return build_capability_registry(
            mode=mode,
            root=_get_root(),
            voice_status=vs,
            nlp_worker_ready=bool(settings.nlp_worker_url),
            association_available=assoc_avail,
            offline_capable=True,
        )

    app.state.pairing_manager = PairingManager(engine_version=VERSION)
    app.include_router(build_companion_router(app.state.pairing_manager, _local_capabilities))

    @app.get("/api/v1/system/capabilities", tags=["system"])
    def system_capabilities():
        return _local_capabilities()

    import os
    from pathlib import Path
    from fastapi.responses import FileResponse
    from fastapi.staticfiles import StaticFiles
    from backend.app.config.paths import get_sympakin_root

    dist_env = os.environ.get("SYMPAKIN_FRONTEND_DIST")
    dist_dir = Path(dist_env).resolve() if dist_env else (get_sympakin_root() / "frontend" / "dist")
    if dist_dir.is_dir() and (dist_dir / "index.html").is_file():
        assets_dir = dist_dir / "assets"
        if assets_dir.is_dir():
            app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="frontend-assets")

        @app.get("/{full_path:path}", include_in_schema=False)
        async def serve_frontend_spa(full_path: str):
            norm = (full_path or "").lstrip("/")
            if norm == "api" or norm.startswith("api/") or norm.startswith("health"):
                return JSONResponse(status_code=404, content={"error_code": "NOT_FOUND", "message": "Endpoint not found."})
            if norm:
                candidate = (dist_dir / norm).resolve()
                try:
                    candidate.relative_to(dist_dir.resolve())
                    if candidate.is_file():
                        return FileResponse(str(candidate))
                except ValueError:
                    return JSONResponse(status_code=403, content={"error_code": "FORBIDDEN", "message": "Invalid path."})
            return FileResponse(str(dist_dir / "index.html"))

    return app


app = create_app()
