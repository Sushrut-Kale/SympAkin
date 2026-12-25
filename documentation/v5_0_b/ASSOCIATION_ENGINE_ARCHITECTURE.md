# Association Engine Architecture (`ml/association_reasoning/`)
Immutable per-(profile, cohort) bundle -> Pydantic `ConfirmedEvidenceItem` input filter -> `candidate_retriever` (SciPy CSR) -> `association_scorer` (IDF + interval relevance + quality + conservative exclusions/conflicts) -> `abstention_policy` -> grounded `explanation_generator` + `question_selector`.
