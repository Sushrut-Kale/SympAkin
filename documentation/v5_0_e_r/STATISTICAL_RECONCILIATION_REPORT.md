# Statistical & Reporting Reconciliation Report (V5.0-E Errata)

- Preserved historical V5.0-E artifacts unmodified in `documentation/v5_0_e/`.
- **Errata Reconciled:**
  1. Pre-bridge `Recall@10=0.0` in V5.0-E stemmed from querying `CohortBundle.ddx_eid_to_symptom_id` (`0` entries) rather than the `CANSYM_*` crosswalk; remediated bridge yields `Recall@10=0.985–1.000` on development `validate` (`n=200`).
  2. E2E blind confirm-all `spurious_commits=10` split into `5` `chest pain` `E_55+E_53` gold-spec mismatches and `5` `headache` parent-pain mappings, plus remediated incorrect symptom targets (`E_215->E_214`, `E_78->E_51`, etc.).
  3. Reference-aware oracle separated from blind confirm-all extraction metrics (`confirmed_precision=1.0`, `proposal_precision=0.9`, `confirmed_recall=1.0`).
  4. Concurrency (`1, 5, 10, 20, 50`) and 30-item confirmation matrix expanded honestly with zero inflated sample duplicates.
