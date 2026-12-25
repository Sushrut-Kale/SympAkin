# Disease Coverage Qualification Ladder

Separating raw ontology catalog size from indexed association retrieval and clinically validated prediction prevents misleading disease-count inflation:

| Stage | Count | Qualification Meaning |
|---|---|---|
| Raw Catalog Concepts | `151,849` | All V5.0-A ontology/catalog disease nodes |
| Valid Disease Targets | `89,966` | Excludes susceptibility loci & non-disease nodes |
| Diseases With KB Relationships | `14,204` | Positive/negative graph edges present |
| Indexed Cohort 4 (`research_only`) | `13,079` | Association ranking candidates (NOT probabilities) |
| Indexed Cohort 4 (`unrestricted`) | `4,535` | Redistribution-safe association candidates |
| Indexed Cohort 1 (`research_only` / `unrestricted`) | `200` / `158` | Curated research cohort |
| Diseases With Patient Case Records | `1,443` | Observed in case/encounter sources |
| Source-Specific Models (DDXPlus / NHAMCS / NAMCS) | `49` / `14` / `4` | Supervised multi-class models (`NHAMCS` & `NAMCS` dominated by comparator pools) |
| Phenopacket >=50 Case OMIMs | `40` | Conditional `P(hpo|omim)` only; `P(d|x)` blocked |
| Independently Clinically Evaluated | **`0`** | Zero prospective hospital validation |
