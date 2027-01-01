"""Stage 18 & 19: Clinical Attribute & Clause-Scoped Entity-Attribute Relation Extractor."""

from __future__ import annotations

import re
from typing import Any

NUMBER_WORDS: dict[str, int] = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
    "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "fourteen": 14,
    "twenty": 20, "thirty": 30, "a": 1, "an": 1,
}

DURATION_RE = re.compile(
    r"\b(?:for\s+(?:the\s+past\s+)?(\d+|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)\s+(minutes?|hours?|days?|weeks?|months?|years?)|"
    r"(\d+|one|two|three|four|five|six|seven|eight|nine|ten)\s+(minutes?|hours?|days?|weeks?|months?|years?)\s+ago)\b",
    re.IGNORECASE,
)
ONSET_RE = re.compile(r"\b(since\s+(?:yesterday|last\s+(?:night|week|month|year)|this\s+morning|\d{4})|suddenly|sudden|gradually|gradual|abrupt)\b", re.IGNORECASE)
SEVERITY_RE = re.compile(r"\b(mild|moderate|severe|crushing|excruciating|sharp|dull|throbbing|(\d{1,2})\s*(?:out\s+of|/)\s*10)\b", re.IGNORECASE)
FREQ_RE = re.compile(r"\b(twice\s+(?:a\s+day|daily)|once\s+(?:a\s+day|daily)|three\s+times\s+a\s+day|sometimes|occasionally|intermittent|constant|every\s+(?:day|night|morning|hour))\b", re.IGNORECASE)
LATERALITY_RE = re.compile(r"\b(left-sided|right-sided|bilateral|both sides|left|right)\b", re.IGNORECASE)
ANAT_LOC_RE = re.compile(r"\b(shoulder|chest|stomach|abdomen|belly|head|throat|ear|eye|knee|back|neck|arm|leg)\b", re.IGNORECASE)
TRIGGER_RE = re.compile(r"\b(when\s+i\s+move|when\s+breathing(?:\s+deeply)?|with\s+exertion|after\s+eating|at\s+night)\b", re.IGNORECASE)
RELIEF_RE = re.compile(r"\b(better\s+with\s+rest|relieved\s+by\s+[a-z\s]{3,20}|improves\s+with\s+[a-z\s]{3,20})\b", re.IGNORECASE)
MEAS_RE = re.compile(r"\b(\d{2,3}(?:\.\d+)?)\s*(°\s*[FC]|degrees?\s*[FC]?|°?[FC]\b|mmHg|bpm|%|kg|lbs?|mg/dL)\b", re.IGNORECASE)

CLAUSE_SPLIT_RE = re.compile(r"[.;!?]|\b(?:and|but|however|while)\b", re.IGNORECASE)


def _norm_num(tok: str) -> float | None:
    tl = tok.strip().lower()
    if tl in NUMBER_WORDS:
        return float(NUMBER_WORDS[tl])
    try:
        return float(tl)
    except ValueError:
        return None


def _norm_unit(u: str) -> str:
    ul = u.strip().lower().rstrip("s")
    if "min" in ul:
        return "minute"
    if "hour" in ul:
        return "hour"
    if "day" in ul:
        return "day"
    if "week" in ul:
        return "week"
    if "month" in ul:
        return "month"
    if "year" in ul:
        return "year"
    return ul


def _clause_id(text: str, pos: int) -> int:
    return len(CLAUSE_SPLIT_RE.findall(text[:pos]))


