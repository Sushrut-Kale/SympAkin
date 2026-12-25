# Source-Specific Model Qualification & Permitted Restrictions

| Model | Setting / Scope | Overall Dev Metrics | Key Limitation | Permitted / Prohibited Use |
|---|---|---|---|---|
| `ddxplus_bayesian_eig_v3` | Synthetic Canadian 49-class | `top1=0.9976, ece=0.00256` (validate N=5k) | Closed-set 49 synthetic conditions | `LEGACY_DEFAULT_ACTIVE` research only; NEVER clinical diagnosis |
| `nhamcs_ed_logreg_v5c` (+LGBM/NB) | `explicit_setting='ED'` ONLY | `top1=0.84519`, `bal_acc=0.15091`, `non_other_top1=0.0939` | `OTHER_ED_DIAGNOSIS` = `85.05%` comparator pool | Research ED comparator ONLY (`NHAMCS_ED_RESEARCH`); prohibited for general triage |
| `namcs_ambulatory_nb_v5c` | `explicit_setting='AMBULATORY'` ONLY | `top1=0.93025`, `bal_acc=0.33763`, `macro_f1=0.34769` | Only NB serialized (`namcs_logreg` absent); 3 chronic + comparator pool | Research Ambulatory ONLY; prohibited for general diagnosis |
| `phenopacket_conditional_phenotype_v5c` | Rare Mendelian OMIM (`>=50` cases) | `40` OMIMs (`4,197` cases), `P(d|x) rejected=True` | Positive-only case series without controls | Conditional `P(hpo|omim)` exploration ONLY |
