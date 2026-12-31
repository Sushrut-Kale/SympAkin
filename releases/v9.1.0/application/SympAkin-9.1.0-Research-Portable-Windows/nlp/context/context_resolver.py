"""Stage 14-17: Deterministic Clinical Negation, Uncertainty, Experiencer, Temporality & Scope Resolver."""

from __future__ import annotations

import re
from typing import Any

# Clause breakers limit NegEx & Experiencer scope accurately without bleeding across "but / and I have / ;"
HARD_CLAUSE_BREAK_RE = re.compile(
    r"[.;!?]|\b(?:but|however|yet|except|although|though|whereas|while|reports?|complains of|presents with)\b",
    re.IGNORECASE,
)
SUBJECT_SHIFT_RE = re.compile(
    r"(?:,\s*)?\band\s+(?:i|my)\b|,\s+(?:i(?:\s+(?:have|had|feel|am|was|'m|'ve|developed|denied|deny))|my\b)",
    re.IGNORECASE,
)

PRE_NEG_RE = re.compile(
    r"\b(?:no|not|denies|denied|deny|without|never|negative for|absence of|free of|neither|nor|"
    r"don't have|do not have|doesn't have|does not have|didn't have|did not have|haven't had|have not had)\b",
    re.IGNORECASE,
)
POST_RESOLVED_NEG_RE = re.compile(r"\b(?:gone(?:\s+now)?|resolved|stopped|subsided|went away|cleared up|negative)\b", re.IGNORECASE)
POST_POSITIVE_ASSERTION_RE = re.compile(
    r"^\s*(?:is|are|was|were|feels?|seems?)?\s*(?:present|active|persistent|ongoing|worsening|severe|moderate|mild|started|began|returned|noted|reported)\b",
    re.IGNORECASE,
)
PLAIN_LIST_LEADIN_RE = re.compile(
    r"^(?:i|patient|he|she|they|we)?\s*(?:am|is|are|was|were|came|presented|arrived)?\s*$",
    re.IGNORECASE,
)
CLAUSE_TRANSITION_VERB_RE = re.compile(
    r",\s*(?:and\s+)?(?:i\b|he\b|she\b|patient\b|reports?\b|complains?\b|has\b|have\b|had\b|developed\b|feels?\b|is\b|was\b|present\b)",
    re.IGNORECASE,
)
PSEUDO_NEG_UNCERTAIN_RE = re.compile(
    r"\b(?:cannot rule out|can't rule out|unable to rule out|can't tell|cannot tell|not sure|unsure|uncertain|"
    r"don't know|do not know|maybe|might|possibly|perhaps|suspect|could be|probably|i think|kind of|sort of|"
    r"doesn't seem to be|not certain|whether)\b",
    re.IGNORECASE,
)
DOUBLE_NEG_RE = re.compile(r"\b(?:not without|can(?:not|'t) say i do(?: not|n't)|not uncommon|never without)\b", re.IGNORECASE)
HISTORICAL_CUE_RE = re.compile(
    r"\b(?:last year|last week|last month|yesterday|years?\s+ago|months?\s+ago|weeks?\s+ago|days?\s+ago|"
    r"used to|in the past|previously|formerly|history of|childhood)\b",
    re.IGNORECASE,
)
CURRENT_TIME_RE = re.compile(r"\b(?:right now|currently|today|at the moment|now)\b", re.IGNORECASE)
HYPOTHETICAL_RE = re.compile(r"\b(?:if i develop|if i get|if it happens|what if|in case|should i ever|would i)\b", re.IGNORECASE)
FUTURE_RE = re.compile(r"\b(?:tomorrow|next week|will develop|upcoming)\b", re.IGNORECASE)

FAMILY_RE = re.compile(
    r"\b(?:my mother|my father|my mom|my dad|mother|father|sister|brother|grandmother|grandfather|parent|family history|aunt|uncle|son|daughter)\b",
    re.IGNORECASE,
)
OTHER_PERSON_RE = re.compile(r"\b(?:my wife|my husband|my spouse|my friend|a friend|coworker|someone else)\b", re.IGNORECASE)
SELF_NEG_ELISION_RE = re.compile(r"\b(?:but i do not|but i don't|not me|unlike me)\b", re.IGNORECASE)
POSITIVE_RECURRENCE_FOLLOWUP_RE = re.compile(
    r",\s*(?:but|however|though)\s+now\s+(?:i\s+(?:have|feel|got|developed)|it\s+(?:is|returned|came back)|they\s+are)\b",
    re.IGNORECASE,
)


