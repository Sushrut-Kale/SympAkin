# Canonical Medical Data Repository — Data Dictionary

All standardized Parquet tables reside in `04_standardized/` and license-partitioned exports in `05_integrated/{unrestricted,research_only,unverified_quarantine}/`.

## Presence Status Vocabulary (`presence_status`)
- `PRESENT`: Explicitly affirmed or observed positive symptom/finding.
- `ABSENT`: Explicitly denied, excluded (`NOT` qualifier in HPO, `Excluded (0%)` in Orphadata, `excluded: true` in Phenopackets, `NO` in SCIN).
- `UNKNOWN`: Not reported or binary zero in unverified matrix without documented negation semantics.
- `UNCERTAIN`: Explicitly marked uncertain/ambiguous by annotator.
- `NOT_ASKED`: Question not asked during encounter.
- `NOT_APPLICABLE`: Sex/age-restricted or structurally inapplicable finding.

## Canonical Tables
1. `diseases.parquet` (22 columns): normalized disease entities, ICD-10/ICD-11/SNOMED/UMLS/MONDO/DOID/ORPHA IDs, confidence, provenance.
2. `symptoms.parquet` (19 columns): normalized symptoms/phenotypes, HPO/SNOMED/UMLS/MeSH IDs, severity scales.
3. `disease_symptom_relations.parquet` (32 columns): preserves exact mathematical semantics (`P_SYMPTOM_GIVEN_DISEASE`, `FREQUENCY_BAND`, `LITERATURE_COOCCURRENCE_TFIDF`, `GRAPH_EDGE_BINARY`, etc.).
4. `patients.parquet` & `encounters.parquet` (25 columns): patient/encounter demographics, chief complaints, vitals, diagnoses, `data_origin`, `original_split`.
5. `patient_evidence.parquet` (22 columns): patient-level positive/negative/unknown evidence with severity, duration, pain location/character.
6. `questions.parquet` (18 columns) & `question_answers.parquet` (17 columns): authored questionnaires and QA benchmarks.
7. `clinical_dialogues.jsonl`: normalized multi-turn conversations with turn-level speaker, text, explicit positive/negative/uncertain symptoms.
8. `differential_diagnoses.parquet` (16 columns): ranked candidate diagnoses preserving synthetic/clinician/billing score origin.
9. `risk_factors.parquet` (13 columns): drug-induced adverse events (SIDER) and risk associations.
10. `triage_evidence.parquet` (13 columns): source-grounded triage levels (ESI, BODHI-S, SYNAPSE, Semigran).
11. `disease_prevalence.parquet` (16 columns): WHO GHO indicators and epidemiological records.
12. `medical_entity_mappings.parquet` (13 columns): staged terminology crosswalks and unresolved terms.
13. `record_provenance.parquet` (13 columns): full row-level hash, source file, transformation ID, and license lineage.