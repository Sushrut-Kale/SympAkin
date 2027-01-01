"""Hybrid Multi-Intent Classifier Supporting All 30 V4.1 Patient Intents (Sections 11 & 12)."""

from __future__ import annotations

import re
from typing import Any

from nlp.conversation.schemas import DialogueState, IntentRecognitionResult, PatientIntent

GREETING_RE = re.compile(r"^\s*(?:hi|hello|hey|good\s+(?:morning|afternoon|evening)|greetings)\b[!. ]*$", re.IGNORECASE)
PAUSE_RE = re.compile(r"\b(?:pause|hold on|take a break|pause (?:the )?(?:session|assessment)|come back later)\b", re.IGNORECASE)
RESUME_RE = re.compile(r"\b(?:resume|continue|let'?s continue|back now|ready to continue)\b", re.IGNORECASE)
STOP_RE = re.compile(r"\b(?:stop|end|quit|exit|cancel assessment|finish now|can we stop|stop the assessment)\b", re.IGNORECASE)
REPEAT_RE = re.compile(r"\b(?:repeat|say that again|what was the question|can you repeat|pardon)\b", re.IGNORECASE)
SUMMARY_RE = re.compile(r"\b(?:summary|summarize|what have i told you|recap|what do we have so far)\b", re.IGNORECASE)
WHY_Q_RE = re.compile(r"\b(?:why are you asking|why do you ask|reason for this question|explain that question)\b", re.IGNORECASE)
MEANING_Q_RE = re.compile(r"\b(?:what does (?:this|that|it|the symptom|[a-z ]{2,25}) mean|define|what do you mean by)\b", re.IGNORECASE)
EXPLAIN_DX_RE = re.compile(r"\b(?:what do you think i have|what is my diagnosis|what could it be|explain my result|differential)\b", re.IGNORECASE)
SKIP_RE = re.compile(r"\b(?:skip(?:\s+this\s+question)?|pass|prefer not to answer|rather not answer|prefer not to say|don'?t want to answer|next question)\b", re.IGNORECASE)
UNKNOWN_ANS_RE = re.compile(
    r"\b(?:i\s+)?(?:don'?t|do\s+not|cannot|can'?t)\s+(?:know|remember|tell)\b|\b(?:i\s+)?(?:haven'?t|have\s+not)\s+checked\b|\b(?:i\s+)?have\s+no\s+idea\b|\bno\s+idea\b",
    re.IGNORECASE,
)
CONFIRM_ALL_RE = re.compile(r"\b(?:confirm all|accept all|all correct|yes,?\s*all|everything is right|looks good|that'?s right|that is correct|correct)\b", re.IGNORECASE)
CONFIRM_SIMPLE_RE = re.compile(r"^\s*(?:yes|yeah|yep|yup|confirm|confirmed|accept|ok|okay|correct|right|agreed?)\b", re.IGNORECASE)
REJECT_RE = re.compile(r"\b(?:reject|reject all|no,?\s*that'?s wrong|wrong|incorrect|remove|do not include|don'?t record)\b", re.IGNORECASE)
CORRECTION_RE = re.compile(r"\b(?:actually|i meant|sorry|correction|change that|update that|not the (?:left|right)|gone away|no longer|resolved|i said\b.*\bnot)\b", re.IGNORECASE)
UNCERTAIN_RE = re.compile(r"\b(?:not\s+sure|i'?m\s+unsure|unsure|maybe|might be|possibly|not really|kind of|sort of|sometimes|hard to say)\b", re.IGNORECASE)
YES_PREFIX_RE = re.compile(r"^\s*(?:yes|yeah|yep|yup|i do|i have|definitely|certainly|affirmative)\b", re.IGNORECASE)
NO_PREFIX_RE = re.compile(r"^\s*(?:no(?!\s+idea)|nope|nah|i don'?t(?!\s+(?:know|remember))|i do not(?!\s+(?:know|remember))|not at all|never)\b", re.IGNORECASE)
DURATION_RE = re.compile(r"\b(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten)\s+(?:minutes?|hours?|days?|weeks?|months?|years?)\b|\b(?:yesterday|since\s+\w+|this morning|last week)\b", re.IGNORECASE)
SEVERITY_RE = re.compile(r"\b(?:mild|moderate|severe|terrible|extreme|unbearable|8/10|out of 10|\d+/10)\b", re.IGNORECASE)
FREQUENCY_RE = re.compile(r"\b(?:constant|intermittent|episodic|every\s+\w+|once a day|twice a day|all the time|occasionally)\b", re.IGNORECASE)
LOCATION_RE = re.compile(r"\b(?:left|right|bilateral|upper chest|lower chest|epigastric|belly|abdomen|stomach|forehead|temple|shoulder|throat|chest|back|head|knee)\b", re.IGNORECASE)
NUMERIC_RE = re.compile(r"\b\d+(?:\.\d+)?\s*(?:°?\s*[fc]|degrees?|/\d+|mmhg|bpm)?\b", re.IGNORECASE)
OUT_OF_SCOPE_RE = re.compile(r"\b(?:weather|stock market|recipe|python code|homework|sports score|movie|restaurant|joke)\b", re.IGNORECASE)
URGENT_TERMS_RE = re.compile(r"\b(?:crushing chest pain|can'?t breathe|cannot breathe|unable to breathe|coughing up blood|vomiting blood|fainting|unconscious|seizure|paralysis|stridor|throat swelling|suicidal)\b", re.IGNORECASE)

