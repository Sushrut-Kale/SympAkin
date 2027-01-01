"""Zero-trust loopback pairing protocol between a hosted SympAkin frontend and the Local Engine."""

from __future__ import annotations

import hmac
import os
import secrets
import time
from collections import deque
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlparse

from fastapi import APIRouter, Header, HTTPException, Request
from pydantic import BaseModel, Field

PAIRING_TTL_SECONDS = 120
TOKEN_TTL_SECONDS = 3600
MAX_PAIRING_ATTEMPTS_PER_MIN = 10
DEFAULT_LOCAL_ORIGINS = {
    "http://127.0.0.1:5173",
    "http://localhost:5173",
    "http://127.0.0.1:4173",
    "http://localhost:4173",
    "http://127.0.0.1:8000",
    "http://localhost:8000",
}


def get_allowed_pairing_origins() -> set[str]:
    origins = set(DEFAULT_LOCAL_ORIGINS)
    extra = os.environ.get("SYMPAKIN_ALLOWED_PAIRING_ORIGINS", "")
    for item in extra.split(","):
        o = item.strip().rstrip("/")
        if o and o != "*" and (o.startswith("https://") or o.startswith("http://127.0.0.1") or o.startswith("http://localhost")):
            origins.add(o)
    return origins


def validate_loopback_host(host_header: str | None) -> bool:
    """Prevent DNS rebinding: only accept numeric loopback or literal localhost Host headers."""
    if not host_header:
        return False
    host = host_header.split(":", 1)[0].strip().lower()
    return host in {"127.0.0.1", "localhost", "[::1]", "testserver"}


@dataclass
class PairingChallenge:
    challenge_id: str
    pairing_code: str
    origin: str
    expires_at: float
    used: bool = False
    approved: bool = False


@dataclass
class PairedSession:
    token: str
    origin: str
    client_version: str
    expires_at: float
    revoked: bool = False


class PairingManager:
    def __init__(self, engine_version: str = "9.2.1", auto_approve_code: str | None = None) -> None:
        self.engine_version = engine_version
        self._challenges: dict[str, PairingChallenge] = {}
        self._tokens: dict[str, PairedSession] = {}
        self._attempts: dict[str, deque[float]] = {}
        self._auto_approve_code = auto_approve_code  # Only set explicitly in automated unit tests or local console opt-in

    def _check_origin(self, origin: str | None) -> str:
        if not origin:
            raise HTTPException(status_code=403, detail={"error_code": "ORIGIN_REQUIRED", "message": "Origin header required for pairing."})
        clean = origin.strip().rstrip("/")
        if clean not in get_allowed_pairing_origins():
            raise HTTPException(status_code=403, detail={"error_code": "ORIGIN_NOT_ALLOWED", "message": "Website origin is not allowlisted by the Local Companion."})
        return clean

    def _check_rate(self, origin: str) -> None:
        now = time.monotonic()
        dq = self._attempts.setdefault(origin, deque())
        while dq and now - dq[0] > 60.0:
            dq.popleft()
        if len(dq) >= MAX_PAIRING_ATTEMPTS_PER_MIN:
            raise HTTPException(status_code=429, detail={"error_code": "PAIRING_RATE_LIMITED", "message": "Too many pairing attempts; wait 60 seconds."})
        dq.append(now)

    def start_pairing(self, origin: str | None) -> dict[str, Any]:
        clean = self._check_origin(origin)
        self._check_rate(clean)
        self._purge()
        cid = f"pair_{secrets.token_hex(8)}"
        # 8-character uppercase human-readable code (zero ambiguous characters)
        code = "".join(secrets.choice("ABCDEFGHJKLMNPQRSTUVWXYZ23456789") for _ in range(8))
        ch = PairingChallenge(
            challenge_id=cid,
            pairing_code=code,
            origin=clean,
            expires_at=time.time() + PAIRING_TTL_SECONDS,
            approved=False,
        )
        self._challenges[cid] = ch
        # Print locally to the companion console for explicit human confirmation (never returned over HTTP!)
        print(f"[SympAkin Companion] Pairing request from {clean} -> local approval code: {code} (expires in {PAIRING_TTL_SECONDS}s)", flush=True)
        return {
            "challenge_id": cid,
            "expires_in_seconds": PAIRING_TTL_SECONDS,
            "origin": clean,
            "engine_version": self.engine_version,
            "requires_local_code": True,
        }

    def get_pending_code_for_local_ui(self, challenge_id: str) -> str | None:
        ch = self._challenges.get(challenge_id)
        if not ch or ch.used or time.time() >= ch.expires_at:
            return None
        return ch.pairing_code

    def complete_pairing(
        self,
        *,
        origin: str | None,
        challenge_id: str,
        pairing_code: str,
        client_version: str,
    ) -> dict[str, Any]:
        clean = self._check_origin(origin)
        self._check_rate(clean)
        self._purge()
        ch = self._challenges.get(challenge_id)
        if not ch:
            raise HTTPException(status_code=404, detail={"error_code": "PAIRING_NOT_FOUND", "message": "Pairing challenge missing or expired."})
        if ch.used:
            raise HTTPException(status_code=409, detail={"error_code": "PAIRING_REPLAYED", "message": "Pairing challenge has already been consumed."})
        if time.time() >= ch.expires_at:
            ch.used = True
            raise HTTPException(status_code=410, detail={"error_code": "PAIRING_EXPIRED", "message": "Pairing challenge expired."})
        if not hmac.compare_digest(ch.origin, clean):
            raise HTTPException(status_code=403, detail={"error_code": "ORIGIN_MISMATCH", "message": "Origin does not match the pairing challenge."})
        if not hmac.compare_digest(ch.pairing_code, pairing_code.strip().upper()):
            raise HTTPException(status_code=403, detail={"error_code": "PAIRING_CODE_INVALID", "message": "Incorrect local pairing approval code."})
        if client_version.split(".")[0] != self.engine_version.split(".")[0]:
            ch.used = True
            raise HTTPException(status_code=409, detail={"error_code": "VERSION_MISMATCH", "message": f"Client major version {client_version} incompatible with engine {self.engine_version}."})

        ch.used = True
        ch.approved = True
        tok = f"spc_{secrets.token_urlsafe(32)}"
        expires = time.time() + TOKEN_TTL_SECONDS
        self._tokens[tok] = PairedSession(token=tok, origin=clean, client_version=client_version, expires_at=expires)
        return {
            "paired": True,
            "companion_token": tok,
            "origin": clean,
            "engine_version": self.engine_version,
            "expires_at": expires,
            "scopes": ["consultation", "capabilities", "anatomy", "voice"],
        }

    def validate_token(self, token: str | None, origin: str | None) -> PairedSession:
        self._purge()
        if not token:
            raise HTTPException(status_code=401, detail={"error_code": "COMPANION_UNAUTHORIZED", "message": "Pairing token required."})
        sess = self._tokens.get(token)
        if not sess or sess.revoked:
            raise HTTPException(status_code=401, detail={"error_code": "COMPANION_TOKEN_REVOKED", "message": "Pairing token invalid or revoked."})
        if time.time() >= sess.expires_at:
            sess.revoked = True
            raise HTTPException(status_code=401, detail={"error_code": "COMPANION_TOKEN_EXPIRED", "message": "Pairing token expired; pair again."})
        if origin and not hmac.compare_digest(sess.origin, origin.strip().rstrip("/")):
            raise HTTPException(status_code=403, detail={"error_code": "ORIGIN_MISMATCH", "message": "Token not valid for this origin."})
        return sess

    def revoke_token(self, token: str | None) -> bool:
        if token and token in self._tokens:
            self._tokens[token].revoked = True
            return True
        return False

    def _purge(self) -> None:
        now = time.time()
        for cid in [k for k, v in self._challenges.items() if now >= v.expires_at]:
            self._challenges.pop(cid, None)
        for tk in [k for k, v in self._tokens.items() if v.revoked or now >= v.expires_at]:
            self._tokens.pop(tk, None)


