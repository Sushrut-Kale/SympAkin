# Final Medical Data Repository Audit Summary

**Classification:** **RESEARCH DATA READY WITH DOCUMENTED LIMITATIONS**

- **Dataset acquisition completion:** 96/147 (65.3%)
- **Standardization coverage of acquired datasets:** 70/96 (72.9%)
- **Total repository storage:** 55.96 GiB
- **Research-ready core tables (`05_integrated/research_ready_core/`):** `{"diseases.parquet": 72755, "symptoms.parquet": 57030, "disease_symptom_relations.parquet": 1004208, "questions.parquet": 282556, "patient_evidence.parquet": 25838317, "question_answers.parquet": 182728, "differential_diagnoses.parquet": 11872802, "risk_factors.parquet": 263233, "triage_evidence.parquet": 131672, "prevalence.parquet": 3099, "record_provenance.parquet": 257889}`
- **Diseases supported by >=1 symptom relation (core):** 15,674 (`>=5`: 13,154, `>=10`: 10,676)
- **Diseases with usable conditional probability (core):** 5,747
- **Automated pytest result:** exit code `0`