# Executed Multi-Engine Demonstrations (55 Scenarios)

Executed **55** real end-to-end demonstrations (`D01..D45` baseline multi-engine suite + `E46..E55` V5.0-E challenge vectors covering native NAMCS/NHAMCS, partial `E_7`, ambiguous `E_53`, `UNKNOWN`, correction audit, SCIN derm, safety interruption, quarantine rejection, and unauthorized token rejection).

| Demo ID | Mode / HTTP | Executed Engines / Outcome | Stopping Reason |
|---|---|---|---|
| `D01_LEGACY_CHEST_FEVER` | `LEGACY_BAYESIAN` | `NONE` | `LOW_CONFIDENCE_HIGH_ENTROPY` |
| `D02_LEGACY_DYSPNEA` | `LEGACY_BAYESIAN` | `NONE` | `LOW_CONFIDENCE_HIGH_ENTROPY` |
| `D03_LEGACY_NEGATIVE_ONLY` | `LEGACY_BAYESIAN` | `NONE` | `LOW_CONFIDENCE_HIGH_ENTROPY` |
| `D04_LEGACY_CATEGORICAL_PAIN` | `LEGACY_BAYESIAN` | `ddxplus_bayesian_eig_v3` | `None` |
| `D05_LEGACY_UNKNOWN_EVIDENCE` | `LEGACY_BAYESIAN` | `NONE` | `LOW_CONFIDENCE_HIGH_ENTROPY` |
| `D06_SHADOW_CHEST_PAIN` | `BAYESIAN_WITH_ASSOCIATION_SHADOW` | `NONE` | `ALL_OBSERVATIONS_OUTSIDE_SUPPORTED_SCHEMA` |
| `D07_SHADOW_COPD_WHEEZE` | `BAYESIAN_WITH_ASSOCIATION_SHADOW` | `ddxplus_bayesian_eig_v3` | `None` |
| `D08_SHADOW_RASH_PRURITUS` | `BAYESIAN_WITH_ASSOCIATION_SHADOW` | `NONE` | `ALL_OBSERVATIONS_OUTSIDE_SUPPORTED_SCHEMA` |
| `D09_SHADOW_GI_NAUSEA` | `BAYESIAN_WITH_ASSOCIATION_SHADOW` | `NONE` | `LOW_CONFIDENCE_HIGH_ENTROPY` |
| `D10_SHADOW_RED_FLAG` | `BAYESIAN_WITH_ASSOCIATION_SHADOW` | `NONE` | `SAFETY_INTERRUPTION` |
| `D11_EXPANDED_ASSOC_UNRES` | `EXPANDED_ASSOCIATION_RESEARCH` | `NONE` | `ALL_OBSERVATIONS_OUTSIDE_SUPPORTED_SCHEMA` |
| `D12_EXPANDED_ASSOC_RESEARCH` | `EXPANDED_ASSOCIATION_RESEARCH` | `knowledge_graph_v5` | `NO_ELIGIBLE_QUESTIONS_REMAINING` |
| `D13_EXPANDED_HP_NEURO` | `EXPANDED_ASSOCIATION_RESEARCH` | `association_unrestricted_cohort_4` | `SAFETY_INTERRUPTION` |
| `D14_EXPANDED_HP_OCULAR` | `EXPANDED_ASSOCIATION_RESEARCH` | `association_research_only_cohort_4, knowledge_graph_v5` | `None` |
| `D15_EXPANDED_ABSTAIN_EMPTY` | `EXPANDED_ASSOCIATION_RESEARCH` | `NONE` | `NO_CONFIRMED_CURRENT_PATIENT_POSITIVE_SYMPTOMS` |
| `D16_DDX_COMP_ACUTE_COUGH` | `DDXPLUS_MODEL_COMPARISON` | `ddxplus_bayesian_eig_v3, ddxplus_lightgbm_v5c, ddxplus_logreg_v5c` | `None` |
| `D17_DDX_COMP_ANAPHYLAXIS` | `DDXPLUS_MODEL_COMPARISON` | `ddxplus_bayesian_eig_v3, ddxplus_lightgbm_v5c` | `None` |
| `D18_DDX_COMP_PNEUMOTHORAX` | `DDXPLUS_MODEL_COMPARISON` | `NONE` | `LOW_CONFIDENCE_HIGH_ENTROPY` |
| `D19_DDX_COMP_LICENSE_BLOCKED` | `DDXPLUS_MODEL_COMPARISON` | `ddxplus_lightgbm_v5c, ddxplus_logreg_v5c` | `None` |
| `D20_DDX_COMP_OOD_ABORT` | `DDXPLUS_MODEL_COMPARISON` | `NONE` | `LOW_CONFIDENCE_HIGH_ENTROPY` |
| `D21_ED_CHEST_PAIN` | `NHAMCS_ED_RESEARCH` | `nhamcs_ed_lightgbm_v5c, nhamcs_ed_logreg_v5c` | `NO_ELIGIBLE_QUESTIONS_REMAINING` |
| `D22_ED_FEVER_RESP` | `NHAMCS_ED_RESEARCH` | `NONE` | `Missing required NAMCS_RFV or CLINICAL:PAIN_SCORE ED intake features (will not infer ED class from DDX E_* alone).` |
| `D23_ED_PEDIATRIC` | `NHAMCS_ED_RESEARCH` | `NONE` | `Missing required NAMCS_RFV or CLINICAL:PAIN_SCORE ED intake features (will not infer ED class from DDX E_* alone).` |
| `D24_ED_WRONG_SETTING_BLOCKED` | `NHAMCS_ED_RESEARCH` | `NONE` | `ED-scoped NHAMCS model blocked in explicit AMBULATORY setting (domain confounding AUROC=0.9984).` |
| `D25_ED_UNRESTRICTED_BLOCKED` | `NHAMCS_ED_RESEARCH` | `NONE` | `RESEARCH_ONLY_BLOCKED_IN_UNRESTRICTED_SESSION:research_only` |
| `D26_AMB_HEADACHE` | `NAMCS_AMBULATORY_RESEARCH` | `NONE` | `Missing required NAMCS_RFV ambulatory features.` |
| `D27_AMB_BACK_PAIN` | `NAMCS_AMBULATORY_RESEARCH` | `NONE` | `HIGH_UNCERTAINTY_ABSTAIN` |
| `D28_AMB_FEVER_COUGH` | `NAMCS_AMBULATORY_RESEARCH` | `NONE` | `Missing required NAMCS_RFV ambulatory features.` |
| `D29_AMB_WRONG_SETTING_BLOCKED` | `NAMCS_AMBULATORY_RESEARCH` | `NONE` | `Ambulatory-scoped NAMCS model blocked in explicit ED setting (domain confounding AUROC=0.9984).` |
| `D30_AMB_UNRESTRICTED_BLOCKED` | `NAMCS_AMBULATORY_RESEARCH` | `NONE` | `RESEARCH_ONLY_BLOCKED_IN_UNRESTRICTED_SESSION:research_only` |
| `D31_PHENO_MARFAN` | `PHENOTYPE_EXPLORATION_RESEARCH` | `association_research_only_cohort_4, phenopacket_conditional_phenotype_v5c` | `None` |
| `D32_PHENO_ATAXIA_SEIZURE` | `PHENOTYPE_EXPLORATION_RESEARCH` | `association_research_only_cohort_4, phenopacket_conditional_phenotype_v5c` | `None` |
| `D33_PHENO_NO_HPO_ABSTAIN` | `PHENOTYPE_EXPLORATION_RESEARCH` | `NONE` | `NO_MATCHING_OMIM_PHENOTYPE_PROFILES` |
| `D34_PHENO_UNRES_BLOCKED` | `PHENOTYPE_EXPLORATION_RESEARCH` | `association_unrestricted_cohort_4, phenopacket_conditional_phenotype_v5c` | `None` |
| `D35_MULTI_CHEST_FEVER` | `MULTI_ENGINE_RESEARCH` | `ddxplus_bayesian_eig_v3, ddxplus_mixed_parent_nb_v5c, knowledge_graph_v5, phenopacket_conditional_phenotype_v5c` | `None` |
| `D36_MULTI_ED_SETTING` | `MULTI_ENGINE_RESEARCH` | `knowledge_graph_v5, phenopacket_conditional_phenotype_v5c` | `None` |
| `D37_MULTI_AMB_SETTING` | `MULTI_ENGINE_RESEARCH` | `knowledge_graph_v5, phenopacket_conditional_phenotype_v5c` | `None` |
| `D38_MULTI_RARE_MIXED` | `MULTI_ENGINE_RESEARCH` | `association_research_only_cohort_4, knowledge_graph_v5, phenopacket_conditional_phenotype_v5c` | `None` |
| `D39_MULTI_CHILD_PREREQ` | `MULTI_ENGINE_RESEARCH` | `knowledge_graph_v5` | `None` |
| `D40_MULTI_SARCOID_DEDUP` | `MULTI_ENGINE_RESEARCH` | `ddxplus_bayesian_eig_v3, ddxplus_mixed_parent_nb_v5c, knowledge_graph_v5, phenopacket_conditional_phenotype_v5c` | `None` |
| `D41_MULTI_ALL_NEGATIVE` | `MULTI_ENGINE_RESEARCH` | `ddxplus_bayesian_eig_v3, knowledge_graph_v5` | `None` |
| `D42_MULTI_RED_FLAG` | `MULTI_ENGINE_RESEARCH` | `NONE` | `LOW_CONFIDENCE_HIGH_ENTROPY` |
| `D43_MULTI_UNRES_RESTRICTED` | `MULTI_ENGINE_RESEARCH` | `NONE` | `ALL_OBSERVATIONS_OUTSIDE_SUPPORTED_SCHEMA` |
| `D44_MULTI_PENDING_ISOLATED` | `MULTI_ENGINE_RESEARCH` | `knowledge_graph_v5` | `None` |
| `D45_MULTI_SMOKER_COPD` | `MULTI_ENGINE_RESEARCH` | `knowledge_graph_v5, phenopacket_conditional_phenotype_v5c` | `None` |
| `E46_NAMCS_NATIVE_RFV` | `200` | `namcs_ambulatory_nb_v5c` | `NO_ELIGIBLE_QUESTIONS_REMAINING` |
| `E47_NHAMCS_NATIVE_RFV` | `200` | `nhamcs_ed_lightgbm_v5c, nhamcs_ed_logreg_v5c` | `NO_ELIGIBLE_QUESTIONS_REMAINING` |
| `E48_PARTIAL_E7_FILTERED` | `200` | `NONE` | `NO_PROJECTED_CANONICAL_SYMPTOMS` |
| `E49_AMBIGUOUS_E53_FILTERED` | `200` | `NONE` | `NO_PROJECTED_CANONICAL_SYMPTOMS` |
| `E50_UNKNOWN_PRESERVED` | `200` | `NONE` | `LOW_CONFIDENCE_HIGH_ENTROPY` |
| `E51_CORRECTION_AUDIT` | `200` | `ddxplus_bayesian_eig_v3` | `None` |
| `E52_OPEN_SET_SCIN_DERM` | `200` | `knowledge_graph_v5` | `None` |
| `E53_SAFETY_INTERRUPTION` | `200` | `NONE` | `SAFETY_INTERRUPTION` |
| `E54_QUARANTINE_REJECTED` | `422` | `NONE` | `None` |
| `E55_UNAUTHORIZED_TOKEN` | `403` | `UNAUTHORIZED_REJECTED` | `-` |