def _neg_cues_in_scope(clause_pre: str, local_post: str) -> list[str]:
    """Filter PRE_NEG_RE matches so inline/parenthetical negations never bleed past commas into new/positive clauses."""
    in_scope: list[str] = []
    explicit_post_positive = bool(POST_POSITIVE_ASSERTION_RE.match(local_post))
    for m in PRE_NEG_RE.finditer(clause_pre):
        between = clause_pre[m.end() :]
        before_neg = clause_pre[: m.start()].rstrip(" ,")
        is_inline_neg = not PLAIN_LIST_LEADIN_RE.match(before_neg)

        if "," in between:
            # Explicit post-positive ("headache present", "abdominal pain present") stops inherited negation across comma
            if explicit_post_positive:
                continue
            # Inline negation ("fever without cough, headache", "I have a cough, no fever, and severe headache") stops at comma
            if is_inline_neg:
                continue
            # Clause-initial negative list stops if comma introduces a verb/subject transition
            if CLAUSE_TRANSITION_VERB_RE.search(between):
                continue

        # Even without comma, inline "without cough and headache present" stops at explicit post-positive + 'and'
        if explicit_post_positive and re.search(r"\band\b", between, re.IGNORECASE) and not re.search(r"\bor\b|\bnor\b", between, re.IGNORECASE):
            continue

        in_scope.append(m.group(0))
    return in_scope


def _clause_bounds(text: str, start: int, end: int) -> tuple[int, int]:
    """Return [c_start, c_end) clause bounds around [start, end), respecting conjunctions & subject shifts."""
    pre = text[:start]
    c_start = 0
    for m in HARD_CLAUSE_BREAK_RE.finditer(pre):
        c_start = m.end()
    for m in SUBJECT_SHIFT_RE.finditer(pre):
        if m.start() > c_start:
            c_start = m.start()

    post = text[end:]
    c_end = len(text)
    m_brk = HARD_CLAUSE_BREAK_RE.search(post)
    if m_brk:
        c_end = min(c_end, end + m_brk.start())
    m_sub = SUBJECT_SHIFT_RE.search(post)
    if m_sub:
        c_end = min(c_end, end + m_sub.start())
    return c_start, c_end


