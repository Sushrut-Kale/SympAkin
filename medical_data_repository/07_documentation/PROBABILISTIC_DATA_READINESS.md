# PROBABILISTIC DATA READINESS REPORT

Generated: `2026-12-24T13:10:29Z`

## Dedicated Source-Aware Probabilistic & Association Collections

All probabilistic data is stored in strictly source-separated Parquet partitions inside `05_integrated/research_collections/02_probabilistic_ddx/` so incompatible populations (e.g., DDXPlus Canadian synthetic simulator vs Orphanet/HOOM rare disease HPO frequencies vs Bodhi clinical EHR/KB weights vs Dxy/MZ-4 online Chinese pediatric corpus) are NEVER blended into a single uncalibrated probability score.

| Tier | Dataset | Evidence Origin | Probability / Weight Semantics | Rows | Has P(S|D) | Has Freq Band |
| --- | --- | --- | --- | --- | --- | --- |
| unrestricted | hoom | CLINICIAN_CURATED_KNOWLEDGE | None | 121,106 | 0 | 121,106 |
| unrestricted | orphadata_phenotypes | CLINICIAN_CURATED_KNOWLEDGE | FREQUENCY_BAND | 116,917 | 0 | 116,917 |
| unrestricted | ddxplus | SYNTHETIC_PROBABILISTIC | NONE | 888 | 0 | 0 |
| research_only | primekg | DERIVED | GRAPH_EDGE_BINARY | 303,020 | 0 | 0 |
| research_only | monarch_initiative | DERIVED | KG_EDGE_CURATED | 268,735 | 0 | 0 |
| research_only | hpo_phenotype_hpoa | CLINICIAN_CURATED_KNOWLEDGE | HPO_FREQUENCY_TERM | 182,774 | 0 | 119,541 |
| research_only | hpo_phenotype_hpoa | CLINICIAN_CURATED_KNOWLEDGE | EMPIRICAL_CASE_SERIES_RATIO | 107,178 | 107,178 | 107,178 |
| research_only | hsdn | LITERATURE_MINED | LITERATURE_COOCCURRENCE_TFIDF | 10,465 | 0 | 0 |
| research_only | bodhi_s | CLINICIAN_CURATED_KNOWLEDGE | CONSENSUS_LIKELIHOOD_CATEGORY | 10,352 | 0 | 10,352 |
| research_only | hetionet | LITERATURE_MINED | GRAPH_EDGE_BINARY | 3,357 | 0 | 0 |
| research_only | bangla_disease_symptom | LITERATURE_MINED | DATASET_RECORD_FREQUENCY_NOT_POPULATION_PROBABILITY | 522 | 0 | 0 |
| unverified_quarantine | abhishekgodara_symptoms_to_diseases | SYNTHETIC_PROBABILISTIC | SYNTHETIC_SAMPLE_PROPORTION | 2,612 | 0 | 0 |
| unverified_quarantine | dhivyeshrk_disease_symptom | UNKNOWN | SYNTHETIC_OR_KAGGLE_SAMPLE_PROPORTION | 2,226 | 0 | 0 |
| unverified_quarantine | columbia_dskb | UNKNOWN | SYNTHETIC_OR_KAGGLE_SAMPLE_PROPORTION | 1,891 | 0 | 0 |
| unverified_quarantine | sympscan | UNKNOWN | SYNTHETIC_OR_KAGGLE_SAMPLE_PROPORTION | 1,139 | 0 | 0 |
| unverified_quarantine | kaushil268_disease_prediction | UNKNOWN | UNVERIFIED_BINARY_MATRIX | 646 | 0 | 0 |
| unverified_quarantine | symcat | CLINICIAN_CURATED_KNOWLEDGE | P_SYMPTOM_GIVEN_DISEASE | 584 | 584 | 0 |
| unverified_quarantine | mz_4 | REAL_ONLINE_CONSULTATION | EMPIRICAL_POSTERIOR_P_DISEASE_GIVEN_SYMPTOM | 468 | 0 | 0 |
| unverified_quarantine | mz_4 | REAL_ONLINE_CONSULTATION | EMPIRICAL_CONDITIONAL_P_SYMPTOM_GIVEN_DISEASE | 468 | 468 | 0 |
| unverified_quarantine | sibamsamanta07_disease_symptom | UNKNOWN | UNVERIFIED_BINARY_MATRIX | 321 | 0 | 0 |
| unverified_quarantine | itachi9604_disease_symptom | UNKNOWN | UNVERIFIED_BINARY_LIST | 321 | 0 | 0 |
| unverified_quarantine | dxy | REAL_ONLINE_CONSULTATION | EMPIRICAL_CONDITIONAL_P_SYMPTOM_GIVEN_DISEASE | 131 | 131 | 0 |
| unverified_quarantine | dxy | REAL_ONLINE_CONSULTATION | EMPIRICAL_POSTERIOR_P_DISEASE_GIVEN_SYMPTOM | 131 | 0 | 0 |
