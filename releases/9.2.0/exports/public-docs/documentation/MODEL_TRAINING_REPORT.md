# MODEL TRAINING REPORT

- **Training Split:** DDXPlus `train_fit` (`923,032` patients, Laplace `alpha=1.0`, `363` vocabulary tokens, `223` base evidences, `49` pathologies).
- **Calibration Split:** Reserved `calibration` (`102,570` patients deterministically split from `train`, zero overlap with `validate` or `test`).
- **Validation Split:** Official `validate` (`132,448` patients).
- **Artifact Storage:** Safe `.npz` arrays + verified `model_manifest.json` in `artifacts/models/ddxplus_bayesian_eig_v3/` (zero `pickle` usage).
