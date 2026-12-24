# Known Limitations (V4.0-E)
1. Comma-separated clause negation leakage inverted polarity on `5/40` dev simulations (`'fever without cough, headache present'` -> `E_53=ABSENT`).
2. Frozen V4.0-D Hybrid NER regressed `SYMPTOM` F1 vs standalone BiomedBERT (`0.2821` vs `0.5302` on 745 independent docs).
3. Zero human-annotated patient-language evaluation data exists (`0/750` review queue adjudicated); clinical red-flag rules remain unapproved by clinicians.
4. Canonical Top-1 (`0.459`) and Hard-Negative FPR (`0.0963` on `1,277` pairs) require confirmation-first safety.
