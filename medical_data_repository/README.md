# SympAkin Medical Research Data Repository

A reproducible, source-verified, license-bounded medical data engineering repository for research into **adaptive symptom assessment, sequential medical questioning, and differential diagnosis**.

> **Clinical Disclaimer:** This repository contains synthetic, literature-mined, crowdsourced, and limited de-identified clinical demonstration data for research only. It is **not** clinically validated for medical diagnosis.

## Repository Structure
- `00_source_research/` — Archived input research PDF, extracted text, and embedded hyperlinks
- `01_registry/` — Master dataset registry (`147` canonical sources), source mentions (`203` entries), license/duplicate/restricted registries
- `02_raw/` — Immutable raw downloaded files + SHA256/MD5 acquisition manifests
- `03_extracted/` — Safely extracted archives
- `04_standardized/` — Canonical Parquet/JSONL tables across 14 medical schemas
- `05_integrated/` — Strictly segregated by license tier (`unrestricted/`, `research_only/`, `restricted/`, `unverified_quarantine/`), `research_ready_core/`, `adaptive_questioning_research/`, and 8 `research_collections/`
- `06_quality_reports/` — Per-dataset profiles, mapping, duplicate, missing-data, negative-evidence, eligibility, and schema validation reports
- `07_documentation/` — Data dictionary, catalog, lineage, license, limitations, access instructions, `FINAL_DATA_REPORT.md`, and all 10 V2 readiness reports
- `08_scripts/` — Modular Python scripts for discovery, acquisition, extraction, normalization (V1 + V2 adapters), validation, and integration
- `10_tests/` — Automated 20-test `pytest` verification suite
- `11_exports/` — Unified queryable DuckDB database (`medical_research_kb.duckdb`), `FINAL_DATA_REPORT.json`, `FINAL_REPOSITORY_SUMMARY_V2.json`, and `output_files_inventory.json`

## Quickstart & Reproducibility
```powershell
# 1. Create virtual environment and install dependencies
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

# 2. Verify sources, acquire public datasets, extract & profile
.\.venv\Scripts\python.exe 08_scripts/discovery/verify_sources.py
.\.venv\Scripts\python.exe 08_scripts/download/acquire_datasets.py
.\.venv\Scripts\python.exe 08_scripts/extraction/extract_and_profile.py

# 3. Build ontology index, standardize, integrate & export DuckDB
.\.venv\Scripts\python.exe 08_scripts/normalization/build_ontology_index.py
.\.venv\Scripts\python.exe 08_scripts/normalization/standardize_knowledge_bases.py
.\.venv\Scripts\python.exe 08_scripts/normalization/standardize_patients_and_dialogues.py
.\.venv\Scripts\python.exe 08_scripts/integration/integrate_and_export.py

# 4. Run automated quality & boundary tests
.\.venv\Scripts\python.exe -m pytest 10_tests/test_repository.py -v
```

## Configuring Optional Credentials
Copy `.env.example` to `.env` and populate legitimate tokens (`HF_TOKEN`, `PHYSIONET_USERNAME`/`PHYSIONET_PASSWORD`, `UMLS_API_KEY`, etc.) to unlock gated or credentialed datasets listed in `07_documentation/ACCESS_INSTRUCTIONS.md`.