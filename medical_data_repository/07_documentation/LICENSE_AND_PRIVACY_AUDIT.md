# Licensing & Privacy Isolation Audit

- **Restricted credentialed data:** 21 credentialed sources registered; **0** restricted clinical rows present in `unrestricted/`, `research_only/`, or `research_ready_core/`.
- **Quarantine isolation:** All unverified Kaggle matrices and scraped consultation sets are strictly isolated in `05_integrated/unverified_quarantine/` and excluded from `research_ready_core/`.
- **Git safety:** `.gitignore` excludes `.env`, `.kaggle/`, `02_raw/`, `03_extracted/`, `04_standardized/*.parquet`, `05_integrated/`, and `11_exports/*.duckdb`.