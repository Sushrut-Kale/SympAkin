# PROBABILITY CALIBRATION REPORT (PHASE 5)

Calibration parameters fitted strictly on reserved `calibration` partition (`102,570` train patients) and evaluated on `validate` (`132,448`).

- **Fitted Temperature:** `T = 1.0073`

| Method | Val Top-1 | Val Top-3 | NLL | Brier Score | ECE (15 bins) |
| --- | --- | --- | --- | --- | --- |
| Uncalibrated_Bayes_T1.0 | 0.99581 | 1.0 | 0.01067 | 0.00637 | 0.0004 |
| Temperature_Scaled_T1.007 | 0.99581 | 1.0 | 0.01066 | 0.00636 | 0.00038 |
| Vector_Scaling_PlattDiag | 0.99577 | 1.0 | 0.01063 | 0.00636 | 0.00037 |
| Isotonic_PAVA_Normalized | 0.99558 | 0.99994 | 0.01231 | 0.00661 | 0.00059 |

> [!NOTE]
> Calibrated probabilities denote **benchmark-calibrated posteriors on DDXPlus**, NOT real-world clinical disease probabilities.
