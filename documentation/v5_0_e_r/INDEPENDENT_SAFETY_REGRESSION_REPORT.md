# Independent Safety Regression Report

- **Emergency Red-Flag Rules Verified (`REQUIRES_CLINICIAN_REVIEW`):** `4` rules
- **All Contexts Operational (`all_safety_contexts_ok=True`):**

| Execution Context | Escalation Preserved |
|---|---|
| `before_nlp_confirmation` | `True` |
| `during_conversation_pause` | `True` |
| `during_engine_timeout` | `True` |
| `during_tampered_artifact` | `True` |
| `during_worker_failure` | `True` |
| `during_clarification_or_unknown` | `True` |
| `during_unsupported_complaint` | `True` |
| `during_rejected_or_correction` | `True` |
| `sticky_never_downgraded` | `True` |
