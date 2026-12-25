# Bayesian Evaluation Report (`ddxplus_bayesian_eig_v3` on Validate N=5,000)

> Note: Evaluated on DDXPlus `validate` (`n=5000`, `fresh_independent_eligible=False`, historically exposed development validation benchmark). Locked test (`134,529`) remains frozen.

| Metric | Value | 95% Bootstrap CI / Notes |
|---|---|---|
| Top-1 Accuracy | `0.9976` | `[0.9962, 0.9988]` |
| Top-3 / Top-5 Accuracy | `1.0` / `1.0` | Full-information |
| Macro Precision / Recall / F1 | `0.99814` / `0.99652` / `0.99717` | Balanced Acc `0.99652` |
| MRR | `0.9988` | - |
| NLL | `0.00953` | Lower is better |
| Brier Score | `0.00541` | Multi-class |
| ECE (15 bins) | `0.00256` | Temperature calibrated |

## Risk-Coverage Curve
| Threshold | Coverage | Abstention Rate | Selective Top-1 |
|---|---|---|---|
| 0.3 | 1.0000 | 0.0000 | 0.9976 |
| 0.5 | 1.0000 | 0.0000 | 0.9976 |
| 0.7 | 0.9940 | 0.0060 | 0.9984 |
| 0.85 | 0.9878 | 0.0122 | 0.9988 |
| 0.95 | 0.9802 | 0.0198 | 0.9998 |

## Lowest-Recall Pathologies
| Disease ID | Name | Support | Recall |
|---|---|---|---|
| DIS_4c0a2835e62122d1 | Acute rhinosinusitis | 65 | 0.8462 |
| DIS_c875bf543dac6e50 | Possible NSTEMI / STEMI | 119 | 0.9916 |
| ICD10CM:J040 | Acute laryngitis | 120 | 0.9917 |
| ICD10CM:J069 | URTI | 326 | 1.0000 |
| ICD10CM:J029 | Viral pharyngitis | 304 | 1.0000 |