class PairingStartBody(BaseModel):
    client_version: str = Field(default="9.2.1", max_length=32)


class PairingCompleteBody(BaseModel):
    challenge_id: str = Field(..., max_length=64)
    pairing_code: str = Field(..., min_length=4, max_length=32)
    client_version: str = Field(default="9.2.1", max_length=32)


def build_companion_router(pairing_manager: PairingManager, capability_provider: Any) -> APIRouter:
    router = APIRouter(prefix="/api/v1/companion", tags=["companion"])

    def check_host(request: Request) -> None:
        if not validate_loopback_host(request.headers.get("host")):
            raise HTTPException(status_code=403, detail={"error_code": "HOST_REJECTED", "message": "Non-loopback Host header rejected."})

    @router.get("/health")
    def companion_health(request: Request) -> dict[str, Any]:
        check_host(request)
        return {"status": "ready", "loopback_only": True, "engine_version": pairing_manager.engine_version}

    @router.get("/version")
    def companion_version(request: Request) -> dict[str, Any]:
        check_host(request)
        return {"engine_version": pairing_manager.engine_version, "protocol_version": "1.0"}

    @router.get("/status")
    def companion_status(request: Request, x_companion_token: str | None = Header(default=None)) -> dict[str, Any]:
        check_host(request)
        # Unauthenticated status exposes minimal discovery info only
        if not x_companion_token:
            return {"running": True, "paired": False, "engine_version": pairing_manager.engine_version, "pairing_required": True}
        sess = pairing_manager.validate_token(x_companion_token, request.headers.get("origin"))
        return {"running": True, "paired": True, "origin": sess.origin, "engine_version": pairing_manager.engine_version, "expires_at": sess.expires_at}

    @router.get("/capabilities")
    def companion_capabilities(request: Request, x_companion_token: str | None = Header(default=None)) -> dict[str, Any]:
        check_host(request)
        origin = request.headers.get("origin")
        # Same-origin local requests have no Origin or loopback Origin; cross-origin requires pairing token
        parsed_origin = urlparse(origin).hostname if origin else None
        if origin and parsed_origin not in ("127.0.0.1", "localhost"):
            pairing_manager.validate_token(x_companion_token, origin)
        return capability_provider()

    @router.post("/pairing/start")
    def companion_pairing_start(request: Request, body: PairingStartBody) -> dict[str, Any]:
        check_host(request)
        return pairing_manager.start_pairing(request.headers.get("origin"))

    @router.post("/pairing/complete")
    def companion_pairing_complete(request: Request, body: PairingCompleteBody) -> dict[str, Any]:
        check_host(request)
        return pairing_manager.complete_pairing(
            origin=request.headers.get("origin"),
            challenge_id=body.challenge_id,
            pairing_code=body.pairing_code,
            client_version=body.client_version,
        )

    @router.post("/disconnect")
    def companion_disconnect(request: Request, x_companion_token: str | None = Header(default=None)) -> dict[str, Any]:
        check_host(request)
        revoked = pairing_manager.revoke_token(x_companion_token)
        return {"disconnected": True, "token_revoked": revoked}

    return router
