# Patient-Language Medical NLP Annotation Guidelines
1. Annotate exact character offsets on redacted patient turns without expanding across punctuation boundaries.
2. Assign entity types strictly (`SYMPTOM`, `CLINICAL_SIGN`, `DISEASE`, `MEDICATION`, `ANATOMY`, `CLINICAL_MEASUREMENT`, `MEDICAL_PROCEDURE`).
3. Assign explicit `assertion` (`PRESENT`, `ABSENT`, `UNCERTAIN`, `UNKNOWN`), `temporality` (`CURRENT`, `HISTORICAL`, `HYPOTHETICAL`, `FUTURE`), and `experiencer` (`PATIENT`, `FAMILY_MEMBER`, `OTHER_PERSON`).
4. Primary annotators work independently on `blind_sheet_reviewer_a/b.csv` with model predictions hidden; disagreements go to third-party clinical adjudication.
