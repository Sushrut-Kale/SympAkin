# Final Medical Data Repository Audit Summary

**Classification:** **RESEARCH DATA READY WITH DOCUMENTED LIMITATIONS**

- **Dataset acquisition completion:** 96/147 (65.3%)
- **Standardization coverage of acquired datasets:** 70/96 (72.9%)
- **Total repository storage:** 55.95 GiB
- **Research-ready core tables (`05_integrated/research_ready_core/`):** `{"diseases.parquet": 72755, "symptoms.parquet": 48029, "disease_symptom_relations.parquet": 886403, "questions.parquet": 282556, "patient_evidence.parquet": 25838317, "question_answers.parquet": 182728, "differential_diagnoses.parquet": 11872802, "risk_factors.parquet": 263233, "triage_evidence.parquet": 131672, "prevalence.parquet": 3099, "record_provenance.parquet": 257859}`
- **Diseases supported by >=1 symptom relation (core):** 14,967 (`>=5`: 12,468, `>=10`: 10,062)
- **Diseases with usable conditional probability (core):** 5,747
- **Automated pytest result:** exit code `0`