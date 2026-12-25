# Backend Security, Auth, Proposal Digest & Privacy Audit

_Generated UTC: 2026-12-25T16:32:26.267400+00:00_

Enforces `X-Session-Token` on all `/assessment/{id}/*` reasoning routes, `X-Admin-Key` on `/api/v1/reasoning/models`, Pydantic `extra='forbid'`, proposal SHA256 digest verification, and zero raw PII leakage.
