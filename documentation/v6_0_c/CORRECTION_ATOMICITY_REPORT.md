# Evidence Correction Atomicity Report

- Two-step correction staging keeps prior confirmed observations active until explicit confirmation of the staged replacement (`15_correction_workflow.png`, `SCEN_18`, `SCEN_19`).
- Malformed or unauthorized overrides on replacement confirmations fail cleanly (`422`) without deleting prior confirmed ledger facts (`test_discrepancy_3_correction_staging_preserves_confirmed_evidence_until_confirmed`).
