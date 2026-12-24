# Multi-Task Architecture Report

- Tested shared `distilbert-base-uncased` encoder with joint heads for `assertion`, `experiencer`, and `temporality` (`49.06s` GPU training).
- Validation results: Assertion `acc=0.9669`, `mf1=0.7287`; Experiencer `acc=0.9752`, `mf1=0.9608`; Temporality `acc=0.9917`, `mf1=0.6652`.
- Comparison: Joint Multi-Task DistilBERT outperformed independent single-task DistilBERT on validation weak-label agreement (Assertion macro-F1 `0.7287` vs `0.7242`; Experiencer macro-F1 `0.9608` vs `0.7444`), while independent temperature-calibrated `distilbert_assertion` (`ECE=0.01775`) was packaged for decoupled Hugging Face `AutoModelForSequenceClassification` compatibility.
