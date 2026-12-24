# PATIENT-FACING ADAPTIVE QUESTION BANK REPORT (TASK 5)

Generated: `2026-12-18T17:55:30Z`

## 1. Overview & Separation

- **Dedicated Output Directory:** `05_integrated/adaptive_questioning_research/`
- **Total Patient-Facing Clinical Questions (`all_research`):** `33,509`
  - **Unrestricted Tier:** `10,684` (`ddxplus`, `pro_ctcae`, dialogue-derived `aci_bench`/`mts_dialog`/`fareez_osce`)
  - **Research-Only Tier:** `22,825` (`scin`, `mddial`, dialogue-derived `imcs_21`/`meddg`/`meditod`/`primock57`)
- **Excluded Non-Patient-Facing Questions Preserved Separately:** `371,651` (`excluded_non_patient_facing_questions.parquet`)

## 2. Classification Across 20 Required Clinical Categories

| Clinical Question Category | Count |
| --- | --- |
| Chief complaint | 461 |
| Symptom presence | 3,456 |
| Symptom absence | 32 |
| Symptom location | 200 |
| Pain severity | 314 |
| Pain characteristics | 264 |
| Symptom duration | 2,205 |
| Symptom onset | 628 |
| Symptom progression | 591 |
| Associated symptoms | 846 |
| Medical history | 938 |
| Family history | 325 |
| Medication history | 1,495 |
| Allergies | 440 |
| Risk factors | 1,108 |
| Exposure history | 149 |
| Travel history | 208 |
| Emergency warning signs | 111 |
| Demographics | 332 |
| Other clinically relevant questions | 19,406 |

## 3. Question Origins & Validation Statuses

| Source Dataset | Patient-Facing Questions |
| --- | --- |
| aci_bench | 604 |
| ddxplus | 223 |
| fareez_osce | 6,463 |
| imcs_21 | 5,804 |
| mddial | 422 |
| meddg | 16,492 |
| meditod | 96 |
| mts_dialog | 3,270 |
| pro_ctcae | 124 |
| scin | 11 |

| Validation Status | Count |
| --- | --- |
| CLINICALLY_VALIDATED_SOURCE_AUTHORED | 358 |
| CONVERSATION_DERIVED_UNVALIDATED | 32,729 |
| BENCHMARK_DIALOGUE_AUTHORED | 422 |

| Exclusion Reason (Preserved Separately) | Count |
| --- | --- |
| BIOMEDICAL_LITERATURE_QA | 101,000 |
| CONSUMER_MEDICAL_CONSULTATION_NARRATIVE | 7,321 |
| CONSUMER_MEDICAL_INFORMATION_QUERY | 50,718 |
| MEDICAL_CASE_REASONING_VIGNETTE | 14,697 |
| MEDICAL_EXAM_QUESTION | 116,743 |
| MEDICAL_EXAM_STIMULUS_VIGNETTE | 2,545 |
| OSCE_CASE_SCENARIO_STEM | 1,667 |
| PATIENT_CHIEF_COMPLAINT_NARRATIVE | 2,265 |
| SYNTHETIC_CASE_NARRATIVE | 74,695 |
