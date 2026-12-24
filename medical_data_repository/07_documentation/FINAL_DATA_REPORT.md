# Final Data Acquisition, Verification, Standardization, and Integration Report

**Generated:** 2026-12-24T13:07:30Z

> [!IMPORTANT]
> This repository is built strictly for research into adaptive symptom assessment, sequential medical questioning, and differential diagnosis. It is **not** clinically validated and must **not** be used for autonomous medical diagnosis.

## 1. Executive Summary Metrics (Observed from Pipeline Outputs)

| Metric | Observed Value |
|---|---|
| Total dataset mentions discovered | 203 |
| Total unique canonical sources | 147 |
| Total duplicate aliases | 1 |
| Total verified datasets | 147 |
| Total successfully downloaded & verified datasets | 102 |
| Total partially downloaded datasets | 1 |
| Total credentialed / auth / license-gated datasets | 31 |
| Total unavailable sources | 4 |
| Total datasets requiring manual action | 3 |
| Total metadata-only / non-downloadable tools | 5 |
| Total datasets extracted & profiled | 103 |
| Total downloaded bytes | 20,131,559,775 (18.75 GiB) |
| Total extracted bytes | 27,788,867,878 (25.88 GiB) |
| Total original profiled records | 87,589,743 |
| Total standardized/integrated records | 47,673,054 |
| Total unique normalized diseases | 153,591 |
| Total unique normalized symptoms | 27,419 |
| Total disease-symptom relationships | 1,136,252 |
| Total patient records | 1,963,739 |
| Total clinical encounters | 1,963,739 |
| Total medical questions | 372,431 |
| Total question-answer records | 277,086 |
| Total consultation dialogues | 1,109,816 |
| Total differential diagnosis records | 11,872,802 |
| Total explicit positive patient evidence | 27,264,219 |
| Total explicit negative patient evidence | 264,071 |
| Total unknown/uncertain patient evidence | 8,086 |
| Total KB explicit excluded (negative) relations | 5,332 |
| Total triage records | 142,212 |
| Total risk factor / adverse event records | 300,531 |
| Total prevalence / indicator records | 3,099 |
| Total ontology mappings attempted | 737,389 |
| Total quarantined records (unverified tier) | 3,405,649 |

## 2. Integrated Output Distribution by Licensing Tier

| Table | Unrestricted | Research-Only | Unverified Quarantine |
|---|---:|---:|---:|
| `anatomy_uberon.parquet` | 15,047 | 0 | 0 |
| `clinical_dialogues.jsonl` | 13,664 | 28,702 | 1,067,450 |
| `differential_diagnoses.parquet` | 11,864,708 | 8,094 | 0 |
| `disease_prevalence.parquet` | 3,099 | 0 | 0 |
| `disease_symptom_relations.parquet` | 238,911 | 886,403 | 10,938 |
| `diseases.parquet` | 58,233 | 124,501 | 777 |
| `encounters.parquet` | 1,344,417 | 305,406 | 313,916 |
| `medical_entity_mappings.parquet` | 379,274 | 356,205 | 1,910 |
| `patient_evidence.parquet` | 25,984,885 | 31,693 | 1,519,798 |
| `patients.parquet` | 1,344,417 | 305,406 | 313,916 |
| `question_answers.parquet` | 182,728 | 8,241 | 86,117 |
| `questions.parquet` | 282,669 | 433 | 89,329 |
| `record_provenance.parquet` | 41,871,391 | 2,396,014 | 3,405,649 |
| `risk_factors.parquet` | 137,298 | 163,233 | 0 |
| `symptoms.parquet` | 11,452 | 46,074 | 1,498 |
| `triage_evidence.parquet` | 10,589 | 131,623 | 0 |

## 3. Remaining Data Gaps & Blockers

1. **Missing Pasted Input Files:** `Pasted text(1).txt`, `Pasted text (2).txt`, and `Pasted text (3).txt` were not attached or present on disk; documented in `00_source_research/source_references/missing_input_documents.md`.
2. **PhysioNet Credentialed Clinical Data (21 datasets):** MIMIC-IV, MIMIC-IV-ED, MIMIC-IV-Note, MIMIC-III, eICU-CRD, HiRID, MIETIC, DiReCT, SDBench, TriageSim, ShARe/CLEF, PatientSim, AmsterdamUMCdb, n2c2, i2b2 require user credentialing and DUA acceptance.
3. **Gated / Registration-Required Sources (10 datasets):** Hugging Face gated (`DiseaseMatcher`, `Eka Care Clinical Note Generation`), DisGeNET, NFHS/DHS, OMIM, UMLS, SNOMED CT, DrugBank, GBD 2023.
4. **Evidence Gaps:** No open unrestricted dataset provides real clinical English/Indian multi-turn Q&A consultations with confirmed diagnoses and calibrated primary-care symptom probabilities.