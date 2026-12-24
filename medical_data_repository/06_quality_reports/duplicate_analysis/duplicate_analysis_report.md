# Dataset Lineage & Duplication Report

## Empirical Schema & Source Overlaps Verified During Processing

- sympscan, abhishekgodara_symptoms_to_diseases, and dhivyeshrk_disease_symptom share identical binary symptom matrix schema (diseases, anxiety and nervousness, depression, ...).
- itachi9604_disease_symptom, kaushil268_disease_prediction, and sibamsamanta07_disease_symptom share identical 41-disease Kaggle symptom matrix schema (itching, skin_rash, ...).
- columbia_dskb Kaggle mirror contains augmented/resampled versions of Columbia DSKB.
- sully_open_clinical (clinical-scribe-kit) repackages ACI-Bench, PriMock57, Fareez OSCE, and MTS-Dialog.
- muzhi, mz_4, mz_10, dxy, and symcat_sd_90 are packaged together inside DISCOpen-MedBox-DialoDiagnosis.
- PrimeKG and Hetionet both integrate HPO/DOID/UBERON/HSDN edges; Hetionet DpS edges derive from HSDN literature co-occurrence.
- HOOM and Orphadata phenotypes derive from Orphanet and overlap HPO rare disease annotations (phenotype.hpoa).

## Documented Parent-Child & Duplicate Group Registry

| dataset_id | Name | parent_dataset_id | duplicate_group_id |
|---|---|---|---|
| `ddx_es` | DDX-ES | `ddxplus` | `NULL` |
| `symcat_sd_90` | SymCAT-SD-90 | `symcat` | `NULL` |
| `symcat_synthetic` | SymCAT Synthetic Medical Datasets | `symcat` | `NULL` |
| `nlice` | NLICE | `symcat` | `NULL` |
| `muzhi` | Muzhi (MZ) | `NULL` | `DG_MUZHI` |
| `mz_4` | MZ-4 | `muzhi` | `DG_MUZHI` |
| `mz_10` | MZ-10 | `muzhi` | `DG_MUZHI` |
| `imcs_21` | IMCS-21 | `muzhi` | `DG_MUZHI` |
| `indicmeddialog` | IndicMedDialog | `mddial` | `NULL` |
| `medaiddialog` | MedAidDialog | `mddial` | `NULL` |
| `mediq` | MediQ | `medqa` | `NULL` |
| `agentclinic` | AgentClinic | `medqa` | `NULL` |
| `patientsim` | PatientSim | `mimic_iv_ed` | `NULL` |
| `merlin_ddx` | MERLIN-DDx | `mimic_iv` | `NULL` |
| `semigran_45` | Semigran 45 clinical vignettes | `NULL` | `DG_SEMIGRAN` |
| `columbia_dskb` | Columbia Disease-Symptom Knowledge Base | `NULL` | `DG_COLUMBIA_DSKB` |
| `kaushil268_disease_prediction` | Disease Prediction Using Machine Learning by kaushil268 | `NULL` | `DG_COLUMBIA_DSKB` |
| `itachi9604_disease_symptom` | Disease Symptom Description Dataset | `NULL` | `DG_ITACHI9604` |
| `meddialog_en` | MedDialog English | `NULL` | `DG_MEDDIALOG` |
| `meddialog_cn` | MedDialog Chinese | `NULL` | `DG_MEDDIALOG` |
| `mts_dialog` | MTS-Dialog | `NULL` | `DG_MTS_DIALOG` |
| `mts_dialog_clinical_note` | MTS-Dialog Clinical Note | `mts_dialog` | `DG_MTS_DIALOG` |
| `aci_bench` | ACI-Bench | `NULL` | `DG_ROLEPLAY_CLINICAL` |
| `primock57` | PriMock57 | `NULL` | `DG_ROLEPLAY_CLINICAL` |
| `fareez_osce` | Fareez OSCE interviews | `NULL` | `DG_FAREZ_MEDITOD` |
| `meditod` | MediTOD | `fareez_osce` | `DG_FAREZ_MEDITOD` |
| `sully_open_clinical` | Sully Open Clinical Conversations | `NULL` | `DG_ROLEPLAY_CLINICAL` |
| `chatdoctor` | ChatDoctor | `NULL` | `DG_MEDDIALOG` |
| `healthcaremagic_100k` | HealthCareMagic-100k | `chatdoctor` | `DG_MEDDIALOG` |
| `icliniq_10k` | iCliniq-10k | `chatdoctor` | `DG_MEDDIALOG` |
| `notechat` | NoteChat | `pmc_patients` | `NULL` |
| `agbonnet_augmented_clinical_notes` | Augmented Clinical Notes by AGBonnet | `pmc_patients` | `NULL` |
| `mimic_iv` | MIMIC-IV | `NULL` | `DG_MIMIC_IV` |
| `mimic_iv_ed` | MIMIC-IV-ED | `mimic_iv` | `DG_MIMIC_IV` |
| `mimic_iv_ed_demo` | MIMIC-IV-ED Demo | `mimic_iv_ed` | `DG_MIMIC_IV` |
| `mimic_iv_note` | MIMIC-IV-Note | `mimic_iv` | `DG_MIMIC_IV` |
| `mimic_iii` | MIMIC-III | `NULL` | `DG_MIMIC_III` |
| `mimic_iii_notes` | MIMIC-III clinical notes | `mimic_iii` | `DG_MIMIC_III` |
| `mimic_iv_ext_cds` | MIMIC-IV-Ext Clinical Decision Support | `mimic_iv` | `DG_MIMIC_IV` |
| `mimic_iv_ext_rtd` | MIMIC-IV-Ext referral, triage and diagnosis | `mimic_iv` | `DG_MIMIC_IV` |
| `mimic_iv_ext_direct` | MIMIC-IV-Ext DiReCT | `mimic_iv` | `DG_MIMIC_IV` |
| `mimic_iv_ext_abdominal` | MIMIC-IV-Ext abdominal decision making | `mimic_iv` | `DG_MIMIC_IV` |
| `mimic_iv_ed_ext_triagesim` | MIMIC-IV-ED-Ext-TriageSim | `mimic_iv_ed` | `DG_TRIAGESIM` |
| `sdbench` | SDBench | `mimic_iv` | `DG_MIMIC_IV` |
| `mietic` | MIETIC | `mimic_iv_ed` | `DG_MIMIC_IV` |
| `triagesim` | TriageSim | `mimic_iv_ed_ext_triagesim` | `DG_TRIAGESIM` |
| `hoom` | HOOM | `orphadata_phenotypes` | `NULL` |
| `primekg_plus` | PrimeKG-Plus | `primekg` | `NULL` |
| `semigran_triage` | Semigran triage vignettes | `semigran_45` | `DG_SEMIGRAN` |
| `postzeun_patient_doctor` | Postzeun/Patient-Doctor | `fareez_osce` | `DG_FAREZ_MEDITOD` |
| `abhishekgodara_symptoms_to_diseases` | Symptoms to Diseases by abhishekgodara | `symcat` | `DG_SYMCAT_KAGGLE_CLONES` |
| `dhivyeshrk_disease_symptom` | Disease-Symptom Dataset by dhivyeshrk | `symcat` | `DG_SYMCAT_KAGGLE_CLONES` |
| `sympscan` | SympScan | `symcat` | `DG_SYMCAT_KAGGLE_CLONES` |
| `sibamsamanta07_disease_symptom` | Disease Symptom Prediction and Treatment Dataset by sibamsamanta07 | `itachi9604_disease_symptom` | `DG_ITACHI9604` |