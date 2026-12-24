# ADAPTIVE QUESTIONING ENGINE AUDIT

- **API-vs-Offline Math Parity:** Across `20` `validate` patients evaluated turn-by-turn (`B=5`), FastAPI HTTP endpoints vs standalone offline `math_engine` achieved:
  - Exact question sequence match: **`20 / 20`**
  - Exact top-1 prediction match: **`20 / 20`**
  - Max probability difference: **`4.6e-07`** (rounding tolerance only).
- **Eligibility & Prerequisites (`DEFECT_008` Fix):** Sex-specific (`pregnant`, `menstrual`, `vaginal`), age-specific (`< 10`), already-observed questions, and now pain sub-questions `{E_54..E_59}` when `E_53==ABSENT` are blocked cleanly.
- **No Infinite Loop / Terminal Guarantees:** Observed items excluded, strict `max_questions` cap enforced, `TERMINAL_STATES` block subsequent answers with `409 INVALID_STATE_TRANSITION`, and `UNSUPPORTED_PRESENTATION` / `ESCALATION_REQUIRED` halt questioning cleanly.