def resolve_entity_context(text: str, span_start: int, span_end: int, entity_text: str) -> dict[str, Any]:
    """Resolve Assertion, Temporality, Experiencer, and attribute-only negation scope cleanly."""
    cs, ce = _clause_bounds(text, span_start, span_end)
    clause_pre = text[cs:span_start]
    clause_post = text[span_end:ce]
    clause_full = text[cs:ce]
    local_post = clause_post.split(",", 1)[0]

    # Look forward ONLY up to next sentence boundary for pronoun/elliptical historical resolution
    sent_tail_m = re.search(r"[.!?]", text[span_end:])
    sent_end = span_end + sent_tail_m.start() if sent_tail_m else len(text)
    next_but_tail = text[span_end:sent_end]
    pronoun_resolved = bool(
        re.search(
            r",\s*but\s+(?:(?:it|that)\s+(?:is|was|has)?\s*(?:gone(?:\s+now)?|resolved|stopped|subsided|cleared)|"
            r"(?:not\s+now|no\s+longer|not\s+anymore|not\s+today))\b",
            next_but_tail,
            re.IGNORECASE,
        )
    )
    positive_recurrence = bool(POSITIVE_RECURRENCE_FOLLOWUP_RE.search(next_but_tail))
    # Handle "My father has diabetes, but I do not."
    self_neg_followup = bool(SELF_NEG_ELISION_RE.search(next_but_tail))

    pre_neg = _neg_cues_in_scope(clause_pre, local_post)
    post_neg = [m.group(0) for m in POST_RESOLVED_NEG_RE.finditer(local_post)]
    double_neg = [m.group(0) for m in DOUBLE_NEG_RE.finditer(clause_full)]
    unc_cues = [m.group(0) for m in PSEUDO_NEG_UNCERTAIN_RE.finditer(clause_full)]
    hyp_cues = [m.group(0) for m in HYPOTHETICAL_RE.finditer(text[max(0, cs - 25) : ce])]
    fut_cues = [m.group(0) for m in FUTURE_RE.finditer(clause_full)]
    hist_cues = [m.group(0) for m in HISTORICAL_CUE_RE.finditer(clause_full)]
    curr_cues = [m.group(0) for m in CURRENT_TIME_RE.finditer(clause_full)]

    fam_cues = [m.group(0) for m in FAMILY_RE.finditer(clause_full)]
    oth_cues = [m.group(0) for m in OTHER_PERSON_RE.finditer(clause_full)]

    # Guard: "I don't think the headache is severe" / "not sure whether the pain is severe"
    # Negation/uncertainty targets severity modifier rather than eliminating presence of the symptom!
    severity_scope_only = bool(
        re.search(
            rf"\b(?:don't think|do not think|not sure|whether|doubt)\b[^.;!?]*\b{re.escape(entity_text)}\b[^.;!?]*\b(?:is|feels?)\s+(?:severe|bad|mild|serious)\b",
            clause_full,
            re.IGNORECASE,
        )
    )

    # Guard: "My nose is blocked, but I can breathe normally." -> "breathe normally" positive statement means dyspnea is ABSENT
    normal_breath_neg = bool(
        "breathe normally" in entity_text.lower() or re.search(r"\b(?:breathe|breathing)\s+(?:normally|fine|ok|okay)\b", clause_full, re.IGNORECASE)
    )

    # 1. Experiencer
    if fam_cues:
        experiencer = "FAMILY_MEMBER"
    elif oth_cues:
        experiencer = "OTHER_PERSON"
    else:
        experiencer = "PATIENT"

    # 2. Temporality
    if hyp_cues:
        temporality = "HYPOTHETICAL"
    elif fut_cues:
        temporality = "FUTURE"
    elif positive_recurrence:
        temporality = "CURRENT"
    elif hist_cues and not re.search(r"\bsince\s+yesterday\b|\bfor\s+\d+", clause_full, re.IGNORECASE):
        # e.g., "had a cough last week, but it is gone now" or "had a fever last year"
        temporality = "HISTORICAL"
    else:
        temporality = "CURRENT"

    # 3. Assertion
    historical_prior_present = False
    if hyp_cues:
        assertion = "UNKNOWN"
    elif normal_breath_neg:
        assertion = "ABSENT"
    elif pronoun_resolved:
        # Historical symptom was present earlier ("last week" / "yesterday"), now explicitly ABSENT ("gone now" / "not now")!
        assertion = "ABSENT"
        historical_prior_present = True
    elif positive_recurrence:
        # e.g. "I previously denied cough, but now I have it"
        assertion = "PRESENT"
    elif severity_scope_only:
        assertion = "PRESENT"
    elif unc_cues:
        assertion = "UNCERTAIN"
    elif (pre_neg or post_neg) and not double_neg:
        assertion = "ABSENT"
    elif re.search(r"\b(?:history of|last week|last year|yesterday|ago)\b", clause_full, re.IGNORECASE) and not curr_cues and temporality == "HISTORICAL":
        assertion = "PRESENT"  # Historical PRESENT (must remain temporality='HISTORICAL', never active current symptom!)
        historical_prior_present = True
    else:
        assertion = "PRESENT"

    # Special rule: "I have no history of asthma." -> pre_neg + "history of" -> ABSENT + HISTORICAL
    if pre_neg and re.search(r"\bhistory of\b", clause_pre, re.IGNORECASE):
        assertion = "ABSENT"
        temporality = "HISTORICAL"

    return {
        "assertion": assertion,
        "temporality": temporality,
        "experiencer": experiencer,
        "historical_prior_present": historical_prior_present,
        "self_negated_followup": self_neg_followup,
        "severity_uncertainty_only": severity_scope_only,
        "cues": {
            "pre_negation": pre_neg,
            "post_resolved_negation": post_neg,
            "double_negation": double_neg,
            "uncertainty": unc_cues,
            "historical": hist_cues,
            "hypothetical": hyp_cues,
            "experiencer": fam_cues + oth_cues,
        },
    }
