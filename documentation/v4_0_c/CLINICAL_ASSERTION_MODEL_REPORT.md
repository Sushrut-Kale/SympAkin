# Clinical Assertion Model Report (Weak-Label Agreement)

> Notice: Evaluation uses `LOCAL_WEAK_SUPERVISION_1.0.0` cues on remediated validation splits, not human clinician annotations.

| Approach | Accuracy | Macro F1 | Weighted F1 | ECE (15-bin) |
|---|---:|---:|---:|---:|
| V4.0-B Deterministic Rules | 0.9174 | 0.9327 | - | - |
| TF-IDF + LogisticRegression | 0.7273 | 0.5438 | 0.7268 | 0.07714 |
| DistilBERT Sequence (Selected) | 0.9587 | 0.7242 | 0.9547 | 0.01775 |
| Multi-Task DistilBERT | 0.9669 | 0.7287 | - | - |
