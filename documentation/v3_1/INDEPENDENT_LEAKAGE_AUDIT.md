# INDEPENDENT DATA LEAKAGE AUDIT

## 1. Patient ID Disjointness (Verified Directly)

| Split | Rows | Unique Patient IDs | Overlap vs Other Splits |
| --- | --- | --- | --- |
| `train_fit` | `923,032` | `923,032` | `0` vs calibration, `0` vs validate, `0` vs test |
| `calibration` | `102,570` | `102,570` | `0` vs train_fit, `0` vs validate, `0` vs test |
| `validate` | `132,448` | `132,448` | `0` vs train_fit, `0` vs calibration, `0` vs test |
| `test` (Locked) | `134,529` | `134,529` | `0` vs train_fit, `0` vs calibration, `0` vs validate |

## 2. Target, Preprocessing & Adaptive Leakage Guards

- **Feature Availability Contract:** Stored in [FEATURE_AVAILABILITY_MATRIX.csv](FEATURE_AVAILABILITY_MATRIX.csv) (`239` rows covering demographics, 223 `E_*` evidences, and all `FORBIDDEN_TARGET_COLUMNS`).
- **Preprocessor & Model Fit Scope:** Priors, conditional probabilities, age/sex likelihoods, and temperature parameter (`T = 1.00725395`) were fit exclusively on `train_fit` (`923,032`) and `calibration` (`102,570`).
- **Adversarial Simulator Isolation:** `PatientSimulatorView` copies caller dicts and returns frozen `DisclosedState` whose `observed_answers` is now enforced immutable via `MappingProxyType` (verified by `test_adversarial_simulator_isolation_and_immutability`).
