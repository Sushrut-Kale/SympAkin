# V4.0-E-R Remediation & Confirmation-First Handoff Report
Because `SYMPAKIN_HYBRID_NLP_V4_0_D_FROZEN` failed `GATE_33` (automatic commit qualification) and `GATE_25` remains externally `BLOCKED`, V4.1 conversational intelligence MUST NOT start on un-remediated automatic evidence commits.

## Required V4.0-E-R Actions
1. Fix `HARD_CLAUSE_BREAK_RE` comma clause negation leakage in `nlp/context/context_resolver.py` cleanly for contrastive comma lists vs distinct symptom clauses.
2. Replace `run_hybrid_ner()` overlap arbitration with `7_dev_conflict_aware_arbitration` / `4_dev_transformer_first` (`SYMPTOM F1` restores `0.3319 -> 0.5754`, Micro F1 `0.5863 -> 0.6135` on dev).
3. Enforce **Confirmation-First (`Policy C`)** by default for natural-language multi-symptom sessions in `AssessmentService`.
4. Curate a fresh, never-before-exposed human-annotated patient-language gold test set (since the `ner_gold` & `semantic_pairs` `evaluation` splits have now been scored once in V4.0-E Stage A and must be retired as exposed!) before requalifying V4.0-E-R.
