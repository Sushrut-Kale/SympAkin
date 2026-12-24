# Semantic Matching Training Report

| Model Stage | Threshold | F1 | PR-AUC | ROC-AUC | Mean Pos Cos | Mean HardNeg Cos | HardNeg FP Rate | ECE |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| MiniLM Zero-Shot | 0.35 | 0.9347 | 0.9833 | 0.9738 | 0.7304 | 0.5653 | 0.9714 | 0.0217 |
| MiniLM Fine-Tuned | 0.49 | 0.9449 | 0.9898 | 0.9848 | 0.855 | 0.4006 | 0.3143 | 0.01486 |
| BGE-small Zero-Shot | 0.59 | 0.9489 | 0.9865 | 0.9779 | 0.8421 | 0.725 | 0.9714 | 0.03959 |
| BGE-small Fine-Tuned (Selected) | 0.56 | 0.9514 | 0.9935 | 0.9907 | 0.8725 | 0.3571 | 0.2857 | 0.01938 |
