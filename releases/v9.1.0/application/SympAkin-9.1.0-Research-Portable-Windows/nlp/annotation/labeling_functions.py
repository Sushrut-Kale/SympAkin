"""Stage 10: Versioned Local Deterministic Labeling Functions (Zero External APIs)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

LF_VERSION = "1.0.0"

# Context indicator cue patterns
DIRECT_NEG_RE = re.compile(r"\b(no|not|denies|denied|without|never|negative for|absence of|free of|rule out|neither|nor|haven't had|hasn't had|don't have|doesn't have|didn't have)\b", re.IGNORECASE)
DOUBLE_NEG_RE = re.compile(r"\b(not without|cannot rule out|can't say i don't|not uncommon|never without)\b", re.IGNORECASE)
HISTORICAL_RESOLVED_RE = re.compile(r"\b(last year|years? ago|months? ago|used to|in the past|previously|formerly|resolved|gone now|subsided|went away|history of|childhood)\b", re.IGNORECASE)
UNCERTAINTY_RE = re.compile(r"\b(might|maybe|possibly|perhaps|not sure|unsure|uncertain|suspect|could be|probably|wondering if|kind of|sort of|i think)\b", re.IGNORECASE)
HYPOTHETICAL_RE = re.compile(r"\b(if i develop|if i get|what if|in case|should i ever|would i)\b", re.IGNORECASE)
FAMILY_RE = re.compile(r"\b(my mother|my father|my mom|my dad|mother|father|sister|brother|grandmother|grandfather|parent|family history|aunt|uncle|son|daughter)\b", re.IGNORECASE)
OTHER_PERSON_RE = re.compile(r"\b(my wife|my husband|my spouse|my friend|a friend|coworker|someone else)\b", re.IGNORECASE)

# Clause breakers limit negation forward scope cleanly ("no fever, but I have chills")
CLAUSE_BOUNDARY_RE = re.compile(r"[.;!?]|\b(but|however|except|although|though|yet)\b", re.IGNORECASE)

# Clinical attribute extraction regexes (with exact character offsets)
DURATION_RE = re.compile(r"\b(?:for\s+(?:the\s+past\s+)?\d+\s+(?:minutes?|hours?|days?|weeks?|months?|years?)|since\s+(?:yesterday|last\s+(?:night|week|month|year)|this\s+morning|\d{4})|\d+\s+(?:minutes?|hours?|days?|weeks?|months?|years?)\s+ago)\b", re.IGNORECASE)
SEVERITY_RE = re.compile(r"\b(mild|moderate|severe|crushing|excruciating|unbearable|sharp|dull|throbbing|\d{1,2}\s*/\s*10)\b", re.IGNORECASE)
FREQUENCY_RE = re.compile(r"\b(intermittent|constant|continuous|occasionally|rarely|frequently|every\s+(?:day|night|morning|hour)|twice\s+(?:a\s+day|daily))\b", re.IGNORECASE)
ONSET_RE = re.compile(r"\b(suddenly|sudden|gradually|gradual|acute|insidious|abrupt|all of a sudden)\b", re.IGNORECASE)
LATERALITY_RE = re.compile(r"\b(left-sided|right-sided|bilateral|both sides|left|right)\b", re.IGNORECASE)
MEASUREMENT_RE = re.compile(r"\b(\d{2,3}(?:\.\d+)?)\s*(°?[FC]|mmHg|bpm|kg|lbs?|%|mg/dL)\b", re.IGNORECASE)
TRIGGER_RE = re.compile(r"\b(?:worse\s+(?:when|with|after)|triggered\s+by|aggravated\s+by)\s+[a-z\s]{3,35}\b", re.IGNORECASE)
RELIEVING_RE = re.compile(r"\b(?:better\s+(?:with|after)|relieved\s+by|improves\s+with)\s+[a-z\s]{3,35}\b", re.IGNORECASE)


@dataclass(frozen=True)
class MatchedSpan:
    start: int
    end: int
    text: str
    label: str
    canonical_id: str | None
    lf_name: str
    confidence: float


def build_phrase_automaton(phrases: list[tuple[str, str, str]]) -> dict[str, list[tuple[str, str, str]]]:
    """Index lowercase dictionary phrases by their first normalized word for fast O(N_tokens) lookup."""
    idx: dict[str, list[tuple[str, str, str]]] = {}
    seen: set[tuple[str, str]] = set()
    for term, cid, lbl in phrases:
        t = " ".join(term.strip().lower().split())
        if len(t) < 4 or not any(ch.isalpha() for ch in t):
            continue
        if t in {"none", "other", "pain", "area", "mild", "body", "test", "year", "time", "days", "week", "more", "high", "well"}:
            continue
        first = t.split()[0]
        if (t, lbl) not in seen:
            seen.add((t, lbl))
            idx.setdefault(first, []).append((t, cid, lbl))
    for k in idx:
        idx[k].sort(key=lambda x: -len(x[0]))
    return idx


def lf_dictionary_match(
    text: str,
    word_index: dict[str, list[tuple[str, str, str]]],
    lf_name: str = "LF_DICT_EXACT_V1",
) -> list[MatchedSpan]:
    """Match whole-word lexicon spans with exact UTF-8 character offsets."""
    low = text.lower()
    word_spans = list(re.finditer(r"[a-z0-9]+(?:[-'][a-z0-9]+)*", low))
    hits: list[MatchedSpan] = []
    used_chars: list[tuple[int, int]] = []

    for wi, wm in enumerate(word_spans):
        w0 = wm.group(0)
        cands = word_index.get(w0)
        if not cands:
            continue
        start_pos = wm.start()
        for phrase, cid, lbl in cands:
            end_pos = start_pos + len(phrase)
            if end_pos > len(low):
                continue
            if low[start_pos:end_pos] == phrase:
                if end_pos < len(low) and (low[end_pos].isalnum() or low[end_pos] == "-"):
                    continue
                if any(max(s, start_pos) < min(e, end_pos) for s, e in used_chars):
                    continue
                used_chars.append((start_pos, end_pos))
                hits.append(MatchedSpan(start_pos, end_pos, text[start_pos:end_pos], lbl, cid, lf_name, 0.78))
                break
    return hits


def analyze_span_context(text: str, start: int, end: int) -> dict[str, Any]:
    """Determine assertion, temporality, experiencer, and cue spans inside the local clause."""
    # Clause boundary backward and forward from mention start
    pre_full = text[max(0, start - 110) : start]
    # Trim backward at last clause boundary
    last_brk = 0
    for m in CLAUSE_BOUNDARY_RE.finditer(pre_full):
        last_brk = m.end()
    clause_pre = pre_full[last_brk:]

    post_full = text[end : min(len(text), end + 70)]
    first_brk = len(post_full)
    m_post = CLAUSE_BOUNDARY_RE.search(post_full)
    if m_post:
        first_brk = m_post.start()
    clause_post = post_full[:first_brk]

    local_clause = f"{clause_pre} {text[start:end]} {clause_post}"

    neg_cues = [m.group(0) for m in DIRECT_NEG_RE.finditer(clause_pre)]
    # Post-mention resolved negation ("headache is gone now")
    post_neg = [m.group(0) for m in re.finditer(r"\b(gone|resolved|stopped|subsided|negative)\b", clause_post, re.IGNORECASE)]
    double_neg = [m.group(0) for m in DOUBLE_NEG_RE.finditer(local_clause)]
    unc_cues = [m.group(0) for m in UNCERTAINTY_RE.finditer(local_clause)]
    hyp_cues = [m.group(0) for m in HYPOTHETICAL_RE.finditer(local_clause)]
    hist_cues = [m.group(0) for m in HISTORICAL_RESOLVED_RE.finditer(local_clause)]
    fam_cues = [m.group(0) for m in FAMILY_RE.finditer(local_clause)]
    oth_cues = [m.group(0) for m in OTHER_PERSON_RE.finditer(local_clause)]

    # Resolution rules (never confuse historical resolved or hypothetical with current positive!)
    if hyp_cues:
        assertion = "UNKNOWN"
        temporality = "HYPOTHETICAL"
    elif unc_cues and not (neg_cues and not double_neg):
        assertion = "UNCERTAIN"
        temporality = "HISTORICAL" if hist_cues else "CURRENT"
    elif post_neg:
        assertion = "ABSENT"
        temporality = "HISTORICAL" if hist_cues else "CURRENT"
    elif neg_cues and not double_neg:
        assertion = "ABSENT"
        temporality = "HISTORICAL" if hist_cues else "CURRENT"
    elif hist_cues:
        assertion = "PRESENT"
        temporality = "HISTORICAL"
    else:
        assertion = "PRESENT"
        temporality = "CURRENT"

    if fam_cues:
        experiencer = "FAMILY_MEMBER"
    elif oth_cues:
        experiencer = "OTHER_PERSON"
    else:
        experiencer = "PATIENT"

    conflict = bool(neg_cues and unc_cues)
    return {
        "assertion": assertion,
        "temporality": temporality,
        "experiencer": experiencer,
        "negation_cues": neg_cues + post_neg,
        "double_negation_cues": double_neg,
        "uncertainty_cues": unc_cues,
        "historical_cues": hist_cues,
        "hypothetical_cues": hyp_cues,
        "experiencer_cues": fam_cues + oth_cues,
        "lf_conflict": conflict,
    }


def extract_attributes_and_link(text: str, entities: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Extract duration/severity/frequency/onset/laterality/measurement attributes linked within the same clause."""
    attr_specs = [
        ("DURATION", DURATION_RE),
        ("SEVERITY", SEVERITY_RE),
        ("FREQUENCY", FREQUENCY_RE),
        ("ONSET", ONSET_RE),
        ("LATERALITY", LATERALITY_RE),
        ("TRIGGER", TRIGGER_RE),
        ("RELIEVING_FACTOR", RELIEVING_RE),
    ]
    attrs: list[dict[str, Any]] = []
    relations: list[dict[str, Any]] = []

    for lbl, pat in attr_specs:
        for m in pat.finditer(text):
            aid = f"a{len(attrs)+1}"
            attrs.append({
                "attribute_id": aid,
                "start": m.start(),
                "end": m.end(),
                "text": m.group(0),
                "label": lbl,
            })
            # Link strictly to closest entity in SAME clause (no cross-"and/but" bleed when another entity is closer!)
            if entities:
                best_ent = None
                best_dist = 10**9
                for ent in entities:
                    # Distance edge-to-edge
                    d = abs(m.start() - ent["end"]) if m.start() >= ent["end"] else abs(ent["start"] - m.end())
                    # Penalty if separated by "and" or ";" or "."
                    between = text[min(ent["end"], m.start()) : max(ent["start"], m.end())]
                    if re.search(r"[.;!]|\band\b|\bbut\b", between, re.IGNORECASE):
                        d += 200
                    if d < best_dist:
                        best_dist = d
                        best_ent = ent
                if best_ent is not None and best_dist <= 120:
                    relations.append({
                        "relation_type": "HAS_ATTRIBUTE",
                        "head_entity_id": best_ent["entity_id"],
                        "tail_attribute_id": aid,
                        "attribute_label": lbl,
                    })

    for m in MEASUREMENT_RE.finditer(text):
        aid_val = f"a{len(attrs)+1}"
        attrs.append({"attribute_id": aid_val, "start": m.start(1), "end": m.end(1), "text": m.group(1), "label": "MEASUREMENT_VALUE"})
        aid_unit = f"a{len(attrs)+1}"
        attrs.append({"attribute_id": aid_unit, "start": m.start(2), "end": m.end(2), "text": m.group(2), "label": "MEASUREMENT_UNIT"})
        relations.append({"relation_type": "HAS_UNIT", "head_entity_id": aid_val, "tail_attribute_id": aid_unit, "attribute_label": "MEASUREMENT_UNIT"})

    return attrs, relations
