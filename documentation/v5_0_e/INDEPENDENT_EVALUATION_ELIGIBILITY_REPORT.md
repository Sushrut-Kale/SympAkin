# Independent Evaluation Eligibility Report

Audited **51** split partitions across `medical_data_repository`, `nlp/data`, and `12_reasoning_v5_0_a`.

- **DDXPlus `locked_test` (134,529 cases):** Preserved historically (`Full Top-1=99.602%`, `Adaptive=97.35%`); NOT treated as fresh evaluation or reopened for tuning.
- **DDXPlus `validate` (132,448 cases):** Previously benchmarked in V3.0/V5.0-C/V5.0-D -> classified as development/historically-exposed (`fresh_independent_eligible=False`).
- **NHAMCS / NAMCS Validation:** V5.0-C 70/10/20 deterministic split overlapped V5.0-A validation+evaluation -> treated honestly as previously exposed development benchmarks.
- **Untouched Fresh Open-Set / Challenge Splits (5 partitions):**
  `agentclinic/evaluation (40)`, `open_xddx/evaluation (59)`, `scin/evaluation (500)`, `uci_dermatology/evaluation (39)`, `uci_z_alizadeh_sani/evaluation (24)`
- **Quarantine Enforcement:** `mz10_heldout_test_quarantine` (811 rows, `unverified_quarantine`) strictly excluded from all evaluation.
- **Human Review & Clinical Trial Status:** `human_review_queue_v4_0_b.csv` has **0/750** human-reviewed items; prospective clinical trial data = **none**.
