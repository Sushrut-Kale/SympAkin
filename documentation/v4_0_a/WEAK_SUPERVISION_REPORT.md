# LOCAL WEAK SUPERVISION & LABELING FUNCTION REPORT

Labeling Functions Module: [labeling_functions.py](../../nlp/annotation/labeling_functions.py) (`LF_VERSION = 1.0.0` — offline deterministic rules & lexicons only; ZERO external LLMs or disease-predictor leakage).

- **Permitted English Unique Patient Turns Evaluated:** `20,650` unique patient turns (`8,222` yielded `>= 1` entity span; `12,428` abstained cleanly with `0` hits; `160` negation-vs-uncertainty conflicts flagged).
- **Measured Agreement vs MedMentions Gold Abstracts (`300` docs):**
  - Exact Span TP: `593`, FP: `3038`, FN: `1150` -> **Precision `0.1633`**, **Recall `0.3402`**, **F1 `0.2207`**.
  - Demonstrates empirically why raw dictionary LFs cannot substitute for gold human annotations and are strictly isolated under `annotation_origin = LOCAL_WEAK_SUPERVISION`.
