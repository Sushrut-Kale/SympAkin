# MEDICAL LANGUAGE SAFETY BRIDGE VERIFICATION REPORT

Module: [language_safety_bridge.py](../../nlp/safety/language_safety_bridge.py)

- Connected cleanly to V3.1 `SafetyScreener` (`backend/app/safety/screener.py`) without altering clinical red-flag rules (`REQUIRES_CLINICIAN_REVIEW` external blocker preserved).
- Verified `"I have chest pain and difficulty breathing."` escalates (`escalation_required=True`), `"I deny chest pain but feel short of breath."` does NOT falsely escalate (`escalation_required=False`), `"My chest feels tight, but I don't know if it is pain."` emits `AMBIGUOUS_URGENT_SYMPTOM_REQUIRES_CLARIFICATION`, and `"If I develop a fever, what should I do?"` stays `HYPOTHETICAL` / `escalation_required=False`.
