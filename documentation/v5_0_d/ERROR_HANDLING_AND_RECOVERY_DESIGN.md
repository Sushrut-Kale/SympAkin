# Deterministic Error Taxonomy & Per-Engine Recovery

_Generated UTC: 2026-12-25T16:32:26.269292+00:00_

Isolates per-engine `TIMED_OUT` and `FAILED` / `ARTIFACT_INVALID` states cleanly inside `EngineExecutionOutput` without collapsing `AssessmentService` HTTP contracts.
