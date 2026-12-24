# BENCHMARK LEAKAGE & DATASET LINEAGE REPORT

Generated: `2026-12-18T17:55:30Z`

## 1. Preserved Native Train / Val / Test Splits

| Dataset ID | Original Split | Patient Rows | Distinct Original Patient IDs |
| --- | --- | --- | --- |
| ddxplus | train | 1,025,602 | 1,025,602 |
| ddxplus | test | 134,529 | 134,529 |
| ddxplus | validate | 132,448 | 132,448 |
| mddial | test | 235 | 235 |
| mddial | train | 1,879 | 1,879 |
| mz_10 | test | 811 | 811 |
| mz_10 | train | 3,305 | 3,305 |
| dxy | train | 423 | 423 |
| dxy | test | 104 | 104 |

## 2. Independent Held-Out Evaluation Collection (`05_integrated/research_collections/08_independent_evaluation_benchmarks/`)

| Benchmark File | Row Count |
| --- | --- |
| ddxplus_heldout_test_patients_unrestricted.parquet | 134,529 |
| semigran_45_vignettes_eval_unrestricted.parquet | 45 |
| phenopacket_store_clinical_eval_unrestricted.parquet | 11,457 |
| mimic_iv_ed_demo_eval_research_only.parquet | 222 |
| scin_dermatology_eval_research_only.parquet | 5,033 |
| mddial_heldout_test_research_only.parquet | 235 |
| mz10_heldout_test_quarantine.parquet | 811 |

## 3. Documented Duplicate & Derivative Lineage Groups (54 registry links)

- **Roleplay / Dialogue Compilation:** `sully_open_clinical` repackages `aci_bench`, `primock57`, `fareez_osce`, `mts_dialog`; `postzeun_patient_doctor` repackages `fareez_osce` (`DG_FAREZ_MEDITOD`).
- **OpenMedicalChatBox Umbrella:** `muzhi`, `mz_4`, `mz_10`, `dxy`, `symcat_sd_90` share source clone (`DG_MUZHI`).
- **Synthetic Matrix Clones:** `sympscan`, `abhishekgodara_symptoms_to_diseases`, `dhivyeshrk_disease_symptom` share 377-symptom schema (`DG_SYMCAT_KAGGLE_CLONES`); `itachi9604`, `kaushil268`, `sibamsamanta07` share 41-disease schema (`DG_ITACHI9604`).
- **Biomedical KGs:** `PrimeKG` and `Hetionet` share HPO/DOID/UBERON/HSDN (`DpS`) edges; `HOOM` and `Orphadata` share Orphanet HPO phenotypes.
