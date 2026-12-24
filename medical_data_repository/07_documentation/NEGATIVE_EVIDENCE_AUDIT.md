# NEGATIVE EVIDENCE & PRESENCE SEMANTICS AUDIT (TASK 6)

Generated: `2026-12-24T13:10:29Z`

## 1. Global Separation Principle

- **Patient-reported / Clinical `ABSENT` observations:** `264,071` across `1,538` diseases and `3,401` symptoms.
- **Knowledge-base `EXCLUDED_PHENOTYPE` (`0%`):** `5,332` across `1,355` diseases and `725` symptoms.

## 2. DDXPlus Evidence Definition Inspection (`release_evidences.json`)

- Total definitions inspected: `223`
- By data type: `{"B": 208, "M": 5, "C": 10}`
- Evidences with `default_value=0`: `214`
- **ETL Safeguard:** Simulator unlisted binary `0` defaults are NOT materialized as patient-reported `ABSENT` rows, preserving exact distinction between verified clinical negations and simulator defaults.

## 3. Patient Evidence Breakdown by Tier, Dataset & Presence Status

| Tier | Dataset | PRESENT | ABSENT | UNCERTAIN | UNKNOWN |
| --- | --- | --- | --- | --- | --- |
| unrestricted | ddxplus | 25559788 | 0 | 0 | 0 |
| unrestricted | namcs | 14526 | 0 | 0 | 0 |
| unrestricted | nhamcs | 39576 | 3103 | 0 | 0 |
| unrestricted | nhanes | 12271 | 102383 | 0 | 221 |
| unrestricted | phenopacket_store | 105804 | 147213 | 0 | 0 |
| research_only | mddial | 1563 | 3118 | 1500 | 0 |
| research_only | mimic_iv_ed_demo | 222 | 0 | 0 | 0 |
| research_only | scin | 25290 | 0 | 0 | 0 |
| unverified_quarantine | abhishekgodara_symptoms_to_diseases | 1081459 | 0 | 0 | 0 |
| unverified_quarantine | dxy | 2237 | 262 | 0 | 0 |
| unverified_quarantine | mz_10 | 23643 | 4275 | 6365 | 0 |
| unverified_quarantine | mz_4 | 8161 | 3717 | 0 | 0 |
| unverified_quarantine | nlice | 389679 | 0 | 0 | 0 |
