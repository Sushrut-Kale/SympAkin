"""Typed Exceptions for SympAkin V4.0-B Offline Rule-Based Medical NLP Engine."""

from __future__ import annotations


class NLPEngineError(RuntimeError):
    """Base error for offline NLP processing failures (sanitized, zero internal stack traces)."""

    def __init__(self, code: str, message: str) -> None:
        self.code = code
        self.message = message
        super().__init__(message)


class InvalidInputTextError(NLPEngineError):
    def __init__(self, message: str = "Input text is empty, non-string, or exceeds maximum length limit.") -> None:
        super().__init__("NLP_INVALID_INPUT", message)


class TerminologyIndexUnavailableError(NLPEngineError):
    def __init__(self, message: str = "Required local terminology index is missing or corrupted.") -> None:
        super().__init__("NLP_INDEX_UNAVAILABLE", message)


class ConfigurationError(NLPEngineError):
    def __init__(self, message: str = "Invalid NLP engine configuration.") -> None:
        super().__init__("NLP_CONFIG_ERROR", message)


class SchemaValidationError(NLPEngineError):
    def __init__(self, message: str = "Extracted NLP observation failed canonical contract validation.") -> None:
        super().__init__("NLP_SCHEMA_ERROR", message)
