# NER Error Taxonomy & Per-Source Analysis

- Validation Documents Evaluated: `890`
- Exact TP Spans: `9,490`
- Partial Boundary Errors (right type, overlapping boundary): `1,912`
- Exact Span Type Confusions (exact boundary, wrong entity type): `556`
- Missed Gold Entities (FN): `3,765`
- Spurious False Positives (FP): `3,259`
- Per-Source Validation Performance: `{"medmentions": {"micro_f1": 0.6001, "relaxed_f1": 0.7154}, "ncbi_disease": {"micro_f1": 0.8637, "relaxed_f1": 0.9588}}`
