"""Stage 9 & 11 Reusable Local Text Cleaning, Language Detection & Privacy PII Redaction Module."""

from __future__ import annotations

import hashlib
import html
import re
import unicodedata
from dataclasses import dataclass
from typing import Any

# Compile deterministic regex patterns preserving numbers, units, and clinical negation
HTML_TAG_RE = re.compile(r"<[^>]+>")
MULTI_SPACE_RE = re.compile(r"[ \t\r\f\v]+")
MULTI_NL_RE = re.compile(r"\n{3,}")

PII_PATTERNS: tuple[tuple[str, str, re.Pattern[str]], ...] = (
    ("EMAIL", "[EMAIL]", re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")),
    ("PHONE", "[PHONE]", re.compile(r"(?<!\d)(?:\+?\d{1,3}[-.\s]?)?\(?\d{3}\)?[-.\s]\d{3}[-.\s]\d{4}(?!\d)")),
    ("SSN_OR_GOV_ID", "[GOV_ID]", re.compile(r"\b\d{3}-\d{2}-\d{4}\b")),
    ("MRN", "[MRN]", re.compile(r"\b(?:MRN|Medical Record(?:\s+Number)?|Patient ID)\s*[:#]?\s*[A-Za-z0-9-]{5,15}\b", re.IGNORECASE)),
    ("URL", "[URL]", re.compile(r"https?://[^\s<>'\"]+", re.IGNORECASE)),
    ("STREET_ADDRESS", "[ADDRESS]", re.compile(r"\b\d{1,5}\s+[A-Z][a-z]+(?:\s+[A-Z][a-z]+){0,2}\s+(?:Street|St|Avenue|Ave|Road|Rd|Boulevard|Blvd|Lane|Ln|Drive|Dr)\.?\b")),
    ("PERSON_NAME_CUE", "[PERSON_NAME]", re.compile(r"\b(?:my name is|i am|call me|patient name[:\s]+|dr\.|mr\.|mrs\.|ms\.)\s+([A-Z][a-z]{1,20}(?:\s+[A-Z][a-z]{1,20})?)", re.IGNORECASE)),
)

CJK_RE = re.compile(r"[\u4e00-\u9fff]")
DEVANAGARI_RE = re.compile(r"[\u0900-\u097f]")
BENGALI_RE = re.compile(r"[\u0980-\u09ff]")
LATIN_RE = re.compile(r"[A-Za-z]")


@dataclass(frozen=True)
class CleanTextResult:
    cleaned_text: str
    redacted_text: str
    text_sha256: str
    language: str
    pii_findings: dict[str, int]
    pii_detected: bool
    is_valid: bool
    rejection_reason: str | None


def clean_clinical_text(raw: str | None) -> str:
    """Apply Unicode NFC, HTML entity decoding, tag stripping, and whitespace normalization without erasing clinical meaning."""
    if not raw or not isinstance(raw, str):
        return ""
    txt = unicodedata.normalize("NFC", raw)
    txt = html.unescape(txt)
    txt = HTML_TAG_RE.sub(" ", txt)
    # Normalize curly apostrophes/quotes to ASCII for reliable negation contractions (don't, didn't, can't)
    txt = txt.replace("\u2019", "'").replace("\u2018", "'").replace("\u201c", '"').replace("\u201d", '"')
    txt = MULTI_SPACE_RE.sub(" ", txt)
    txt = MULTI_NL_RE.sub("\n\n", txt)
    return txt.strip()


def detect_language(text: str, declared_hint: str | None = None) -> str:
    """Deterministic Unicode script + ratio language identifier (zero external APIs)."""
    if not text or not text.strip():
        return "unknown"
    n_cjk = len(CJK_RE.findall(text))
    n_dev = len(DEVANAGARI_RE.findall(text))
    n_ben = len(BENGALI_RE.findall(text))
    n_lat = len(LATIN_RE.findall(text))
    total_alpha = n_cjk + n_dev + n_ben + n_lat
    if total_alpha == 0:
        return (declared_hint or "unknown").lower()

    if n_cjk / total_alpha >= 0.35 and n_lat / total_alpha >= 0.25:
        return "mixed"
    if n_cjk / total_alpha >= 0.35:
        return "zh"
    if n_ben / total_alpha >= 0.35:
        return "bn"
    if n_dev / total_alpha >= 0.35:
        hint = (declared_hint or "").lower()
        return "mr" if hint in ("mr", "marathi") else "hi"
    if n_lat / total_alpha >= 0.60:
        return "en"
    return "mixed"


def scan_and_redact_pii(text: str) -> tuple[str, dict[str, int]]:
    """Detect and conservatively mask direct personal identifiers while keeping symptoms/numbers/units intact."""
    redacted = text
    findings: dict[str, int] = {}
    for pii_type, repl, pat in PII_PATTERNS:
        if pii_type == "PERSON_NAME_CUE":
            matches = pat.findall(redacted)
            if matches:
                findings[pii_type] = len(matches)
                redacted = pat.sub(lambda m: m.group(0).replace(m.group(1), repl), redacted)
        else:
            matches = pat.findall(redacted)
            if matches:
                findings[pii_type] = len(matches)
                redacted = pat.sub(repl, redacted)
    return redacted, findings


def process_text_record(raw: str | None, declared_language: str | None = None) -> CleanTextResult:
    cleaned = clean_clinical_text(raw)
    if len(cleaned) < 2:
        return CleanTextResult(
            cleaned_text=cleaned,
            redacted_text=cleaned,
            text_sha256="",
            language="unknown",
            pii_findings={},
            pii_detected=False,
            is_valid=False,
            rejection_reason="EMPTY_OR_TOO_SHORT",
        )
    if "\ufffd" in cleaned and cleaned.count("\ufffd") > max(3, len(cleaned) // 10):
        return CleanTextResult(
            cleaned_text=cleaned,
            redacted_text=cleaned,
            text_sha256="",
            language="unknown",
            pii_findings={},
            pii_detected=False,
            is_valid=False,
            rejection_reason="CORRUPTED_ENCODING",
        )
    lang = detect_language(cleaned, declared_hint=declared_language)
    redacted, pii = scan_and_redact_pii(cleaned)
    digest = hashlib.sha256(redacted.lower().encode("utf-8")).hexdigest()
    return CleanTextResult(
        cleaned_text=cleaned,
        redacted_text=redacted,
        text_sha256=digest,
        language=lang,
        pii_findings=pii,
        pii_detected=bool(pii),
        is_valid=True,
        rejection_reason=None,
    )
