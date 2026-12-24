# Known Limitations (V4.0-D)
1. Real-world English patient-dialogue NER, negation, and attribute corpora remain unannotated by humans (`750` review rows `PENDING_HUMAN_REVIEW`).
2. `ner_medical` & `semantic_encoder` are restricted to `research_only` runtime due to MedMentions/UMLS & CHV licensing (`unrestricted` falls back cleanly to deterministic NER + unrestricted index).
3. Hybrid retrieval Top-1 (`0.332` on pure out-of-vocabulary HPO synonyms) shows room for future V5 cross-encoder reranking.
4. Clinician approval of emergency safety rules remains externally pending; system is a research prototype, not clinically validated.
