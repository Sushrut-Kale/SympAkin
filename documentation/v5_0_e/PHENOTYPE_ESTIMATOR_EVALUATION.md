# Phenopacket Conditional Phenotype Estimator Evaluation

- **Model:** `phenopacket_conditional_phenotype_v5c` (`40` OMIMs with >=50 curated cases; `4,197` total cases).
- **Disease Posterior Guard (`P(d|x)`):** `disease_posterior_predict_rejected=True` (correctly refuses to fabricate disease posteriors from positive-only rare-disease case reports lacking general population controls).
- **Wilson 95% CI Audit:** Checked `400` HPO features across OMIM profiles; **`400 / 400`** have valid bounded intervals around `cond_prob_present_given_observed`.
- **Sample Verification (`OMIM:154700`, `n=51` cases):** `score_semantics=CONDITIONAL_PHENOTYPE_FREQUENCY_NOT_DISEASE_PROBABILITY`.
