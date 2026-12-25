# Source-Specific Model Evaluation (DDXPlus V5.0-C, NHAMCS ED, NAMCS Ambulatory)

> Note: NHAMCS (`n=3204`) and NAMCS (`n=1663`) V5.0-C 70/10/20 splits overlapped V5.0-A validation+evaluation splits; results measure development generalization and expose comparator-pool skew.

## CDC NHAMCS 2021 ED Models (`n=3204`, `OTHER_ED_DIAGNOSIS prevalence=0.8505`)
| Model | Top-1 | Balanced Acc | Macro-F1 | Macro-AUROC | ECE (15b) | Non-OTHER Clinical Top-1 |
|---|---|---|---|---|---|---|
| `nhamcs_ed_logreg_v5c` | `0.84519` | `0.15091` | `0.18583` | `0.90623` | `0.03039` | **`0.0939`** |
| `nhamcs_ed_lightgbm_v5c` | `0.84488` | `0.14515` | `0.17334` | `0.90479` | `0.02117` | **`0.0856`** |
| `nhamcs_ed_nb_v5c` | `0.79089` | `0.19404` | `0.19934` | `0.89191` | `0.02253` | N/A |

- **Critical Comparator Finding:** High raw Top-1 (`0.845`) is heavily driven by predicting `OTHER_ED_DIAGNOSIS` (`85.05%` prevalence); accuracy on the 13 specific clinical ED classes drops to **`8.56%-9.39%`**.

## CDC NAMCS 2019 Ambulatory Model (`n=1663`)
- **`namcs_ambulatory_nb_v5c`:** `top1=0.93025` `[0.9176, 0.9399]`, `balanced_acc=0.33763`, `macro_f1=0.34769`, `ece=0.01355`. Only NB is serialized; comparator `namcs_logreg` was never serialized to registry.

## DDXPlus V5.0-C Comparison Models (`n=132,448`)
- `ddxplus_mixed_parent_nb_v5c`: `top1=0.99535`, `macro_f1=0.99466`, `ece=0.00093`
- `ddxplus_logreg_v5c`: `top1=0.99628`, `macro_f1=0.99554`, `ece=0.00058`
- `ddxplus_lightgbm_v5c`: `top1=0.98553`, `macro_f1=0.96808`, `ece=0.01109`
