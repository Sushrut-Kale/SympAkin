# Resolution of All 5 Observed Incorrect Evidence Commits
- Frozen V4.0-D snapshot committed `E_53=ABSENT` in `dev_sim_07/15/23/31/39` on `"fever without cough, headache present"`.
- V4.0-E-R fixes both root causes: (1) accurate clause negation yields `{"E_91": "PRESENT", "E_201": "ABSENT", "E_53": "PRESENT"}`, and (2) Confirmation-First (`Policy C`) stages proposals without auto-updating Bayesian posteriors.
