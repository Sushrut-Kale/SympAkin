# NUMERICAL RECONCILIATION REPORT (TASK 4)

Generated: `2026-12-18T17:55:30Z`

## 1. Physical Integrity Audit (`88 + 7 = 95` vs `96` -> V2 `103` Reconciled)

- **V1 Root Cause:** V1 ran `audit_physical_files.py` BEFORE `mesh` (`desc2026.gz` -> uncompressed `desc2026.xml`, 312.9 MB) was fixed, leaving `mesh` flagged alongside `7` datasets containing harmless 0-byte placeholders (`88 + 7 + 1 = 96`).
- **V2 Live Physical Audit (`102 DOWNLOADED_AND_VERIFIED + 1 PARTIALLY_DOWNLOADED = 103`):**
| Physical Audit Verdict | Dataset Count |
| --- | --- |
| ISSUES_FOUND | 8 |
| VERIFIED_MEDICAL_DATA_PRESENT | 95 |
  All remaining non-clean flags are harmless upstream 0-byte placeholder `.txt`/`.ann`/`.csv` files (`symcat_sd_90`, `muzhi`, `mz_4`, `mz_10`, `dxy`, `remedi`, `cadec`, `icd10`) plus the XML false positive on `medlineplus_genetics` (`<?xml` fixed in updated validator).

## 2. Disease-Symptom Relationship Counts Reconciled (`100%` Exact)

V1 appeared to differ (`1,003,686` vs `1,004,208`) because non-mutually-exclusive metric buckets (`conditional probabilities` vs `empirical frequencies` vs `graph weights`) overlapped while `DERIVED` (`Monarch`/`PrimeKG`/`Hetionet`) and `SYNTHETIC_PROBABILISTIC` (`ddxplus`) were printed inconsistently. Below is the **mutually exclusive `evidence_type` partition** across all **1,136,252** V2 integrated relationships:

| License Tier | Evidence Type (Mutually Exclusive) | Row Count |
| --- | --- | --- |
| unrestricted | CLINICIAN_CURATED_KNOWLEDGE | 238,023 |
| unrestricted | SYNTHETIC_PROBABILISTIC | 888 |
| research_only | CLINICIAN_CURATED_KNOWLEDGE | 300,304 |
| research_only | DERIVED | 571,755 |
| research_only | LITERATURE_MINED | 14,344 |
| unverified_quarantine | CLINICIAN_CURATED_KNOWLEDGE | 584 |
| unverified_quarantine | REAL_ONLINE_CONSULTATION | 1,198 |
| unverified_quarantine | SYNTHETIC_PROBABILISTIC | 2,612 |
| unverified_quarantine | UNKNOWN | 6,544 |

Non-mutually-exclusive quantitative field availability across tiers:
| Tier | Total Rows | Has P(S|D) | Has P(D|S) | Has Freq Category | Excluded (ABSENT) |
| --- | --- | --- | --- | --- | --- |
| unrestricted | 238,911 | 0 | 0 | 238,023 | 1,487 |
| research_only | 886,403 | 107,178 | 0 | 237,071 | 3,845 |
| unverified_quarantine | 10,938 | 1,183 | 599 | 0 | 0 |

## 3. Provenance Reconciliation (`257,889` -> `100.00%` Full Coverage)

- **V1 Root Cause:** `standardize_knowledge_bases.py` enforced `len(self.provenance) < 250_000` and DDXPlus/patient adapters did not emit row-level provenance rows for 44M+ patient/evidence/DDX rows.
- **V2 Resolution (`build_full_provenance.py`):** Every integrated Parquet row and JSONL dialogue across `unrestricted`, `research_only`, and `unverified_quarantine` now has an explicit provenance record:
  - **Total Integrated Non-Provenance Records:** `47,673,054`
  - **Total `record_provenance.parquet` Records:** `47,673,054`
  - **Coverage Ratio:** `100.0000%`

## 4. Patient Negative Evidence vs KB Exclusion Separation

- **Patient-level explicit `ABSENT` observations (`patient_evidence.parquet`):** `264,071` (`Phenopacket Store`, `SCIN`, `NHANES`, `MZ-10`, `MZ-4`, `Dxy`, `MDDial`, `NHAMCS pain=0`).
- **Knowledge-base `EXCLUDED` relationships (`disease_symptom_relations.parquet`):** `5,332` (`Orphadata 0% Excluded`, `HOOM Excluded`, `HPO NOT`, `PrimeKG phenotype absent`, `Monarch negated`).
- Kept **strictly separate** in both canonical tables and coverage reports.

