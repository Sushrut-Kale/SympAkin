# REMAINING ADAPTERS & STANDARDIZATION COVERAGE V2

Generated: `2026-12-18T17:55:30Z`

## 1. Summary

- **Total Downloaded + Partial Datasets:** 103 (`102` full + `1` partial `spoke`)
- **Datasets Contributing Integrated Standardized Records:** 97 (`70` V1 + `27` V2 + `uberon` anatomy ontology = `98` active datasets; 97 excluding `uberon` non-disease table or 98 including all integrated Parquets)
- **Downloaded/Partial Datasets Not Emitting Canonical Rows (`6`):** Classified explicitly below without fabricating records.

## 2. Newly Standardized V2 Datasets (27 Datasets)

| Dataset ID | V2 Standardized Counts |
| --- | --- |
| abhishekgodara_symptoms_to_diseases | {"patients": 192715, "evidence": 1081459, "relations": 2612} |
| chv | {"mappings": 158515} |
| disease_ontology | {"diseases": 12468, "mappings": 39616} |
| dxy | {"diseases": 5, "symptoms": 41, "relations": 262, "patients": 527, "evidence": 2499, "dialogues": 527} |
| hoom | {"relations": 121106} |
| icd10 | {"diseases": 71704, "mappings": 71704} |
| icd10_cm | {"mappings": 74719} |
| icliniq_10k | {"dialogues": 7321, "questions": 7321, "answers": 7321} |
| mddial | {"patients": 1879, "questions": 419, "answers": 7320, "evidence": 5484, "dialogues": 1879} |
| medlineplus_genetics | {"diseases": 1307, "mappings": 10533} |
| medlineplus_topics | {"diseases": 1017, "mappings": 928} |
| medmentions | {"mappings": 66751} |
| mesh | {"symptoms": 416, "diseases": 5069, "mappings": 5069} |
| mz_10 | {"patients": 4116, "evidence": 34283} |
| mz_4 | {"diseases": 4, "symptoms": 192, "relations": 936, "patients": 1559, "evidence": 11878} |
| namcs | {"patients": 8250, "evidence": 14526} |
| ncbi_disease | {"diseases": 2134, "mappings": 2134} |
| nhamcs | {"patients": 16207, "evidence": 42679, "triage": 10495} |
| nhanes | {"patients": 11744, "evidence": 114875} |
| notechat | {"dialogues": 207001} |
| omi_health_soap | {"dialogues": 10000} |
| openfda_drug_labels | {"risk_factors": 37298} |
| ordo | {"diseases": 16280, "mappings": 79153} |
| postzeun_patient_doctor | {"dialogues": 271} |
| pro_ctcae | {"symptoms": 80, "questions": 124} |
| semigran_45 | {"patients": 45, "triage": 45} |
| sully_open_clinical | {"dialogues": 2237} |

## 3. Classification of Non-Standardized Local Repositories (6 Datasets)

| Dataset ID | Classification | Technical & Provenance Justification |
| --- | --- | --- |
| mts_dialog_clinical_note | Already represented through another dataset | Identical MTS-Dialog GitHub repo as mts_dialog; clinical summaries are already integrated via mts_dialog. |
| muzhi | Already represented through another dataset | Parent OpenMedicalChatBox repository; actual data lives in mz_4 and mz_10. |
| semigran_triage | Duplicate or derivative | Alias for the exact same 45 NEJM vignettes standardized under semigran_45. |
| spoke | Raw supplementary resource (Partial API metadata) | PARTIALLY_DOWNLOADED: public REST Swagger & node/edge schema JSONs acquired; full Neo4j dump requires UCSF collaboration. |
| symcat_sd_90 | Duplicate or derivative / Already represented | OpenMedicalChatBox umbrella clone; standalone SymCAT-SD-90 split CSV not shipped inside repo. |
| synthea | Not applicable to the canonical schema / Software generator | Java clinical EHR simulator source code; generates synthetic FHIR/CSV records only upon Gradle compilation & execution. |
