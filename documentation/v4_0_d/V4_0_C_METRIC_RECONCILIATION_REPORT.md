# V4.0-C Metric Reconciliation Report
- NER selected (`0.6136` micro F1, `SYMPTOM F1 = 0.5754`): `exact_tp=9490`, `exact_fp=5725`, `exact_fn=6228`.
- Error taxonomy discrepancy (`5,727` vs `5,725` FP): 2-span difference between set-deduplicated `(start, end)` map in compute_ner_span_metrics (5,725 FP) and raw list iteration in compute_ner_error_taxonomy (5,727 FP); missed_fn=3,765 omits 1,912 partial-overlap and 556 type-confused gold spans already paired in mutual exclusion.
- Context/Dialogue limits: Assertion val set has only 121 cues (only 1 UNKNOWN cue -> macro-F1 highly sensitive to rare class), and dialogue val set (249 examples, 196 POS / 41 NEG / 12 UNC) uses weak labels rather than human clinician ground truth..
- Semantic hard negatives: `10/35` (`0.2857`).
