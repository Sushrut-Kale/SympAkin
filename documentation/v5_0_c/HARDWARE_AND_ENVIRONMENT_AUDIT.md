# Hardware & WDAC Environment Audit
```json
{
  "os": "Windows-11-10.0.26300-SP0",
  "python_version": "3.13.13",
  "cpu_logical_cores": 28,
  "ram_total_gb": 15.71,
  "ram_available_gb": 3.89,
  "disk_free_gb": 229.44,
  "libraries": {
    "numpy": "2.5.5",
    "scipy": "1.18.1",
    "pandas": "3.1.2",
    "duckdb": "2.0.1",
    "sklearn": "1.10.0_cython_argkmin_restricted_pure_scipy_used",
    "lightgbm": "4.7.0"
  },
  "training_hardware_policy": "CPU memory-bounded sparse & tabular training (DuckDB memory_limit=1GB, float32/sparse CSR); GPU reserved for V4.0 NLP CUDA worker.",
  "wdac_status": "ACTIVE (observed PyArrow native restrictions isolated cleanly; sklearn._argkmin bypassed cleanly via pure NumPy/SciPy L-BFGS-B and native lgb.train)."
}
```
