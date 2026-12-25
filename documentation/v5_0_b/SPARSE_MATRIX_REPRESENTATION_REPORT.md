# SciPy CSR Sparse Representation Report
No-pickle `.npz` CSR matrices (`pos_assoc_csr`, `excl_csr`, `qual_csr`, `lin_csr`, `freq_lo_csr`, `freq_hi_csr`, `conflict_csr`, `q_cov_csr`). Missing cells remain absent (NEVER zero probability).
Measured lookup latencies (ms): `{"scipy_csr_sparse": 0.722, "python_dict_inverted": 0.007, "duckdb_parquet_scan": 20.704}`.