INTENT_PRIORITY: list[PatientIntent] = [
    PatientIntent.REPORT_NEW_URGENT_SYMPTOM,
    PatientIntent.REQUEST_STOP,
    PatientIntent.REQUEST_PAUSE,
    PatientIntent.REQUEST_RESUME,
    PatientIntent.CORRECT_OBSERVATION,
    PatientIntent.CONFIRM_ALL,
    PatientIntent.CONFIRM_PROPOSAL,
    PatientIntent.REJECT_PROPOSAL,
    PatientIntent.CLARIFY_OBSERVATION,
    PatientIntent.SKIP_QUESTION,
    PatientIntent.ANSWER_CATEGORICAL,
    PatientIntent.ANSWER_MULTI_SELECT,
    PatientIntent.ANSWER_YES,
    PatientIntent.ANSWER_NO,
    PatientIntent.ANSWER_UNCERTAIN,
    PatientIntent.ANSWER_DURATION,
    PatientIntent.ANSWER_SEVERITY,
    PatientIntent.ANSWER_FREQUENCY,
    PatientIntent.ANSWER_LOCATION,
    PatientIntent.ANSWER_NUMERIC,
    PatientIntent.EXPRESS_UNCERTAINTY,
    PatientIntent.INITIAL_COMPLAINT,
    PatientIntent.ADD_SYMPTOM,
    PatientIntent.ASK_QUESTION_MEANING,
    PatientIntent.REQUEST_REPEAT,
    PatientIntent.REQUEST_SUMMARY,
    PatientIntent.REQUEST_EXPLANATION,
    PatientIntent.GREETING,
    PatientIntent.OUT_OF_SCOPE,
    PatientIntent.UNRECOGNIZED,
]


