# Safety Interruption Report
`conversation_safety.py` runs before confirmation on EVERY turn including `ASSESSMENT_PAUSED` and blocks override prompt injections (`SAFETY_OVERRIDE_ATTEMPT_BLOCKED`). Synthetic safety accuracy: `1.0`. Red-flag rules keep `REQUIRES_CLINICIAN_REVIEW`.
