# WEAK SUPERVISION ROOT CAUSE AUDIT (`F1 = 0.2207`)

Evaluated Scope: **`medmentions train+validation only (evaluation untouched)`** (`300` abstracts; independent `evaluation` split untouched).

| Error Taxonomy Category | Measured Metric / Count | Root Cause Confirmed |
| --- | --- | --- |
| Baseline A Exact Match (V4.0-A LF) | `TP=593`, `FP=3038`, `FN=1150` -> `P=0.1633`, `R=0.3402`, `F1=0.2207` | Naïve dictionary automaton + wrong `entity_type` defaults |
| Entity Detection Errors (`FP` unannotated in gold) | `2444` (`80.5%` of FPs) | Unfiltered UMLS Consumer Health Vocabulary nouns (`"cells"`, `"children"`, `"adult"`, `"behavior"`, `"acid"`, `"community"`, `"costs"`, `"diet"`) defaulted to `SYMPTOM`. |
| Entity Type Conflation (`SYMPTOM` vs `DISEASE`) | `496` `PRED:SYMPTOM_VS_GOLD:DISEASE` + `312` overlapping `CLINICAL_SIGN`/`MEDICATION`/`ANATOMY`/`MEDICAL_PROCEDURE` | `load_permitted_lexicon_automaton` defaulted CHV & HPO/HPOA terms to `SYMPTOM` without preserving disease vs symptom distinction. |
| Entity Boundary Overlaps | `282` partial overlaps (`relaxed_f1=0.3256`) | Dictionary phrases lacked PubMed multi-token modifiers (`"chronic Pseudomonas aeruginosa infection"` vs `"infection"`). |
| Missing `DISEASE` Lexicon Coverage (`FN`) | `1083` `DISEASE` FNs (`94.2%` of all FNs) | Original V4.0-A prototype omitted `disease_lexicon.parquet` (`182,734` entries). |
