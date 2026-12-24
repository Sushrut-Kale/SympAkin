# STRUCTURED DIALOGUE ANSWER PARSING REPORT

Module: [answer_parser.py](../../nlp/dialogue/answer_parser.py)

- **Controlled Validation Accuracy:** **`100.0%`** (`8/8` scenarios).
- **Verified Invariants:**
  - Explicit skip (`"I would rather not answer."`) -> `parsed_type="SKIPPED"`, `presence_status="UNKNOWN"` (**never** converted to `ABSENT`).
  - Uncertainty (`"I don't know."`, `"Not really"`, `"Sometimes"`) -> `UNKNOWN` / `UNCERTAIN` (**fixed regression caught during Demo 17 testing** where `"I don't"` previously collided with `"I don't know"`).
  - Corrections (`"Actually, I don't have a headache"`, `"Actually, I do have a fever"`) -> `is_correction=True` aligned with V3.1 evidence correction API.
  - Categorical / Multi-choice matching (`"upper chest"`) validated against `DDXPlus E_55 possible_values` (`"V_101"`).
