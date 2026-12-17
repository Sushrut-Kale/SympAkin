# Final Data Acquisition, Verification, Standardization, and Integration Report

**Generated:** 2026-12-17T22:08:11Z

> [!IMPORTANT]
> This repository is built strictly for research into adaptive symptom assessment, sequential medical questioning, and differential diagnosis. It is **not** clinically validated and must **not** be used for autonomous medical diagnosis.

## 1. Executive Summary Metrics (Observed from Pipeline Outputs)

| Metric | Observed Value |
|---|---|
| Total dataset mentions discovered | 203 |
| Total unique canonical sources | 147 |
| Total duplicate aliases | 1 |
| Total verified datasets | 147 |
| Total successfully downloaded & verified datasets | 96 |
| Total partially downloaded datasets | 0 |
| Total credentialed / auth / license-gated datasets | 31 |
| Total unavailable sources | 6 |
| Total datasets requiring manual action | 8 |
| Total metadata-only / non-downloadable tools | 5 |
| Total datasets extracted & profiled | 96 |
| Total downloaded bytes | 20,065,962,080 (18.69 GiB) |
| Total extracted bytes | 27,390,140,384 (25.51 GiB) |
| Total original profiled records | 87,327,110 |
| Total standardized/integrated records | 45,102,607 |
| Total unique normalized diseases | 51,310 |
| Total unique normalized symptoms | 26,965 |
| Total disease-symptom relationships | 1,011,336 |
| Total patient records | 1,726,462 |
| Total clinical encounters | 1,726,462 |
| Total medical questions | 364,564 |
| Total question-answer records | 261,524 |
| Total consultation dialogues | 880,345 |
| Total differential diagnosis records | 11,872,802 |
| Total explicit positive patient evidence | 26,080,783 |
| Total explicit negative patient evidence | 147,213 |
| Total unknown/uncertain patient evidence | 0 |
| Total KB explicit excluded (negative) relations | 4,583 |
| Total triage records | 131,672 |
| Total risk factor / adverse event records | 263,233 |
| Total prevalence / indicator records | 3,099 |
| Total ontology mappings attempted | 63,214 |
| Total quarantined records (unverified tier) | 1,633,973 |

## 2. Integrated Output Distribution by Licensing Tier

| Table | Unrestricted | Research-Only | Unverified Quarantine |
|---|---:|---:|---:|
| `diseases.parquet` | 36,238 | 36,517 | 768 |
| `symptoms.parquet` | 10,956 | 46,074 | 1,265 |
| `disease_symptom_relations.parquet` | 117,805 | 886,403 | 7,128 |
| `patients.parquet` | 1,308,171 | 303,292 | 114,999 |
| `encounters.parquet` | 1,308,171 | 303,292 | 114,999 |
| `patient_evidence.parquet` | 25,812,805 | 25,512 | 389,679 |
| `questions.parquet` | 282,545 | 11 | 82,008 |
| `question_answers.parquet` | 182,728 | 0 | 78,796 |
| `differential_diagnoses.parquet` | 11,864,708 | 8,094 | 0 |
| `risk_factors.parquet` | 100,000 | 163,233 | 0 |
| `triage_evidence.parquet` | 49 | 131,623 | 0 |
| `disease_prevalence.parquet` | 3,099 | 0 | 0 |
| `medical_entity_mappings.parquet` | 179,524 | 46,833 | 1,910 |
| `record_provenance.parquet` | 6,358 | 251,531 | 91 |
| `anatomy_uberon.parquet` | 15,047 | 0 | 0 |
| `clinical_dialogues.jsonl` | 13,664 | 24,351 | 842,330 |

## 3. Remaining Data Gaps & Blockers

1. **Missing Pasted Input Files:** `Pasted text(1).txt`, `Pasted text (2).txt`, and `Pasted text (3).txt` were not attached or present on disk; documented in `00_source_research/source_references/missing_input_documents.md`.
2. **PhysioNet Credentialed Clinical Data (21 datasets):** MIMIC-IV, MIMIC-IV-ED, MIMIC-IV-Note, MIMIC-III, eICU-CRD, HiRID, MIETIC, DiReCT, SDBench, TriageSim, ShARe/CLEF, PatientSim, AmsterdamUMCdb, n2c2, i2b2 require user credentialing and DUA acceptance.
3. **Gated / Registration-Required Sources (10 datasets):** Hugging Face gated (`DiseaseMatcher`, `Eka Care Clinical Note Generation`), DisGeNET, NFHS/DHS, OMIM, UMLS, SNOMED CT, DrugBank, GBD 2023.
4. **Evidence Gaps:** No open unrestricted dataset provides real clinical English/Indian multi-turn Q&A consultations with confirmed diagnoses and calibrated primary-care symptom probabilities.