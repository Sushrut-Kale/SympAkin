# Statistical Methodology

- **Protocol:** `SYMPAKIN_V5_0_E_PREREGISTERED_PROTOCOL` (preregistered prior to evaluation runs).
- **Resampling:** `patient_or_conversation_group_bootstrap_only` (`B=300` iterations, `95%` quantile CI).
- **Proportion CIs:** `wilson_95` (Wilson score interval for small-N proportions and Phenopacket frequencies).
- **Paired Hypothesis Testing:** `exact_mcnemar_or_paired_bootstrap_delta` with patient-aligned evaluation cases across questioning strategies (`eig_hybrid`, `static_freq`, `random`).
