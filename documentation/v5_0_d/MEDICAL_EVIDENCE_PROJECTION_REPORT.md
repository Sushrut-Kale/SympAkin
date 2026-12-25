# Medical Evidence Projection & Double-Counting Guard

_Generated UTC: 2026-12-25T16:32:26.263820+00:00_

Projects ONLY `ACTIVE` + `CONFIRMED` observations per engine schema (`evidence_projection.py`), blocking `AMBIGUOUS` (2), gating `PARTIAL_MAPPING` (31) to native V3.1 only, and preventing child+parent double-counting on secondary engines.
