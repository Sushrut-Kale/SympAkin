# CLASS BALANCE & COVERAGE DISTRIBUTION REPORT

- **Gold NER Skew:** Dominated by `DISEASE` (`31,517`), `CLINICAL_SIGN` (`15,675`), `MEDICAL_PROCEDURE` (`15,512`), `MEDICATION` (`11,366`), and `ANATOMY` (`9,694`), while `SYMPTOM` has `1,886` gold spans and `CLINICAL_MEASUREMENT` has `874` gold spans; `ALLERGY` and `RISK_FACTOR` have `0` gold spans.
- **Weak Patient NER Skew:** Dominated by `SYMPTOM` (`13,008`) vs `DISEASE` (`336`), `CURRENT` temporality (`12,946`) vs `HISTORICAL` (`413`), and `PATIENT` experiencer (`12,583`) vs `FAMILY_MEMBER` (`712`) / `OTHER_PERSON` (`77`).
- **Implication for V4.0 Training:** Evaluation partitions are NEVER oversampled or synthetically rebalanced. Future V4.0 training should use class-weighted loss / focal loss or multi-task domain adaptation rather than fabricating records.
