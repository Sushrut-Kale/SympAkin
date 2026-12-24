# MATHEMATICAL CORRECTNESS AUDIT

- **Brute-Force Binary EIG Reference Parity:** Across 25 randomized trials (`K=2..50`, `M=1..30`) + controlled analytical test (`H([0.5,0.5])=1.0`), `max_abs_diff = 2.6645352591003757e-15` bits (`< 1e-14`).
- **Invariants Verified (200 randomized property trials):** Probability sum `= 1.0 +/- 1e-9`, finite outputs under `-1000` log-shift underflow, Shannon entropy bounds `0 <= H <= log2(K)`, non-negative EIG `<= H(D)`, temperature monotonicity.
- **Defect Caught & Fixed (`DEFECT_009`):** `expected_information_gain_multivalue()` previously returned `H(D)` instead of `0.0` when `p_values_given_disease` was empty. Fixed and covered by automated tests.
- **Architectural Limitation Documented:** `select_next_question_eig()` ranks all eligible questions using binary presence/absence likelihoods (`p_base_given_d`) rather than computing full multi-branch entropy across all `V_*` sub-values during candidate ranking (`expected_information_gain_multivalue` exists in `math_engine.py`).
