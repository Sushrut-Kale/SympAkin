# PRIVACY & LICENSING ENFORCEMENT REPORT (PHASE 11)

- **License Tier Isolation:** DDXPlus Bayesian engine trained exclusively on `unrestricted` (`CC BY 4.0`). Hybrid KG lookups default strictly to `unrestricted` + `research_only`. `unverified_quarantine` and `restricted` data are excluded.
- **Session Privacy:** Zero raw clinical patient records exposed over APIs; raw answers scrubbed from `observability/logger.py`; configurable TTL (`session_ttl_seconds`) + `DELETE /api/v1/assessment/{session_id}` retention removal.
