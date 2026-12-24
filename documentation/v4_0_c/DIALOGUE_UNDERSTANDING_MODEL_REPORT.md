# Dialogue Answer Understanding Report (Weak-Label Agreement)

- Remediated partition sizes: `train=14,432`, `calibration=116`, `validation=249`.
- V4.0-B `AnswerParser` Rules: `acc=0.2972`, `macro_f1=0.2813`, `weighted_f1=0.3924`.
- TF-IDF + LogisticRegression: `acc=0.9277`, `macro_f1=0.8503`, `ECE=0.08985`.
- DistilBERT Classifier (`Q || A`): `acc=0.996`, `macro_f1=0.995`, `weighted_f1=0.996`, `ECE=0.00402`.
