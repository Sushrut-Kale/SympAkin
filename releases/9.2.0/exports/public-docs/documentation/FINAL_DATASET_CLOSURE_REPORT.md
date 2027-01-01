# FINAL DATASET CLOSURE REPORT (PHASE 1)

Generated: `2026-12-24T13:50:23Z`  
Snapshot Version: `V2_FROZEN_2026_12_24` | Schema Version: `2.0.0`

## 1. Independent Verification of V2 Snapshot

All previously reported V2 counts were verified against local files and frozen via SHA256 checksums in `DATASET_VERSION_MANIFEST.json` (`67` critical files hashed directly + `output_files_inventory.json`).

| Metric | Verified Value |
| --- | --- |
| Registered medical sources | 147 (`203` mentions) |
| Downloaded & verified datasets | 102 (+ `1` partial `spoke`) |
| Datasets emitting standardized rows | 97 (`+6` classified non-emitting) |
| Total integrated non-provenance records | 47,673,054 |
| Record provenance coverage | 47,673,054 (`100.00%`) |
| Patient-facing medical questions | 33,509 (across 20 clinical categories) |
| Disease eligibility profiles | 153,348 (Tier A `5,281`, Tier B `13,652`, Tier C `132,316`, Tier D `2,099`) |
| Storage footprint | 64.45 GiB |

## 2. Dataset Boundary & Immutability Policy

- **Permitted default development tiers:** `unrestricted/` and `research_only/` (`research_ready_core/`).
- **Quarantined (`unverified_quarantine/`):** Excluded from all V3 default training, retrieval, and assessment pipelines (`abhishekgodara`, `mz_4`, `mz_10`, `dxy`, Kaggle clones, unverified web scrapes).
- **Restricted (`restricted/`):** Zero patient rows stored locally for the `21` PhysioNet/DBMI credentialed datasets (`MIMIC-IV`, `MIMIC-III`, `eICU`, `HiRID`, etc.) and `5` gated/registered sets (`UMLS`, `SNOMED CT`, `DrugBank`, `DiseaseMatcher`, `Eka Care`).
- **Immutability:** V3 code mounts `medical_data_repository` strictly read-only. Updates require creating a new `DATASET_VERSION` snapshot manifest without modifying `V2_FROZEN_2026_12_24`.
