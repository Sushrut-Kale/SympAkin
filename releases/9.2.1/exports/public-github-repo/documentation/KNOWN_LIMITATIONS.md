# KNOWN LIMITATIONS & SCOPE BOUNDARIES

1. **Research Prototype Only:** Not clinically validated; cannot be used for autonomous medical diagnosis.
2. **Synthetic Benchmark Distribution:** Primary probabilistic engine is trained on DDXPlus (Canadian synthetic pathology generator across 49 diseases), not real Indian/global primary-care clinical prevalence.
3. **Conditional Independence Approximation:** Bayesian updates assume conditional independence across disclosed evidence items given pathology, mitigated via temperature scaling on reserved calibration data.
4. **External Dependency Gaps:** `Pasted text(1/2/3).txt` unavailable; PhysioNet EHR datasets (`MIMIC-IV`, `eICU`, `HiRID`, `MIETIC`) await user credentialing.
5. **WDAC Environment Note:** `sklearn.svm._libsvm` and `hypothesis._native` DLLs are blocked by host Windows Application Control policy; mitigated via pure-NumPy/SciPy/LightGBM & deterministic RNG property suites.
