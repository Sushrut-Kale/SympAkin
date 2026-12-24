# PATIENT-FACING QUESTION BANK VALIDATION REPORT

Outputs: [patient_question_bank.parquet](../../nlp/data/standardized/patient_question_bank.parquet) & [ddxplus_question_mapping.parquet](../../nlp/data/standardized/ddxplus_question_mapping.parquet)

- **Total Inspected:** **`33,509`** patient-facing questions (`en=11,216`, `zh=22,284`, `mixed=9`; `126` duplicate strings flagged).
- **Subtype Breakdown:** `BINARY` (`31,789`), `DURATION` (`774`), `SAFETY` (`421`), `ANATOMICAL` (`327`), `FREQUENCY` (`125`), `SEVERITY` (`53`), `CATEGORICAL` (`14`), `MULTI_SELECT` (`2`), `CLARIFICATION` (`4`).
- **DDXPlus Mapping:** `223` official DDXPlus evidence schemas mapped (`confidence=1.0`, zero forced unmapped research questions). Not all `33,509` questions are clinically reviewed.
