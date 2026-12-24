# CLINICAL ATTRIBUTE & RELATION DATA REPORT

Output: [clinical_attribute_annotations.jsonl](../../nlp/data/standardized/clinical_attribute_annotations.jsonl) (`890` records)

- **Extracted Modifier Spans Linked to Specific Governing Symptoms (`HAS_ATTRIBUTE` / `HAS_UNIT`):**
  - `LATERALITY`: `674` | `SEVERITY`: `164` | `FREQUENCY`: `130` | `DURATION`: `74` | `ONSET`: `42` | `TRIGGER`: `20` | `RELIEVING_FACTOR`: `6` | `MEASUREMENT_VALUE/UNIT`: `1`.
- **Clause Isolation Enforced:** `"I have had a headache for 3 days and a cough since yesterday"` binds `"for 3 days"` strictly to `headache` and `"since yesterday"` strictly to `cough` (verified automatically by `test_negation_historical_family_hypothetical_and_attribute_binding`).
