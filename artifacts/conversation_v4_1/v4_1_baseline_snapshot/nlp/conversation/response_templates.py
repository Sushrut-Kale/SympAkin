"""Versioned Controlled Response Templates (Section 27 & 28)."""

from __future__ import annotations

from nlp.conversation.schemas import ResponseType

TEMPLATE_VERSION = "v4.1.0_grounded_deterministic"

STATIC_TEMPLATES: dict[ResponseType, str] = {
    ResponseType.GREETING: (
        "Hello. I am the SympAkin research symptom assessment assistant. "
        "Please describe the symptoms you are currently experiencing in your own words."
    ),
    ResponseType.INITIAL_COMPLAINT_REQUEST: (
        "Please tell me your main symptoms or reason for seeking medical information today."
    ),
    ResponseType.ACKNOWLEDGMENT: "Thank you, I have recorded your confirmed information.",
    ResponseType.PAUSE: (
        "Your assessment has been paused cleanly. Say 'resume' whenever you are ready to continue."
    ),
    ResponseType.RESUME: (
        "Welcome back. We have resumed your assessment right where you left off."
    ),
    ResponseType.SESSION_COMPLETION: (
        "Thank you. Based on your confirmed answers, the structured assessment phase is complete."
    ),
    ResponseType.INSUFFICIENT_INFORMATION: (
        "There is not enough supported medical evidence in the current 49-condition research scope to form a reliable assessment. Please consult a clinician for personalized evaluation."
    ),
    ResponseType.SAFETY_ESCALATION: (
        "URGENT SAFETY NOTICE: Your description includes potential emergency warning signs. "
        "Please seek immediate emergency medical care or call your local emergency number right away."
    ),
}
