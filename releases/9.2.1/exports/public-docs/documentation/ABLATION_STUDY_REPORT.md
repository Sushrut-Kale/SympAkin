# ABLATION STUDY REPORT (`validate`, N=1500, Budget=15)

| Ablation Variant | Top-1 | Top-3 | Macro-F1 | MRR | NLL | ECE |
| --- | --- | --- | --- | --- | --- | --- |
| full_system | 0.978 | 0.994 | 0.95878 | 0.98656 | 0.07323 | 0.01025 |
| no_disease_priors | 0.97467 | 0.98867 | 0.95664 | 0.98357 | 0.08299 | 0.00647 |
| no_negative_evidence | 0.65933 | 0.80333 | 0.59121 | 0.74997 | 0.82977 | 0.05269 |
| no_demographics | 0.98 | 0.992 | 0.95992 | 0.98705 | 0.07373 | 0.00771 |
| no_calibration_T1 | 0.978 | 0.994 | 0.95878 | 0.98657 | 0.0735 | 0.01041 |
