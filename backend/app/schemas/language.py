"""Strict Pydantic schemas for V7.1 Multilingual Language, Analysis & Preferences Endpoints."""
from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class LanguageAnalyzeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str = Field(..., min_length=1, max_length=2000)
    input_language: Literal["AUTO", "ENGLISH", "HINDI", "MARATHI"] = "AUTO"
    response_language: Literal["auto", "en", "hi", "mr"] = "en"


class LanguageLocalizeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    template_key: str = Field(..., min_length=2, max_length=64)
    response_language: Literal["en", "hi", "mr"] = "en"


class LanguagePreferencesRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    interface_language: Literal["en", "hi", "mr"] | None = None
    input_language: Literal["AUTO", "ENGLISH", "HINDI", "MARATHI"] | None = None
    response_language: Literal["en", "hi", "mr"] | None = None
    preferred_voice: str | None = Field(default=None, max_length=64)
    auto_detect_enabled: bool | None = None
    transliteration_assist: bool | None = None
    bilingual_terms_display: bool | None = None


class LanguageAnalyzeResponse(BaseModel):
    input_language: str
    detected_language: str
    primary_indic: str | None = None
    response_language: str
    script: str
    code_switch_detected: bool
    is_romanized: bool
    lid_confidence: float
    lid_ambiguous: bool
    original_text: str
    normalized_text: str
    normalization_warnings: list[str]
    numeric_expressions: list[dict[str, Any]]
    transliteration: dict[str, Any] | None = None
    translated_interpretation: str | None = None
    interpretation_status: str
    clauses: list[dict[str, Any]]
    dialogue_intent: dict[str, Any]
    proposals: list[dict[str, Any]]
    disagreements: list[dict[str, Any]]
    safety_flags: list[dict[str, Any]]
    evidence_mutated: bool = False
    language_model_version: str
    translation_model_version: str
