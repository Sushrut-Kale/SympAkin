# ENVIRONMENT & REPRODUCIBILITY REPORT

- **Imported Third-Party Modules (AST-Verified):** `duckdb, fastapi, lightgbm, numpy, psutil, pyarrow, pydantic, pytest, rapidfuzz, scipy, yaml`
- **Dependency Hygiene Fix (`DEFECT_007`):** Added missing runtime package `rapidfuzz>=3.0` and benchmark/dev package `psutil>=5.9` to `pyproject.toml`.
- **Exact Environment Lockfile:** Pinned all **`96`** `.venv` packages cleanly into [requirements_v3_1.lock.txt](../../requirements_v3_1.lock.txt).
- **Host WDAC Constraint:** Windows Defender Application Control blocks freshly compiled unsigned `.pyd` C-extensions (`sklearn.svm._libsvm`, `hypothesis._native`). All active SympAkin runtime dependencies (`numpy`, `scipy`, `lightgbm`, `fastapi`, `uvicorn`, `duckdb`, `pyarrow`, `pydantic`, `rapidfuzz`, `psutil`) are WDAC-verified and operational offline.
