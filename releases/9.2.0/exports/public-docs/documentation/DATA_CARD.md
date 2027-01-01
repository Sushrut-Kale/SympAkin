# SYMPAKIN V3 DATA CARD

- **Snapshot ID:** `V2_FROZEN_2026_12_24`
- **Primary Controlled Benchmark:** DDXPlus (`1,292,579` synthetic patients across `49` pathologies and `223` evidences; official splits `train=1,025,602`, `validate=132,448`, `test=134,529`)
- **Medical Evidence Semantics:** Strict 6-value distinction (`PRESENT`, `ABSENT`, `UNKNOWN`, `UNCERTAIN`, `NOT_ASKED`, `NOT_APPLICABLE`). Unlisted DDXPlus simulator defaults (`0`) are NEVER fabricated as observed clinical `ABSENT` records. KB exclusions (`5,332` phenotypes) are stored separately from patient-reported `ABSENT` evidence (`264,071`).
- **Known Limitations:** DDXPlus is Canadian synthetic probabilistic data rather than Indian/global primary-care clinical prevalence; `Pasted text(1/2/3).txt` were not attached during V2 ingestion; PhysioNet EHR datasets require user credentialing; Tier A diseases with >=3 conditional probabilities total `5,281` globally across KGs/benchmarks while initial controlled V3 adaptive questioning targets DDXPlus (`49` pathologies) alongside Tier A/B retrieval expansion.
