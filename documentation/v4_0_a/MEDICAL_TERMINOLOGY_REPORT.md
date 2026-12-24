# MEDICAL TERMINOLOGY DICTIONARIES REPORT

Exported to `nlp/data/terminology/` ([terminology_manifest.json](../../nlp/data/terminology/terminology_manifest.json)):

| Dictionary Parquet | Verified Row Count | Key Sources & Licensing Notes |
| --- | --- | --- |
| `symptom_lexicon.parquet` | `57,526` | HPO, HPO-A, Symptom Ontology, PrimeKG, Orphadata, CTCAE v5, DDXPlus, MeSH (`unrestricted` & `research_only` tagged). |
| `disease_lexicon.parquet` | `182,734` | ICD-10, MONDO, Ordo, CTD, HPO-A, Disease Ontology, PrimeKG, MeSH, Bodhi-M, MedlinePlus (`license_tier` preserved). |
| `anatomy_lexicon.parquet` | `15,047` | UBERON (`15,047` terms with synonyms/definitions). |
| `consumer_health_terms.parquet` | `167,653` | CHV (`158,515`, `research_only`), CADEC human colloquial spans (`9,111`, `research_only`), DDXPlus aliases (`unrestricted`). |
| `medical_abbreviations.parquet` | `1,098` | Curated clinical acronyms (`SOB`, `URI`, `GERD`, `PE`, `ACS`, `MI`, etc.) + MedMentions parenthetical definitions. |
| `ambiguous_terms.parquet` | `18,529` | Surface forms mapping to `>= 2` canonical IDs (`QUARANTINE_REQUIRES_CONTEXT_OR_USER_CLARIFICATION`). |
