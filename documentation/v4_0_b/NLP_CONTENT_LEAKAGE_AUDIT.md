# CONTENT-LEVEL DUPLICATE & LEAKAGE AUDIT

Inspected `59,820` unique English SHA256 turn hashes in `dialogue_turns.parquet` and all `5,185` gold NER abstracts:
- **Gold NER Exact Abstract Overlap (`train` vs `evaluation`):** **`0`**.
- **Dialogue Turn Duplicates (`415,294` flagged in V4.0-A):**
  - Short generic responses (`<= 4` words, e.g. `"Yes."`, `"No."`): `616` hashes recur across `train` and `evaluation` cleanly.
  - Substantive multi-word utterances (`> 4` words): **`2,555` hashes** overlap between `train` and `evaluation` — caused by templated OSCE/doctor questions (`"Have you had any other surgeries in the past?"`, `"Are you right handed or left handed?"`) and `mts_dialog` back-translation augmentation splits (`EN-FR-EN`, `EN-ES-EN`).
- **Mandate Documented:** Any future supervised dialogue classification/generation benchmark must group by `original_transcript_family` / deduplicate on `text_sha256` before scoring (`V4.0-A` frozen snapshot preserved untouched).