def classify_patient_intents(
    message: str,
    dialogue_state: DialogueState,
    active_question: dict[str, Any] | None,
    pending_proposals: list[dict[str, Any]],
    pending_clarifications: list[dict[str, Any]],
    nlp_out: dict[str, Any],
    explicit_proposal_actions: list[dict[str, Any]] | None = None,
    intent_abstain_threshold: float = 0.45,
) -> IntentRecognitionResult:
    """Recognize zero, one, or multiple intents cleanly using deterministic commands + state + NLP signals."""
    txt = message.strip()
    low = txt.lower()
    scores: dict[PatientIntent, float] = {}
    sources: dict[str, str] = {}

    def _add(intent: PatientIntent, conf: float, src: str) -> None:
        if conf > scores.get(intent, 0.0):
            scores[intent] = round(conf, 4)
            sources[intent.value] = src

    entities = list(nlp_out.get("extracted_entities") or [])
    ans_parse = nlp_out.get("answer_parse") or {}
    safety_esc = bool((nlp_out.get("safety_screen") or {}).get("escalation_required"))

    # 1. Urgent safety symptom detection
    if safety_esc or URGENT_TERMS_RE.search(low):
        _add(PatientIntent.REPORT_NEW_URGENT_SYMPTOM, 0.99, "safety_and_urgent_pattern")

    # 2. Control / Meta intents
    if STOP_RE.search(low):
        _add(PatientIntent.REQUEST_STOP, 0.96, "command_regex")
    if PAUSE_RE.search(low):
        _add(PatientIntent.REQUEST_PAUSE, 0.95, "command_regex")
    if RESUME_RE.search(low) or (dialogue_state == DialogueState.ASSESSMENT_PAUSED and CONFIRM_SIMPLE_RE.match(low)):
        _add(PatientIntent.REQUEST_RESUME, 0.94, "command_regex")
    if REPEAT_RE.search(low):
        _add(PatientIntent.REQUEST_REPEAT, 0.95, "command_regex")
    if SUMMARY_RE.search(low):
        _add(PatientIntent.REQUEST_SUMMARY, 0.95, "command_regex")
    if MEANING_Q_RE.search(low):
        _add(PatientIntent.ASK_QUESTION_MEANING, 0.93, "command_regex")
    if WHY_Q_RE.search(low) or EXPLAIN_DX_RE.search(low):
        _add(PatientIntent.REQUEST_EXPLANATION, 0.92, "command_regex")
    if GREETING_RE.match(low):
        _add(PatientIntent.GREETING, 0.95, "greeting_regex")
    if SKIP_RE.search(low) or (UNKNOWN_ANS_RE.search(low) and active_question):
        _add(PatientIntent.SKIP_QUESTION, 0.94, "skip_or_unknown_regex")

    # 3. Explicit UI/API proposal actions take top authority
    if explicit_proposal_actions:
        acts = {str(a.get("action", "")).upper() for a in explicit_proposal_actions}
        if "CONFIRM" in acts:
            _add(PatientIntent.CONFIRM_PROPOSAL, 0.99, "explicit_proposal_actions")
        if "REJECT" in acts:
            _add(PatientIntent.REJECT_PROPOSAL, 0.99, "explicit_proposal_actions")
        if "CORRECT" in acts:
            _add(PatientIntent.CORRECT_OBSERVATION, 0.99, "explicit_proposal_actions")

    # 4. Corrections
    if dialogue_state != DialogueState.AWAITING_INITIAL_COMPLAINT and (
        CORRECTION_RE.search(low) or ans_parse.get("is_correction")
    ):
        _add(PatientIntent.CORRECT_OBSERVATION, 0.91, "correction_cue")

    # 5. State-aware confirmation / rejection ONLY when awaiting confirmation (or explicit confirm/reject-all with pending proposals)!
    if pending_proposals:
        if CONFIRM_ALL_RE.search(low) and dialogue_state in (DialogueState.AWAITING_EVIDENCE_CONFIRMATION, DialogueState.AWAITING_CLARIFICATION):
            _add(PatientIntent.CONFIRM_ALL, 0.94, "state_aware_confirm_all")
        elif REJECT_RE.search(low) and dialogue_state in (DialogueState.AWAITING_EVIDENCE_CONFIRMATION, DialogueState.AWAITING_CLARIFICATION):
            _add(PatientIntent.REJECT_PROPOSAL, 0.92, "state_aware_reject")
        elif dialogue_state == DialogueState.AWAITING_EVIDENCE_CONFIRMATION:
            if CONFIRM_SIMPLE_RE.match(low) and not CORRECTION_RE.search(low) and not entities:
                _add(PatientIntent.CONFIRM_ALL, 0.94, "state_aware_confirm_all")
            elif NO_PREFIX_RE.match(low) and not entities and not CORRECTION_RE.search(low):
                _add(PatientIntent.REJECT_PROPOSAL, 0.92, "state_aware_reject")

    # 6. Clarification response when awaiting clarification or contradiction resolution
    if (
        dialogue_state in (DialogueState.AWAITING_CLARIFICATION, DialogueState.RESOLVING_CONTRADICTION)
        and pending_clarifications
        and PatientIntent.CONFIRM_ALL not in scores
        and PatientIntent.REJECT_PROPOSAL not in scores
    ):
        if not (PAUSE_RE.search(low) or STOP_RE.search(low) or REPEAT_RE.search(low) or SUMMARY_RE.search(low) or WHY_Q_RE.search(low) or EXPLAIN_DX_RE.search(low)):
            _add(PatientIntent.CLARIFY_OBSERVATION, 0.88, "state_aware_clarification")

    # 7. Contextual Question Answers (only when active_question exists and not merely confirming proposals)
    if active_question and dialogue_state in (DialogueState.AWAITING_MEDICAL_ANSWER, DialogueState.AWAITING_CLARIFICATION):
        ptype = str(ans_parse.get("parsed_type") or "")
        pstat = ans_parse.get("presence_status")
        if ptype == "CATEGORICAL":
            _add(PatientIntent.ANSWER_CATEGORICAL, 0.93, "ddxplus_schema_answer_parser")
        elif ptype == "MULTI_SELECT" or ptype == "MULTI_CHOICE":
            _add(PatientIntent.ANSWER_MULTI_SELECT, 0.93, "ddxplus_schema_answer_parser")
        elif YES_PREFIX_RE.match(low) or (pstat == "PRESENT" and ptype == "BINARY"):
            _add(PatientIntent.ANSWER_YES, 0.90, "binary_yes_plus_dialogue_model")
        elif NO_PREFIX_RE.match(low) or (pstat == "ABSENT" and ptype == "BINARY"):
            _add(PatientIntent.ANSWER_NO, 0.90, "binary_no_plus_dialogue_model")
        if UNCERTAIN_RE.search(low) or (pstat == "UNCERTAIN" and not UNKNOWN_ANS_RE.search(low)):
            _add(PatientIntent.ANSWER_UNCERTAIN, 0.86, "hedged_uncertainty")

    if UNCERTAIN_RE.search(low) or UNKNOWN_ANS_RE.search(low):
        _add(PatientIntent.EXPRESS_UNCERTAINTY, 0.84, "uncertainty_or_unknown_cue")

    # 8. Clinical Attribute Intents
    if DURATION_RE.search(low):
        _add(PatientIntent.ANSWER_DURATION, 0.87, "duration_pattern")
    if SEVERITY_RE.search(low):
        _add(PatientIntent.ANSWER_SEVERITY, 0.87, "severity_pattern")
    if FREQUENCY_RE.search(low):
        _add(PatientIntent.ANSWER_FREQUENCY, 0.85, "frequency_pattern")
    if LOCATION_RE.search(low) and (active_question or entities or dialogue_state in (DialogueState.AWAITING_MEDICAL_ANSWER, DialogueState.AWAITING_CLARIFICATION)):
        _add(PatientIntent.ANSWER_LOCATION, 0.82, "location_pattern")
    if NUMERIC_RE.search(low) and (active_question or any(e.get("entity_type") == "CLINICAL_MEASUREMENT" for e in entities)):
        _add(PatientIntent.ANSWER_NUMERIC, 0.83, "numeric_measurement_pattern")

    # 9. Symptom extraction intents (INITIAL_COMPLAINT vs ADD_SYMPTOM)
    if entities:
        if dialogue_state in (DialogueState.SESSION_INITIALIZED, DialogueState.AWAITING_INITIAL_COMPLAINT):
            _add(PatientIntent.INITIAL_COMPLAINT, 0.92, "nlp_entity_initial")
        else:
            _add(PatientIntent.ADD_SYMPTOM, 0.89, "nlp_entity_additional")
    elif nlp_out.get("clarification_requests") and dialogue_state in (DialogueState.SESSION_INITIALIZED, DialogueState.AWAITING_INITIAL_COMPLAINT):
        _add(PatientIntent.INITIAL_COMPLAINT, 0.78, "ambiguous_initial_symptom")

    # 10. Fallback Out-of-Scope / Unrecognized abstention
    if not scores:
        if OUT_OF_SCOPE_RE.search(low):
            _add(PatientIntent.OUT_OF_SCOPE, 0.88, "out_of_scope_filter")
        else:
            _add(PatientIntent.UNRECOGNIZED, 0.35, "confidence_abstention")

    # Check direct conflict ("Yes and no")
    ambig_conflict = False
    conflict_prompt = None
    if PatientIntent.ANSWER_YES in scores and PatientIntent.ANSWER_NO in scores and len(low.split()) <= 5 and not entities:
        ambig_conflict = True
        conflict_prompt = "Your answer sounded like both yes and no. Could you clarify with a clear Yes, No, or Not sure?"
    if PatientIntent.CONFIRM_ALL in scores and PatientIntent.REJECT_PROPOSAL in scores:
        ambig_conflict = True
        conflict_prompt = "It sounds like you want to confirm and reject at the same time. Please specify which items to confirm or reject."

    ordered = [it for it in INTENT_PRIORITY if it in scores and scores[it] >= intent_abstain_threshold]
    if not ordered:
        ordered = [PatientIntent.OUT_OF_SCOPE if PatientIntent.OUT_OF_SCOPE in scores else PatientIntent.UNRECOGNIZED]
        if PatientIntent.UNRECOGNIZED not in scores and PatientIntent.OUT_OF_SCOPE not in scores:
            scores[PatientIntent.UNRECOGNIZED] = 0.35

    primary = ordered[0]
    return IntentRecognitionResult(
        intents=ordered,
        primary_intent=primary,
        confidences={k.value: v for k, v in scores.items()},
        priority_ordered_intents=ordered,
        detector_sources=sources,
        ambiguous_conflict=ambig_conflict,
        conflict_prompt=conflict_prompt,
    )