## 5. Registry `(download_status, access_type)` Mutual Consistency

| (Download Status, Access Type) | Count |
| --- | --- |
| ('AUTHENTICATION_REQUIRED', 'REGISTRATION_REQUIRED') | 5 |
| ('CREDENTIALING_REQUIRED', 'CREDENTIALED') | 21 |
| ('DOWNLOADED_AND_VERIFIED', 'PUBLIC_OPEN') | 102 |
| ('DUPLICATE_ALIAS', 'PUBLIC_OPEN') | 1 |
| ('LICENSE_ACCEPTANCE_REQUIRED', 'LICENSE_REQUIRED') | 5 |
| ('MANUAL_ACTION_REQUIRED', 'PUBLIC_OPEN') | 3 |
| ('METADATA_ONLY', 'PUBLIC_OPEN') | 3 |
| ('NOT_A_DOWNLOADABLE_DATASET', 'PUBLIC_OPEN') | 2 |
| ('PARTIALLY_DOWNLOADED', 'PUBLIC_OPEN') | 1 |
| ('SOURCE_UNAVAILABLE', 'PUBLIC_OPEN') | 4 |

## 6. Row Counts Across Integrated Tiers & `research_ready_core`

| Tier | Table | Row Count |
| --- | --- | --- |
| unrestricted | anatomy_uberon.parquet | 15,047 |
| unrestricted | clinical_dialogues.jsonl | 13,664 |
| unrestricted | differential_diagnoses.parquet | 11,864,708 |
| unrestricted | disease_prevalence.parquet | 3,099 |
| unrestricted | disease_symptom_relations.parquet | 238,911 |
| unrestricted | diseases.parquet | 58,233 |
| unrestricted | encounters.parquet | 1,344,417 |
| unrestricted | medical_entity_mappings.parquet | 379,274 |
| unrestricted | patient_evidence.parquet | 25,984,885 |
| unrestricted | patients.parquet | 1,344,417 |
| unrestricted | question_answers.parquet | 182,728 |
| unrestricted | questions.parquet | 282,669 |
| unrestricted | record_provenance.parquet | 41,871,391 |
| unrestricted | risk_factors.parquet | 137,298 |
| unrestricted | symptoms.parquet | 11,452 |
| unrestricted | triage_evidence.parquet | 10,589 |
| research_only | clinical_dialogues.jsonl | 28,702 |
| research_only | differential_diagnoses.parquet | 8,094 |
| research_only | disease_symptom_relations.parquet | 886,403 |
| research_only | diseases.parquet | 124,501 |
| research_only | encounters.parquet | 305,406 |
| research_only | medical_entity_mappings.parquet | 356,205 |
| research_only | patient_evidence.parquet | 31,693 |
| research_only | patients.parquet | 305,406 |
| research_only | question_answers.parquet | 8,241 |
| research_only | questions.parquet | 433 |
| research_only | record_provenance.parquet | 2,396,014 |
| research_only | risk_factors.parquet | 163,233 |
| research_only | symptoms.parquet | 46,074 |
| research_only | triage_evidence.parquet | 131,623 |
| unverified_quarantine | clinical_dialogues.jsonl | 1,067,450 |
| unverified_quarantine | disease_symptom_relations.parquet | 10,938 |
| unverified_quarantine | diseases.parquet | 777 |
| unverified_quarantine | encounters.parquet | 313,916 |
| unverified_quarantine | medical_entity_mappings.parquet | 1,910 |
| unverified_quarantine | patient_evidence.parquet | 1,519,798 |
| unverified_quarantine | patients.parquet | 313,916 |
| unverified_quarantine | question_answers.parquet | 86,117 |
| unverified_quarantine | questions.parquet | 89,329 |
| unverified_quarantine | record_provenance.parquet | 3,405,649 |
| unverified_quarantine | symptoms.parquet | 1,498 |

**Research-Ready Core (`05_integrated/research_ready_core/`):**
| Core File | Row Count |
| --- | --- |
| differential_diagnoses.parquet | 11,872,802 |
| disease_research_eligibility.parquet | 153,348 |
| disease_symptom_relations.parquet | 1,125,314 |
| diseases.parquet | 182,734 |
| patient_evidence.parquet | 26,016,578 |
| prevalence.parquet | 3,099 |
| question_answers.parquet | 190,969 |
| questions.parquet | 283,102 |
| record_provenance.parquet | 44,267,405 |
| risk_factors.parquet | 300,531 |
| symptoms.parquet | 57,526 |
| triage_evidence.parquet | 142,212 |
