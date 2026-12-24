# LANGUAGE DISTRIBUTION & SEPARATION REPORT

Initial V4.0 Training Scope: **`English (en)` only**. Non-English (`zh`, `hi`, `mr`, `bn`) and `mixed` texts are isolated without external translation APIs.

| Corpus | Total Records | English (`en`) | Chinese (`zh`) | Mixed / Other | Handling Policy |
| --- | --- | --- | --- | --- | --- |
| Permitted Conversations (`conversations.parquet`) | `40,468` | `16,120` | `24,348` | `0` | Only `en` passed to V4.0 weak supervision & dialogue context exports. |
| Permitted Dialogue Turns (`dialogue_turns.parquet`) | `925,267` | `312,864` | `611,687` | `716` | `zh` (`611,687` turns) preserved cleanly in `dialogue_turns.parquet` for multilingual phases. |
| Patient-Facing Question Bank (`patient_question_bank.parquet`) | `33,509` | `11,216` | `22,284` | `9` | Only `en` exported to `training/question_understanding/`. |
| Gold NER (`ner_gold.jsonl`) | `5,185` | `5,185` | `0` | `0` | English biomedical abstracts only. |

**Limitations:** Deterministic Unicode script ratios cannot distinguish Romanized Hindi/Marathi written in ASCII Latin from informal English without future fastText/token language modeling; flagged under language heuristics.
