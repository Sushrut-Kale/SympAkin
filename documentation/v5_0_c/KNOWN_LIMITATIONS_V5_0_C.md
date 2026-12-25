# Known Limitations (V5.0-C)
1. Zero validated general population prevalence priors exist.
2. NHAMCS/NAMCS targets reflect administrative/billing ICD10 records (`UNCONFIRMED`) and coarse `NAMCS_RFV` features.
3. Domain confounding (`AUROC=0.98+`) blocks blind multi-source merging.
4. Phenopacket Store lacks non-disease controls (`P(d|x)` invalid).
5. `GATE_49`, `GATE_50`, and `GATE_51` remain externally `BLOCKED`.
