# 100-Case Diverse Legacy Behavior Parity Report

Evaluated **100** distinct multi-step DDXPlus `validate` cases comparing `LEGACY_BAYESIAN` `/differential`, `/next-question`, and `/state` against `orchestration.engine_outputs["ddxplus_bayesian_eig_v3"]`:

- **Max Posterior Probability Absolute Diff:** **`0.0`** (within `<= 1e-6` threshold: `True`)
- **Max Entropy Absolute Diff:** `5.000000000000143e-05` (`<= 5e-5` rounding quantization difference `D5D_07`)
- **Next-Question Parity Rate:** **`1.0`** (`100/100`)
- **Safety Parity Rate:** **`1.0`** (`100/100`)
