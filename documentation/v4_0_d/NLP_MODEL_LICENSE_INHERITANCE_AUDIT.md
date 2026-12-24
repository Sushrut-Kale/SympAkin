# Model License Inheritance Audit
- `ner_medical` (`RESEARCH_ONLY_MIXED_MEDMENTIONS_AND_PUBLIC_NCBI`) & `semantic_encoder` (`RESEARCH_ONLY_CHV_AND_CURATED_SYNONYMS`) are strictly **BLOCKED** under `unrestricted` profile.
- `unrestricted` profile activates deterministic V4.0-B rules + `retrieval_index_unrestricted` (`11,730` entries) + unrestricted `dialogue_answer` / `clinical_context_assertion`.
- `research_only` profile permits full hybrid inference (`{"v4_0_b_deterministic_rules": true, "ner_medical_biomedbert": true, "semantic_encoder_bge_small": true, "retrieval_index_unrestricted": true, "retrieval_index_research": true, "clinical_context_assertion_distilbert": true, "dialogue_answer_distilbert": true}`).
