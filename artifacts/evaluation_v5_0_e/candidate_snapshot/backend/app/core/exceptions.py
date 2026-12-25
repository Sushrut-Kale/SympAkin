"""Structured exception hierarchy preventing silent failures."""

from __future__ import annotations


class SympAkinError(Exception):
    def __init__(self, code: str, message: str, http_status: int = 400) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.http_status = http_status


class SessionNotFoundError(SympAkinError):
    def __init__(self, session_id: str) -> None:
        super().__init__("SESSION_NOT_FOUND", f"Assessment session '{session_id}' was not found.", 404)


class SessionOwnershipError(SympAkinError):
    def __init__(self) -> None:
        super().__init__("FORBIDDEN_SESSION_ACCESS", "Invalid or missing session ownership token.", 403)


class SessionExpiredError(SympAkinError):
    def __init__(self, session_id: str) -> None:
        super().__init__("SESSION_EXPIRED", f"Assessment session '{session_id}' has expired.", 410)


class InvalidStateTransitionError(SympAkinError):
    def __init__(self, current_state: str, target_state: str) -> None:
        super().__init__(
            "INVALID_STATE_TRANSITION",
            f"Cannot transition assessment session from '{current_state}' to '{target_state}'.",
            409,
        )


class OptimisticConcurrencyError(SympAkinError):
    def __init__(self, expected_rev: int) -> None:
        super().__init__(
            "CONCURRENT_MODIFICATION",
            f"Concurrent update conflict on session (expected revision={expected_rev}).",
            409,
        )


class ValidationInputError(SympAkinError):
    def __init__(self, message: str) -> None:
        super().__init__("INVALID_INPUT", message, 422)


class ModelArtifactError(SympAkinError):
    def __init__(self, message: str) -> None:
        super().__init__("MODEL_UNAVAILABLE", message, 503)


class SafetySubsystemUnavailableError(SympAkinError):
    def __init__(self, message: str) -> None:
        super().__init__("SAFETY_SUBSYSTEM_UNAVAILABLE", message, 503)


class RateLimitExceededError(SympAkinError):
    def __init__(self) -> None:
        super().__init__("RATE_LIMIT_EXCEEDED", "Too many requests; rate limit exceeded.", 429)


class AdminAuthError(SympAkinError):
    def __init__(self) -> None:
        super().__init__("ADMIN_AUTH_REQUIRED", "Valid X-Admin-Key header required for protected administrative endpoint.", 403)


class IdempotencyConflictError(SympAkinError):
    def __init__(self, key: str) -> None:
        super().__init__(
            "IDEMPOTENCY_CONFLICT",
            f"Idempotency key '{key}' was reused with a conflicting request payload.",
            409,
        )


class RepositoryUnavailableError(SympAkinError):
    def __init__(self, message: str) -> None:
        super().__init__("REPOSITORY_UNAVAILABLE", message, 503)
