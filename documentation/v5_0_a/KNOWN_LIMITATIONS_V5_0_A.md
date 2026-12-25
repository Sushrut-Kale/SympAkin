# Known Limitations (V5.0-A)
1. Only DDXPlus (`49` pathologies) plus sparse cohorts (`nhamcs`/`namcs`/`phenopacket_store`/`scin`/`mddial`) provide labeled patient cases (`TIER_A1`), whereas rare diseases (`TIER_A2`) rely on HPO/Orphadata frequency bands without training patients.
2. `true_population_prevalence_diseases = 0` (`who_gho` holds indicator metadata only).
3. Human annotation (`0/750`, `GATE_44`) and clinician emergency rule review (`GATE_45`) remain externally `BLOCKED`.
