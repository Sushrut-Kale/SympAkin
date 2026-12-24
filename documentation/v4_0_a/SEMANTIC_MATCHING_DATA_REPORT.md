# SEMANTIC SYMPTOM MATCHING DATA REPORT

Constructed under `nlp/data/semantic_pairs/` with **concept-disjoint splits** (grouped by `canonical_concept_id`):

| Parquet Collection | Row Count | Construction Source & Verification |
| --- | --- | --- |
| `positive_pairs.parquet` | `36,316` | Ontology synonyms, CADEC colloquial spans (`research_only`), CHV mappings (`research_only`), curated lay paraphrases (`"my head hurts"`<->`"headache"`). Splits: train `27,192`, cal `1,757`, val `3,630`, eval `3,737`. |
| `hard_negative_pairs.parquet` | `1,651` | Explicit clinical contrasts (`dizziness` vs `vertigo`, `nausea` vs `vomiting`, `chest pain` vs `chest tightness`, `fatigue` vs `muscle weakness`, `shortness of breath` vs `nasal congestion`, laterality `L` vs `R`) + high-similarity lexical blocks across distinct IDs. |
| `negative_pairs.parquet` | `25,000` | Stratified cross-concept unrelated pairs (zero token overlap). |
| `ambiguous_pairs.parquet` | `5,005` | Polysemous surface strings & underspecified terms (`"pain"`, `"swelling"`, `"discharge"`, `"bleeding"`, `"rash"`). |

- **Zero Contradicting Negatives Verified:** `True` (verified programmatic disjointness after excluding protected clinical contrasts from colloquial CHV/CADEC aliases).
