# BENCHMARK ISOLATION REPORT

- **Locked Test Status:** The V3.0 `ddxplus_test` evaluation (`locked_test_results.json`, `134,529` patients) is marked **PREVIOUSLY EVALUATED — PRESERVED & READ-ONLY**.
- **V3.1 Compliance:** ZERO model retraining, hyperparameter tuning, calibration, or threshold selection used `ddxplus_test`. All V3.1 adaptive verification runs (`2,000` cases per budget and `20` parity cases) executed exclusively against permitted `validate` (`LockedSplitGuard(allow_locked_test=False)`).
- **External Clinical Out-of-Distribution Gap:** No external real-world primary-care multi-turn labeled benchmark is available locally without restricted credentialing; therefore DDXPlus generalization beyond synthetic Canadian Bayes-net distributions remains unverified.
