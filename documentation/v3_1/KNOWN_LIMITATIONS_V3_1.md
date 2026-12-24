# KNOWN LIMITATIONS & OPEN EXTERNAL BLOCKERS (V3.1)

1. **Clinician Safety Review (`EXTERNAL_BLOCKER`):** The 4 red-flag rules are technically operational but tagged `REQUIRES_CLINICIAN_REVIEW`; external clinician sign-off cannot be synthesized autonomously.
2. **Synthetic DDXPlus Scope (`49` Pathologies):** Adaptive inference operates strictly over DDXPlus's `49` pathologies and `223` evidences; broader Tier A/B diseases are accessible only as association-overlap KG context (`ASSOCIATION_OVERLAP_COUNT_NOT_PROBABILITY`).
3. **Partial-Info Calibration Drift & Answer Noise Sensitivity:** Temperature `T=1.0073` was fitted on full-info calibration vectors (`ECE=0.00046`), leaving `ECE=0.018213` at `B=5`; noisy inputs (`20%` answer flip) degrade `B=15` accuracy to `50.0%`.
4. **Cold `/differential` DuckDB Parquet Scan Latency:** Under 8 concurrent threads, cold DuckDB queries across `research_ready_core/` yield `/differential` `p50=555.678ms`, `p95=1911.251ms` (`answer` stays fast at `p95=73.616ms`).
5. **Lay Alias Coarse Mapping & Binary EIG Ranking Approximation:** `COMMON_DDXPLUS_ALIASES` maps site-specific pains (`chest pain`, `headache`, `abdominal pain`, `joint pain`) onto generic `E_53`; `select_next_question_eig()` ranks questions via binary matrix rather than multi-branch value EIG.
6. **Host WDAC Extension Policy:** Freshly compiled C extensions (`sklearn.svm._libsvm`, `hypothesis._native`) remain blocked by host OS policy; property verification runs deterministically via pure Python/NumPy (`200` randomized trials).
7. **Missing Legacy Research Inputs & Credentialed EHR Access:** `Pasted text(1/2/3).txt` and the `26` PhysioNet/DBMI restricted/gated datasets remain outside authorized automatic acquisition.
