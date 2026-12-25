"""Typed Exceptions for SympAkin V4.1 Conversational Dialogue Engine."""

from __future__ import annotations


class ConversationError(RuntimeError):
    """Base error for conversational dialogue management."""


class IllegalDialogueTransitionError(ConversationError):
    """Raised when an invalid state machine transition is attempted."""

    def __init__(self, from_state: str, to_state: str, reason: str = "") -> None:
        self.from_state = from_state
        self.to_state = to_state
        super().__init__(f"Illegal dialogue transition: {from_state} -> {to_state}" + (f" ({reason})" if reason else ""))


class ConversationValidationError(ValueError):
    """Raised on malformed conversational inputs, confirmation bypass attempts, or schema violations."""


class ConversationSessionNotFoundError(ConversationError):
    """Raised when a conversation session cannot be located or loaded."""


class SafetyEscalationBlockedError(ConversationError):
    """Raised if a patient attempt tries to suppress an active safety escalation."""
