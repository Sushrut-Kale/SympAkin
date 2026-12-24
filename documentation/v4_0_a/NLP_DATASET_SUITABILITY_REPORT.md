# NLP DATASET SUITABILITY AUDIT (147 REGISTERED SOURCES)

Audit Date: `2026-12-24T14:10:33Z`  
Full Source Registry: [NLP_SOURCE_REGISTRY.csv](../../nlp/data/manifests/NLP_SOURCE_REGISTRY.csv)

| Metric | Count |
| --- | --- |
| Total medical sources inspected | `147` |
| Physically available locally | `103` (`102` complete + `1` partial `spoke`) |
| NLP-compatible permitted sources accepted | `51` |
| Restricted, quarantined, or unsuitable sources | `96` |

- **Gold Human-Annotated Prose NER (`2`):** `medmentions` (`4,392` abstracts), `ncbi_disease` (`793` abstracts).
- **Gold Human-Annotated Terminology Spans Without Source Prose (`1`):** `cadec` (`1,250` `.ann` files; AskaPatient forum prose `.txt` omitted upstream — excluded from sentence NER, preserved for colloquial terminology & semantic pairs).
- **Permitted Clinical Dialogues (`9`):** `unrestricted` (`mts_dialog`, `aci_bench`, `fareez_osce`) + `research_only` (`imcs_21`, `meddg`, `mddial`, `meditod`, `remedi`, `sully_open_clinical`).
- **Quarantined (`25`):** Includes `healthcaremagic_100k`, `notechat`, `icliniq_10k`, `chatdoctor`, `genmedgpt`, `meddialog_cn`, `primock57`, `omi_health_soap`, unverified Kaggle clones. Strictly excluded from training exports (`1,067,450` quarantined dialogues counted in quarantine reference only).
- **Restricted (`31`):** PhysioNet/DBMI credentialed (`21`), registration-required (`5`), license-required (`5`: `UMLS`, `SNOMED CT`, `DrugBank`, `Snomed`, `OMIM` etc.). Zero restricted records present.
- **Exam / QA Benchmarks (`9` `EVALUATION_ONLY`):** `medqa`, `medmcqa`, `medqa_cs`, `pubmedqa`, `medxpertqa`, etc. — excluded from direct patient symptom NER.
