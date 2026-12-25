# V5.0-D Multi-Engine Architecture Overview

_Generated UTC: 2026-12-25T16:32:26.263035+00:00_

Default mode: `LEGACY_BAYESIAN` | Policy: `RESEARCH_INTEGRATION_AVAILABLE_NOT_CLINICALLY_ACTIVATED` | Registered engines: `14`.
All reasoning is coordinated through `ReasoningCoordinator` with strict ledger isolation (`CONFIRMED` vs `PENDING`/`SUPERSEDED`), un-fused `ScoreType` outputs, independent `SafetyScreener`, and per-engine fault/timeout boundaries.
