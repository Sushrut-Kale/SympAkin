# NER DATA PREPARATION REPORT (GOLD VS WEAK)

- **Gold Human-Annotated Corpus ([ner_gold.jsonl](../../nlp/data/standardized/ner_gold.jsonl)):** **`5,185` documents** (`4,392` MedMentions FULL + `793` NCBI Disease), preserving official splits (`train=3,018`, `calibration=210`, `validation=978`, `evaluation=979`).
- **Tagging Formats:** Character spans (`start`, `end`, `text` — `1` single misaligned edge skipped), tokenized **`BIO`**, and **`BIOES`**.
- **Gold Entity Counts (`86,524` clinical spans across 7 supported schema labels):**
  - `DISEASE`: `31,517` | `CLINICAL_SIGN`: `15,675` | `MEDICAL_PROCEDURE`: `15,512` | `MEDICATION`: `11,366` | `ANATOMY`: `9,694` | `SYMPTOM`: `1,886` | `CLINICAL_MEASUREMENT`: `874`.
  - Excluded non-clinical UMLS semantic types (genes, proteins, research activity, organisms): `292,908` spans logged in [NER_LABEL_MAPPING.csv](../../nlp/data/manifests/NER_LABEL_MAPPING.csv).
  - Schema labels `ALLERGY` and `RISK_FACTOR` have **`0` gold spans** locally and are NOT fabricated.
- **Weakly Supervised Patient Dialogue NER ([ner_weak.jsonl](../../nlp/data/standardized/ner_weak.jsonl)):** **`8,222` English patient utterances** (`13,008 SYMPTOM`, `336 DISEASE`), strictly separated from gold truth (`annotation_origin = LOCAL_WEAK_SUPERVISION_1.0.0`).
