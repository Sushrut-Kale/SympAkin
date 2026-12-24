# Development Comparison Benchmarks (Rules vs Transformer vs Hybrid)
- NER Micro F1: Rules `0.1173` vs BiomedBERT `0.6135` vs Hybrid `0.5863`.
- Retrieval Top-1/Top-5: Dense-only `0.322 / 0.508` vs Multi-Channel Hybrid `0.332 / 0.53`.
- Hard-Neg FP rate: `0.1714`; Ambiguous handling: `57.0%`.
