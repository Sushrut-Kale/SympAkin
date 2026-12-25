# Known Limitations V5.0-E

1. **`DEF_01` CRITICAL:** `confirm_evidence_batch` currently accepts polarity override under `action="CONFIRM"` (`HTTP 200`).
2. **`DEF_02` MEDIUM:** `ThreadPoolExecutor(wait=True)` blocks caller until stuck engine threads exit (`367.28 ms` on `50 ms` limit).
3. **`DEF_03` MEDIUM:** 320-scenario conversation stress recorded `repeated_questions=120` / `infinite_loops=120` on `unknown_answer`, `reject_and_answer`, and unmapped initial complaints.
4. **`GATE_57` BLOCKED:** `0/750` items in `human_review_queue_v4_0_b.csv` have been reviewed by human annotators.
5. **`GATE_58` BLOCKED:** `4` emergency red-flag rules await clinician sign-off.
6. **`GATE_59` BLOCKED:** `0` diseases have prospective clinical trial evaluation; `ddxplus` is synthetic.
7. **NHAMCS Comparator Skew:** `OTHER_ED_DIAGNOSIS` comprises `85.05%` of validation encounters; non-`OTHER` clinical ED Top-1 is `8.56%-9.39%`.
8. **Cohort 0/2/3 Unregistered:** Only Cohorts 1 & 4 association bundles are registered in `capability_registry.py`.
9. **Pre-Bridge Patient Retrieval on DDXPlus:** Direct V5.0-B CohortBundle abstains (`recall@10=0.0`) unless projected through V5.0-C 223 crosswalk.
