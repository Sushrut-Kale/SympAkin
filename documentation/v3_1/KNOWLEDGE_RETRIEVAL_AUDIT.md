# KNOWLEDGE GRAPH & TERMINOLOGY RETRIEVAL AUDIT

- **Read-Only Parameterized DuckDB Queries:** Confirmed all DuckDB queries use parameterized placeholders (`?`) over Parquet in `research_ready_core/` and `04_standardized/medical_terminology/ontology_symptoms.parquet`.
- **Tier & License Isolation:** `KnowledgeGraphRetriever` restricts queries to `licensing_eligibility IN ('unrestricted', 'research_only')` and `research_tier IN ('TIER A', 'TIER B')`. Zero quarantined (`10` files) or restricted files enter retrieval.
- **Association vs Probability Boundary:** All Tier B outputs explicitly tag `"score_type": "ASSOCIATION_OVERLAP_COUNT_NOT_PROBABILITY"`, preventing clinical probability misrepresentation.
- **Documented Terminology Limitation:** `TerminologyResolver.COMMON_DDXPLUS_ALIASES` maps several pain complaints (`chest pain`, `headache`, `abdominal pain`, `joint pain`) onto generic `E_53` ("Do you have pain somewhere?"); fine-grained body-site pre-localization requires future V4.0 structured extraction emitting `E_55@V_*` codes.