def attach_clinical_attributes(
    norm_text: str,
    entities: list[Any],  # list[ExtractedObservation]
) -> None:
    """Extract clinical attributes and attach ONLY to matching same-clause entities cleanly."""
    ent_clauses = [_clause_id(norm_text, e.start) for e in entities]

    def _find_target(attr_pos: int, allowed_types: tuple[str, ...] = ("SYMPTOM", "CLINICAL_SIGN", "DISEASE", "CLINICAL_MEASUREMENT")):
        ac = _clause_id(norm_text, attr_pos)
        best_e = None
        best_dist = 10**9
        for e, ec in zip(entities, ent_clauses):
            if e.entity_type not in allowed_types:
                continue
            d = 0 if e.start <= attr_pos <= e.end else min(abs(attr_pos - e.end), abs(e.start - attr_pos))
            if ec != ac:
                d += 500  # hard penalty across clause / "and" / "but" boundary!
            if d < best_dist:
                best_dist = d
                best_e = e
        return best_e if best_dist <= 160 else None

    for m in DURATION_RE.finditer(norm_text):
        tgt = _find_target(m.start())
        if tgt is not None:
            num_raw = m.group(1) or m.group(3)
            unit_raw = m.group(2) or m.group(4)
            tgt.attributes["duration"] = {
                "value": _norm_num(num_raw) if num_raw else None,
                "unit": _norm_unit(unit_raw) if unit_raw else None,
                "text": m.group(0),
            }

    for m in ONSET_RE.finditer(norm_text):
        tgt = _find_target(m.start())
        if tgt is not None:
            tgt.attributes["onset"] = m.group(0)

    for m in SEVERITY_RE.finditer(norm_text):
        tgt = _find_target(m.start())
        if tgt is not None:
            # Respect severity-uncertainty guard from context resolver
            if tgt.context_cues.get("severity_uncertainty_only"):
                tgt.attributes["severity_uncertain"] = m.group(0).lower()
            else:
                tgt.attributes["severity"] = m.group(0).lower()

    for m in FREQ_RE.finditer(norm_text):
        tgt = _find_target(m.start())
        if tgt is not None:
            tgt.attributes["frequency"] = m.group(0).lower()

    for m in LATERALITY_RE.finditer(norm_text):
        if re.search(r"\bnot\s+(?:the\s+)?$", norm_text[:m.start()], re.IGNORECASE):
            continue
        tgt = _find_target(m.start(), ("SYMPTOM", "CLINICAL_SIGN", "ANATOMY"))
        if tgt is not None:
            tgt.attributes["laterality"] = "left" if "left" in m.group(0).lower() else ("right" if "right" in m.group(0).lower() else "bilateral")

    for m in ANAT_LOC_RE.finditer(norm_text):
        tgt = _find_target(m.start(), ("SYMPTOM", "CLINICAL_SIGN"))
        if tgt is not None:
            tgt.attributes["location"] = m.group(0).lower()

    for m in TRIGGER_RE.finditer(norm_text):
        tgt = _find_target(m.start())
        if tgt is not None:
            tgt.attributes["trigger_or_aggravating"] = m.group(0).lower()

    for m in RELIEF_RE.finditer(norm_text):
        tgt = _find_target(m.start())
        if tgt is not None:
            tgt.attributes["relieving_factor"] = m.group(0).lower()

    for m in MEAS_RE.finditer(norm_text):
        tgt = _find_target(m.start(), ("CLINICAL_MEASUREMENT", "SYMPTOM", "CLINICAL_SIGN"))
        raw_u = m.group(2).strip()
        norm_u = "degF" if "f" in raw_u.lower() else ("degC" if "c" in raw_u.lower() else raw_u)
        val_f = float(m.group(1))
        meas_obj = {"value": val_f, "unit": norm_u, "original_unit": raw_u}
        if tgt is not None:
            tgt.attributes["measurement"] = meas_obj


def extract_clause_attributes(text: str) -> dict[str, Any]:
    """Extract normalized clinical attributes from an utterance/clause using existing regex extractors."""
    attrs: dict[str, Any] = {}
    if m := DURATION_RE.search(text):
        num_raw = m.group(1) or m.group(3)
        unit_raw = m.group(2) or m.group(4)
        attrs["duration"] = {
            "value": _norm_num(num_raw) if num_raw else None,
            "unit": _norm_unit(unit_raw) if unit_raw else None,
            "text": m.group(0),
        }
    if m := ONSET_RE.search(text):
        attrs["onset"] = m.group(0)
    if m := SEVERITY_RE.search(text):
        attrs["severity"] = m.group(0).lower()
    if m := FREQ_RE.search(text):
        attrs["frequency"] = m.group(0).lower()
    if m := LATERALITY_RE.search(text):
        attrs["laterality"] = "left" if "left" in m.group(0).lower() else ("right" if "right" in m.group(0).lower() else "bilateral")
    if m := ANAT_LOC_RE.search(text):
        attrs["body_location"] = m.group(0).lower()
    if m := MEAS_RE.search(text):
        raw_u = m.group(2).strip()
        norm_u = "degF" if "f" in raw_u.lower() else ("degC" if "c" in raw_u.lower() else raw_u)
        attrs["measurement"] = {"value": float(m.group(1)), "unit": norm_u, "original_unit": raw_u}
    return attrs
