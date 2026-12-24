# V4.0-D Hybrid Integration Handoff Report

## Recommended Hybrid Architecture (V4.0-D)
1. **Stage 1 (Exact & Deterministic Safety/Normalization)**: Keep V4.0-B text normalizer, abbreviation expansion, deterministic NegEx/Experiencer/Temporality clause rules, deterministic numeric/temporal attribute extractors, and high-precision dictionary matches (`SYMPTOM`, emergency phrases).
2. **Stage 2 (Custom Offline Transformer Enrichment)**: Invoke `LocalMedicalNLPEngine` (`ner_medical` + `semantic_encoder` + `clinical_context_assertion` + `dialogue_answer`) on uncovered spans, ambiguous phrasing, and informal consumer symptom wording, governed by calibrated confidence & Top-1/Top-2 margin abstention thresholds.
3. **Stage 3 (Unchanged Reasoning & Independent Safety)**: Pass strictly validated structured evidence (`PRESENT` / `ABSENT` / `UNCERTAIN` / `UNKNOWN`) to the existing V3.1 Bayesian inference engine & independent red-flag safety screener without allowing any neural component to diagnose or suppress alerts.

## Ready Artifacts
- Selected artifacts under `artifacts/nlp_v4_0_c/selected_models/` (`4` verified Safetensors models + `2` license-isolated retrieval indexes).
- Reserved `evaluation` splits remain strictly untouched for V4.0-E.
