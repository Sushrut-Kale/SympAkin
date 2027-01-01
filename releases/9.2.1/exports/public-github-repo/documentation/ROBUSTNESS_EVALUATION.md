# ROBUSTNESS EVALUATION REPORT (`validate`, Budget=15)

| Stress Condition / Slice | N | Top-1 | Top-3 | Macro-F1 | NLL | ECE |
| --- | --- | --- | --- | --- | --- | --- |
| clean_baseline_B15 | 1500 | 0.978 | 0.994 | 0.95878 | 0.07323 | 0.01025 |
| noisy_answers_10pct | 1500 | 0.77667 | 0.86933 | 0.74606 | 2.36761 | 0.1762 |
| noisy_answers_20pct | 1500 | 0.5 | 0.65933 | 0.47853 | 7.56113 | 0.42813 |
| unknown_answers_25pct | 1500 | 0.948 | 0.982 | 0.92875 | 0.14698 | 0.01467 |
| unknown_answers_50pct | 1500 | 0.87933 | 0.95267 | 0.84025 | 0.33038 | 0.01459 |
| demographic_pediatric_age_lt_18 | 266 | 0.96617 | 0.99624 | 0.76171 | 0.08478 | 0.01635 |
| demographic_adult_18_64 | 1017 | 0.98132 | 0.9941 | 0.9203 | 0.06971 | 0.0127 |
| demographic_elderly_65_plus | 217 | 0.97696 | 0.99078 | 0.93891 | 0.07561 | 0.01297 |
