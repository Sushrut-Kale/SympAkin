# ALGORITHM SELECTION MATRIX (PHASE 3)

| Algorithm | Role in V3 | Data Compatibility | Interpretability | Latency per Turn | Supports `UNKNOWN` Natively | Selected for Live Backend? |
| --- | --- | --- | --- | --- | --- | --- |
| **Prior Frequency Baseline** | Benchmark floor | DDXPlus / any | High | `< 0.1 ms` | N/A | Baseline only |
| **Random / Static Questioning** | Adaptive baseline | DDXPlus / AQB | High | `< 0.1 ms` | Yes | Baseline only |
| **Symptom Overlap / Weighted Cosine** | Association retrieval (Tier B) | KBs + Associations | High | `~1-3 ms` | Yes | Yes (Tier B retrieval) |
| **Log-Space Naive Bayes + Temp Scaling** | Core Adaptive Inference Engine | DDXPlus `train_fit` + `calibration` | Very High (per-evidence log-LR) | `< 1 ms` | **Yes (exact `0` delta)** | **Yes (Primary Adaptive Engine)** |
| **Decision Tree / Random Forest** | Discriminative ML baselines | Ternary/masked features | Medium | `~1-5 ms` | Requires explicit missing state | Benchmark baseline |
| **LightGBM (Gradient Boosted Trees)** | High-capacity discriminative classifier / full-info reference | DDXPlus masked/full features | Medium (feature contributions) | `~2-5 ms` | Requires missing encoding | Benchmark / Finalist comparison |
| **Vectorized Exact Shannon EIG** | Adaptive Question Selector | Probabilistic likelihood matrix | Very High (bits gained per question) | `< 1 ms` | **Yes** | **Yes (Primary Policy)** |
| **BM25 + Graph Retrieval (DuckDB/Parquet)** | Broad Terminology & Tier A/B KG Retrieval | 182k+ normalized diseases | High (graph edge provenance) | `~5-15 ms` | Yes | **Yes (KG Retrieval Layer)** |
