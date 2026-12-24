# Weak-Label Training Quality Report

- Original V4.0-A `ner_weak.jsonl`: `8,222` records.
- Train-only filter (`nlp/annotation/weak_label_policy.py`) accepted `4,988` high-precision patient-turn records (`sample_weight = 0.35`) and rejected `3,234` records (`1,835` non-train, `846` uncertain mentions, noisy/short spans).
- Gold-only vs Gold+Filtered-Weak BiomedBERT validation delta (`micro_f1`): `+0.0016` (`0.6120 -> 0.6136`, `SYMPTOM F1` `0.5682 -> 0.5754`).
