# V4.0-E-R Known Limitations & Blockers
1. Fresh human-annotated patient-language gold cohort remains externally `BLOCKED` (`0/750` annotated).
2. Independent requalification cannot reuse already-exposed V4.0-E evaluation collections (`GATE_33 BLOCKED`).
3. Backend/NLP red-flag safety rules still require formal clinician review (`REQUIRES_CLINICIAN_REVIEW`).
4. Dev canonical retrieval Top-1 (`0.342` on `validation` 500 positives) still has headroom from dense reranking / ontology synonym deduplication.
