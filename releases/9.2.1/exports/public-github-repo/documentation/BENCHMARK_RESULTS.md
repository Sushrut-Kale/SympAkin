# BENCHMARK RESULTS: BASELINES & FINAL LOCKED TEST (PHASE 4 & 14)

## 1. Phase 4 Baselines Comparison (`validate`, 132,448 patients)

| Model | Evaluation Mode | Avg Qs | Top-1 | Top-3 | Macro-F1 | NLL | ECE | Train(s) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 01_Disease_Frequency_Prior | PRIOR_ONLY | 0.0 | 0.06535 | 0.17973 | 0.0025 | 3.71648 | 0.0025 | 0.003 |
| 06_Bernoulli_Naive_Bayes_FullInfo | FULL_EVIDENCE_BINARY | 363.0 | 0.99581 | 1.0 | 0.99507 | 0.01068 | 0.00032 | 0.185 |
| 02_Random_Questioning_B5 | ADAPTIVE_MASKED | 5.0 | 0.40403 | 0.64197 | 0.41553 | 2.32718 | 0.17076 | 0.185 |
| 03_Static_Freq_Questioning_B5 | ADAPTIVE_MASKED | 5.0 | 0.39893 | 0.63247 | 0.42875 | 2.21114 | 0.1311 | 0.185 |
| 02_Random_Questioning_B10 | ADAPTIVE_MASKED | 10.0 | 0.47349 | 0.70651 | 0.4781 | 2.01096 | 0.15104 | 0.185 |
| 03_Static_Freq_Questioning_B10 | ADAPTIVE_MASKED | 10.0 | 0.5982 | 0.85964 | 0.61447 | 1.29727 | 0.10889 | 0.185 |
| 02_Random_Questioning_B20 | ADAPTIVE_MASKED | 20.0 | 0.58949 | 0.80321 | 0.57798 | 1.51123 | 0.11766 | 0.185 |
| 03_Static_Freq_Questioning_B20 | ADAPTIVE_MASKED | 20.0 | 0.72486 | 0.94535 | 0.72459 | 0.84545 | 0.09382 | 0.185 |
| 04_Symptom_Overlap_Baseline | FULL_EVIDENCE_BINARY | 363.0 | 0.97171 | 0.99996 | 0.9629 | 0.13722 | 0.08587 | 0.062 |
| 05_Weighted_Symptom_Matching | FULL_EVIDENCE_BINARY | 363.0 | 0.96656 | 0.99996 | 0.95722 | 0.06356 | 0.01206 | 0.062 |
| 07_DecisionTree_LGBM1_FullInfo | FULL_EVIDENCE_ML | 363.0 | 0.99506 | 0.99941 | 0.99307 | 0.08989 | 0.00467 | 1.456 |
| 08_RandomForest_LGBM_RF_FullInfo | FULL_EVIDENCE_ML | 363.0 | 0.9953 | 1.0 | 0.98378 | 0.06197 | 0.00431 | 23.068 |
| 09_GradientBoosting_LGBM_FullInfo | FULL_EVIDENCE_ML | 363.0 | 0.99559 | 0.99984 | 0.99462 | 0.04232 | 0.02915 | 42.239 |

## 2. Final Locked Test Set Evaluation (`ddxplus_test`, evaluated ONCE after freeze)

- **Full-Information Calibrated Model (`N=134,529`):** Top-1 = `0.99602`, Top-3 = `1.0`, Top-5 = `1.0`, Balanced Acc = `0.99475`, Macro-F1 = `0.99519`, NLL = `0.01004`, Brier = `0.00602`, ECE = `0.00046`.

| Max Budget | Mean Qs | Top-1 | Top-3 | Top-5 | Macro-F1 | MRR | ECE | Abstention |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 5 | 5.0 | 0.795 | 0.9085 | 0.9555 | 0.77908 | 0.8612 | 0.01493 | 0.0 |
| 10 | 10.0 | 0.9475 | 0.9705 | 0.983 | 0.93232 | 0.9627 | 0.01103 | 0.0 |
| 15 | 15.0 | 0.9795 | 0.9905 | 0.995 | 0.9611 | 0.98597 | 0.0093 | 0.0 |
| 20 | 5.55 | 0.9735 | 0.994 | 0.997 | 0.95397 | 0.98459 | 0.00888 | 0.008 |
