# Known Limitations V5.0-E-R

1. **`GATE_57` BLOCKED:** `0 / 750` items in `human_review_queue_v4_0_b.csv` have authentic human reviewer annotations.
2. **`GATE_58` BLOCKED:** `4` emergency red-flag rules remain `REQUIRES_CLINICIAN_REVIEW`.
3. **`GATE_59` BLOCKED:** `0` diseases have prospective hospital clinical evaluation; `ddxplus` is synthetic.
4. **Source-Specific Encounter Skew:** NHAMCS `non_other_clinical_top1 = 0.0939` due to `85.05%` `OTHER_ED_DIAGNOSIS`; `namcs_logreg` unserialized.
5. **CPython Native Thread Limit:** Cooperatively timed-out threads finish safely via `ThreadPoolExecutor` backpressure & late-result discard because OS threads cannot be forcibly killed in Python.
6. **Cohort 0/2/3 Unregistered:** Only Cohorts 1 & 4 association bundles are active in `capability_registry.py`.
7. **Sustained Run Scope:** Executed a real `300.01s` mixed workload (`0` unexpected errors); optional 900s extended stress omitted within session window.
8. **Fallback Rule NLP Nuances:** Without the `.venv_nlp` PyTorch worker active, rule-only fallback covers common clinical phrases cleanly but misses subtle multi-clause wording.
