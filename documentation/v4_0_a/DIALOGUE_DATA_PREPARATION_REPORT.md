# CLINICAL DIALOGUE PREPARATION REPORT

Outputs under `nlp/data/dialogue/`:
- `conversations.parquet`: **`40,468` permitted conversations** (`unrestricted=13,477`, `research_only=26,991`; `en=16,120`, `zh=24,348`).
- `dialogue_turns.parquet`: **`925,267` cleaned turns** (`PATIENT=379,589`, `DOCTOR=377,202`, `OTHER=168,476`; `9,202` empty/corrupt turns rejected; `415,294` duplicate turns flagged).
- `context_examples.jsonl`: **`13,654` English conversation-context records** strictly containing prior turns only (ZERO future-turn leakage).
- `answer_understanding_examples.jsonl`: **`15,000` English doctor-question -> patient-response pairs**.
