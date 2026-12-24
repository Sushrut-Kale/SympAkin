# REPRODUCIBILITY GUIDE (PHASE 1–15)

```powershell
# 1. Freeze V2 snapshot manifest & verify leakage barriers
S:\SympAkin\.venv\Scripts\python.exe scripts/freeze_v2_snapshot.py
S:\SympAkin\.venv\Scripts\python.exe scripts/run_phase2_leakage_audit.py

# 2. Build deterministic leakage-free CSR caches (train_fit, calibration, validate)
S:\SympAkin\.venv\Scripts\python.exe ml/preprocessing/ddxplus_builder.py

# 3. Evaluate 9 baselines & train calibrated Bayesian+EIG artifact (seed=42)
S:\SympAkin\.venv\Scripts\python.exe ml/baselines/evaluate_baselines.py
S:\SympAkin\.venv\Scripts\python.exe ml/training/train_ddxplus_models.py

# 4. Run adaptive questioning benchmarks, robustness, ablations, & final locked test
S:\SympAkin\.venv\Scripts\python.exe ml/evaluation/run_benchmarks.py

# 5. Run performance/load/secret scan & full pytest coverage suite
S:\SympAkin\.venv\Scripts\python.exe scripts/run_performance_load_benchmark.py
S:\SympAkin\.venv\Scripts\python.exe -m pytest ml/tests backend/tests --cov=backend/app --cov=ml -v
```
