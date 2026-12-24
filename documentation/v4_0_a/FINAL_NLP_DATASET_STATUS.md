# FINAL NLP DATASET STATUS (SYMPAKIN V4.0-A)

**Classification:** **`NLP DATASETS READY WITH DOCUMENTED LIMITATIONS`**  
**Frozen Snapshot ID:** `SYMPAKIN_NLP_DATA_V4_0_A` (`117` SHA256-verified files, `366.11 MB`; `nlp/` total `366.38 MB`)

| Metric | Measured Result |
| --- | --- |
| Sources Audited / Compatible & Accepted / Restricted or Quarantined | `147` / `51` / `96` |
| Gold NER (`ner_gold.jsonl`) | `5,185` docs, `86,524` spans across `7` schema labels (`0` alignment errors) |
| Weak Patient NER (`ner_weak.jsonl`) | `8,222` English patient utterances (`13,008 SYMPTOM`, `336 DISEASE`) |
| Terminology Dictionaries (`nlp/data/terminology/`) | `57,526` symptoms, `182,734` diseases, `15,047` anatomy, `167,653` consumer terms (`9,111` CADEC + `158,515` CHV), `1,098` abbrs, `18,529` ambiguous |
| Semantic Matching Pairs (`nlp/data/semantic_pairs/`) | `36,316` positives, `1,651` hard negatives, `25,000` negatives, `5,005` ambiguous (`0` contradictions) |
| Dialogues & Turns (`nlp/data/dialogue/`) | `40,468` convs, `925,267` turns (`en=312,864`, `zh=611,687`; `197` PII quarantined) |
| Question Bank & DDXPlus Mapping | `33,509` questions (`en=11,216`) + `223` DDXPlus evidences |
| Automated Tests (`pytest`) | `31 passed, 0 failed, 0 skipped` (`7` V4.0-A NLP + `24` V3.1 ML/backend) |
