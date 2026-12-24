# INITIAL CODEBASE AUDIT (SYMPAKIN V3.1)

Audit Timestamp: `2026-12-24T13:57:08Z`

## 1. Repository & Code Inventory

SympAkin V3.0 contains a modular ML pipeline (`ml/`), deterministic adaptive assessment FastAPI backend (`backend/app/`), reproducibility config (`configs/v3_config.yaml`, `pyproject.toml`), and frozen dataset snapshot (`artifacts/snapshot_v2_frozen/`).

| Component | Path | Initial V3.1 Audit Status | Findings Summary |
| --- | --- | --- | --- |
| Bayesian Inference & EIG Math | `backend/app/inference/math_engine.py` | VERIFIED_WITH_FIX | Brute-force parity `2.66e-15`; fixed empty `expected_information_gain_multivalue` edge case (`DEFECT_009`). |
| Adaptive Questioning Policy | `backend/app/questioning/eig_policy.py` | VERIFIED_WITH_FIX | Added pain prerequisite guard `{E_54..E_59}` when `E_53==ABSENT` (`DEFECT_008`); uses binary approximation for M/C EIG ranking. |
| Safety Screener | `backend/app/safety/screener.py` | REPAIRED | Fixed generic `E_53+E_66` false positive & missing negation guard (`DEFECT_001`). External clinician review still open. |
| Terminology Resolver | `backend/app/terminology/resolver.py` | VERIFIED_WITH_FIX | Wrapped DuckDB ontology lookup errors in `RepositoryUnavailableError` (`DEFECT_004`). Note lay alias `chest pain -> E_53` limitation documented. |
| Knowledge Graph Retriever | `backend/app/knowledge_graph/retriever.py` | VERIFIED_WITH_FIX | Parameterized read-only DuckDB queries over Tier A/B Parquet; fixed `503` error wrapping (`DEFECT_004`); cold scan latency characterized. |
| Session Repository | `backend/app/sessions/repository.py` | REPAIRED | Upgraded `SCHEMA_VERSION=2` with `request_hash` idempotency conflict detection (`409`) and `sqlite3.Error -> 503` (`DEFECT_002`, `DEFECT_005`). |
| Assessment Service & API | `backend/app/services/assessment_service.py`, `backend/app/main.py` | REPAIRED | Added `is_correction=True`, `C`/`M` `possible_values` check (`DEFECT_006`), streamed body limit `413` (`DEFECT_005`). |
| Leakage Prevention | `ml/preprocessing/leakage_prevention.py` | HARDENED | Wrapped `DisclosedState.observed_answers` in `MappingProxyType` to block in-place mutation leakage. |
