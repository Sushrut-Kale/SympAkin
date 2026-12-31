"""Stage 20 & 21: Structured Answer Understanding & Bounded Turn Context Resolution."""

from __future__ import annotations

import re
from typing import Any

from nlp.core.schemas import AnswerParseResult

YES_RE = re.compile(r"^\s*(?:yes|yeah|yep|yup|i do|i have|affirmative|definitely|correct)\b", re.IGNORECASE)
NO_RE = re.compile(r"^\s*(?:no|nope|nah|i don't(?!\s+know)|i do not(?!\s+know)|i haven't|negative)\b", re.IGNORECASE)
SKIP_RE = re.compile(r"\b(?:rather not answer|prefer not to say|skip|pass|no comment|decline)\b", re.IGNORECASE)
AMBIGUOUS_BINARY_RE = re.compile(r"\b(?:not really|sometimes|occasionally|depends|sort of|kind of|a little bit)\b", re.IGNORECASE)
UNKNOWN_RE = re.compile(r"\b(?:i don't know|don't know|do not know|not sure|unsure|i cannot tell|uncertain)\b", re.IGNORECASE)
CORRECTION_RE = re.compile(r"\b(?:actually|wait|sorry|i meant|correct that|no longer|correction)\b", re.IGNORECASE)

NUM_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10}


def parse_structured_answer(
    user_text: str,
    active_question: dict[str, Any] | None = None,
    additional_symptom_count: int = 0,
) -> AnswerParseResult:
    """Parse patient response strictly preserving skipped/ambiguous/correction/DDXPlus possible_values."""
    tl = user_text.strip().lower()
    if not tl:
        return AnswerParseResult(parsed_type="UNKNOWN", presence_status="UNKNOWN", notes="Empty response.")

    # 1. Explicit skip / decline MUST NEVER become ABSENT
    if SKIP_RE.search(tl):
        return AnswerParseResult(
            parsed_type="SKIPPED",
            presence_status="UNKNOWN",
            notes="Patient declined to answer; mapped to UNKNOWN (never ABSENT).",
        )

    # 2. Ambiguous hedging / "I don't know" / "not really" / "sometimes"
    if UNKNOWN_RE.search(tl) and not YES_RE.search(tl) and not NO_RE.search(tl):
        return AnswerParseResult(
            parsed_type="UNKNOWN",
            presence_status="UNKNOWN",
            is_ambiguous=True,
            notes="Uncertain / unknown answer.",
        )

    if AMBIGUOUS_BINARY_RE.search(tl):
        return AnswerParseResult(
            parsed_type="AMBIGUOUS_BINARY",
            presence_status="UNCERTAIN",
            is_ambiguous=True,
            clarification_prompt=f"Could you clarify '{user_text.strip()}' with a clearer Yes, No, or Not sure?",
            additional_observations_present=additional_symptom_count > 0,
        )

    # 3. Correction cue ("Actually, I don't have a fever" OR "Actually, I do have a fever")
    is_corr = bool(CORRECTION_RE.search(tl))
    if is_corr and re.search(r"\b(?:don't|do not|no|not|never|no longer)\b", tl):
        return AnswerParseResult(
            parsed_type="CORRECTION",
            presence_status="ABSENT",
            is_correction=True,
            additional_observations_present=additional_symptom_count > 0,
            notes="Patient corrected prior statement to ABSENT.",
        )
    if is_corr and re.search(r"\b(?:i do|i have|yes|yeah|present|definitely)\b", tl):
        return AnswerParseResult(
            parsed_type="CORRECTION",
            presence_status="PRESENT",
            is_correction=True,
            additional_observations_present=additional_symptom_count > 0,
            notes="Patient corrected prior statement to PRESENT.",
        )

    # 4. Active categorical / multi-choice schema matching against DDXPlus possible_values
    if active_question and active_question.get("data_type") in ("C", "M"):
        poss = [str(v) for v in (active_question.get("possible_values") or [])]
        val_meaning = active_question.get("value_meaning") or {}
        matched_code = None
        for code in poss:
            if code.lower() == tl or re.search(rf"\b{re.escape(code.lower())}\b", tl):
                matched_code = code
                break
            mtxt = (val_meaning.get(code, {}) or {}).get("en", "")
            if mtxt and mtxt.lower() in tl:
                matched_code = code
                break
        if matched_code is not None:
            return AnswerParseResult(
                parsed_type="CATEGORICAL" if active_question["data_type"] == "C" else "MULTI_CHOICE",
                presence_status="PRESENT",
                value=matched_code,
                is_correction=is_corr,
                additional_observations_present=additional_symptom_count > 0,
            )

    # 5. Numerical / measurement answer ("Three days", "102 degrees", "Seven out of ten")
    m_scale = re.search(r"\b(\d{1,2}|one|two|three|four|five|six|seven|eight|nine|ten)\s+(?:out\s+of|/)\s*10\b", tl)
    m_dur = re.search(r"\b(\d+|one|two|three|four|five|six|seven|eight|nine|ten)\s+(minutes?|hours?|days?|weeks?|months?|years?)\b", tl)
    m_deg = re.search(r"\b(\d{2,3}(?:\.\d+)?)\s*(?:°\s*[fc]?|degrees?\s*[fc]?)\b", tl)
    if m_scale or m_dur or m_deg:
        norm_u: dict[str, Any] = {}
        if m_scale:
            raw_n = m_scale.group(1)
            norm_u = {"scale_0_to_10": float(NUM_WORDS.get(raw_n, raw_n))}
        elif m_dur:
            raw_n = m_dur.group(1)
            norm_u = {"duration_value": float(NUM_WORDS.get(raw_n, raw_n)), "duration_unit": m_dur.group(2).rstrip("s")}
        elif m_deg:
            norm_u = {"temperature_value": float(m_deg.group(1)), "unit": "degrees"}
        return AnswerParseResult(
            parsed_type="NUMERICAL",
            presence_status="PRESENT",
            value=norm_u.get("scale_0_to_10") or norm_u.get("duration_value") or norm_u.get("temperature_value"),
            normalized_units=norm_u,
            is_correction=is_corr,
            additional_observations_present=additional_symptom_count > 0,
        )

    # 6. Binary Yes / No (including compound answers "Yes, and I also feel dizzy" / "No, but my throat hurts")
    if YES_RE.search(tl):
        return AnswerParseResult(
            parsed_type="MULTIPLE" if additional_symptom_count > 0 else "BINARY",
            presence_status="PRESENT",
            is_correction=is_corr,
            additional_observations_present=additional_symptom_count > 0,
        )
    if NO_RE.search(tl):
        return AnswerParseResult(
            parsed_type="MULTIPLE" if additional_symptom_count > 0 else "BINARY",
            presence_status="ABSENT",
            is_correction=is_corr,
            additional_observations_present=additional_symptom_count > 0,
        )

    return AnswerParseResult(
        parsed_type="FREE_TEXT_OBSERVATIONS" if additional_symptom_count > 0 else "UNKNOWN",
        presence_status="UNKNOWN",
        is_correction=is_corr,
        additional_observations_present=additional_symptom_count > 0,
    )
