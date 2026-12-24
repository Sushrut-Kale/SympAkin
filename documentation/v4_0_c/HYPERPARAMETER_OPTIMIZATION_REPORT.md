# Hyperparameter & Configuration Summary

- NER Transformer learning: `lr=3e-5`, AdamW weight decay `0.01`, cosine schedule (10% linear warmup), `batch_size=8`, `grad_accum=2` (effective batch 16), FP16 mixed precision, `max_length=256`, `stride=64`, gradient norm clip `1.0`.
- Semantic Bi-Encoder learning: `lr=3e-5`, `batch_size=64`, `hard_neg_oversample=6` with `weight=2.5` + hinge margin penalty above cosine `0.35`.
- Class-weighting ablation on DistilBERT NER showed class-weighted cross-entropy lowered overall exact Micro F1 (`0.4340` vs `0.5174`), confirming unweighted BIO optimization preserves exact boundary precision.
