# MEDICAL NLP ANNOTATION SCHEMA & GUIDELINES (V1.0.0)

Authoritative Schema: [annotation_schema.yaml](../../nlp/configs/annotation_schema.yaml)

## 1. Entity, Attribute & Context Separation
1. **Medical Entities (`9` Schema Types):** `SYMPTOM`, `CLINICAL_SIGN`, `DISEASE`, `MEDICATION`, `ALLERGY`, `ANATOMY`, `CLINICAL_MEASUREMENT`, `MEDICAL_PROCEDURE`, `RISK_FACTOR`. Never collapse distinct medications, anatomy, or lab tests into `SYMPTOM`.
2. **Clinical Attributes (`12` Modifiers):** `SEVERITY`, `DURATION`, `FREQUENCY`, `ONSET`, `TEMPORAL_EXPRESSION`, `TRIGGER`, `RELIEVING_FACTOR`, `AGGRAVATING_FACTOR`, `LATERALITY`, `ANATOMICAL_LOCATION`, `MEASUREMENT_VALUE`, `MEASUREMENT_UNIT`. Attributes link to their specific governing entity span via `HAS_ATTRIBUTE` relations inside the same clause.
3. **Contextual Assertions (`6 x 5 x 4` orthogonal matrix):**
   - **Assertion (`6`):** `PRESENT`, `ABSENT`, `UNCERTAIN`, `UNKNOWN`, `NOT_ASKED`, `NOT_APPLICABLE`.
   - **Temporality (`5`):** `CURRENT`, `HISTORICAL`, `FUTURE`, `HYPOTHETICAL`, `UNKNOWN`.
   - **Experiencer (`4`):** `PATIENT`, `FAMILY_MEMBER`, `OTHER_PERSON`, `UNKNOWN`.

## 2. Mandatory Semantic Guardrails
- Historical resolved symptoms (*"I had a fever last year"*) stay `HISTORICAL` — never mapped directly to `CURRENT` positive symptom evidence.
- Family history (*"My father has diabetes"*) stays `FAMILY_MEMBER` — never assigned as patient diagnosis.
- Hypothetical questions (*"If I develop a fever..."*) resolve to `HYPOTHETICAL` + `UNKNOWN` assertion.
