# Medical Terminology Mapping Audit

- Potential exact-name overlaps between disease and symptom vocabularies (kept strictly separated by entity type): **2180**

| Tier | Entity Type | Method | Status | Count |
|---|---|---|---|---:|
| unrestricted | symptom | EXACT_OR_SYNONYM_MATCH | VERIFIED | 349 |
| unrestricted | disease | EXACT_OR_SYNONYM_MATCH | VERIFIED | 3,705 |
| unrestricted | disease | ONTOLOGY_XREF | VERIFIED | 144,572 |
| unrestricted | symptom | EXISTING_HPO_ID | VERIFIED | 8,778 |
| unrestricted | symptom | OFFICIAL_NCBI_MEDGEN_CROSSWALK | VERIFIED | 20,481 |
| unrestricted | disease | UNRESOLVED | UNRESOLVED | 683 |
| unrestricted | symptom | UNRESOLVED | UNRESOLVED | 934 |
| unrestricted | disease | EXISTING_ICD10_CODE | VERIFIED | 22 |
| research_only | disease | EXACT_OR_SYNONYM_MATCH | VERIFIED | 18,352 |
| research_only | symptom | UNRESOLVED | UNRESOLVED | 4,191 |
| research_only | symptom | EXACT_OR_SYNONYM_MATCH | VERIFIED | 742 |
| research_only | disease | UNRESOLVED | UNRESOLVED | 2,406 |
| research_only | symptom | EXISTING_HPO_ID | VERIFIED | 21,142 |
| unverified_quarantine | symptom | EXACT_OR_SYNONYM_MATCH | VERIFIED | 482 |
| unverified_quarantine | symptom | UNRESOLVED | UNRESOLVED | 783 |
| unverified_quarantine | disease | EXACT_OR_SYNONYM_MATCH | VERIFIED | 412 |
| unverified_quarantine | disease | UNRESOLVED | UNRESOLVED | 233 |