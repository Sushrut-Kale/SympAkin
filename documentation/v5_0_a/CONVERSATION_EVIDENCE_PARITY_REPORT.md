# V4.1 Evidence Parity Investigation Report
- End-to-end NL oracle Top-1 agreement: `0.8`, Next-Q agreement: `0.6`, Mean Top-1 diff: `0.179121`.
- Identical confirmed evidence replay: `max_abs_diff=0.0`, `next_q_parity=1.0`.

## Per-Vignette Decomposition
- Vignette 1 (`headache and fever and cough`): missing=[], clar=None, unsup=[], e2e_diff=0.0, id_diff=0.0, root_cause=`EXACT_PARITY`
- Vignette 2 (`shortness of breath and wheezing and cough`): missing=[], clar=None, unsup=[], e2e_diff=0.0, id_diff=0.0, root_cause=`EXACT_PARITY`
- Vignette 3 (`nausea and vomiting and diarrhea`): missing=['E_148'], clar=None, unsup=['nausea and vomiting'], e2e_diff=0.246867, id_diff=0.0, root_cause=`NLP_MULTIWORD_COMPOUND_SPAN_GAP: 'nausea and vomiting' extracted as single combined phrase without split mapping to E_148`
- Vignette 4 (`sore throat and runny nose and fever`): missing=['E_173', 'E_181'], clar=AMBIGUOUS_UNDERSPECIFIED_CONCEPT, unsup=[], e2e_diff=0.10932, id_diff=0.0, root_cause=`ENTITY_LINKING_MULTI_ONTOLOGY_AMBIGUITY_AND_CONFIRM_POLICY: 'sore throat' & 'runny nose' triggered AMBIGUOUS_SYMPTOM clarification before 1-turn oracle confirm-all`
- Vignette 5 (`fever without cough, abdominal pain present`): missing=['E_53', 'E_55'], clar=CONTEXT_ASSERTION_DISAGREEMENT, unsup=[], e2e_diff=0.827063, id_diff=0.0, root_cause=`ASSERTION_DISAGREEMENT_AND_CONFIRM_POLICY: assertion transformer predicted ABSENT vs rule PRESENT on 'abdominal pain' after 'without cough,', withholding E_55/E_53 into clarification`
