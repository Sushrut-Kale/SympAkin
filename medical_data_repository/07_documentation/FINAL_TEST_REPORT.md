# FINAL AUTOMATED VALIDATION TEST REPORT (TASK 9 & 10)

Generated: `2026-12-18T17:56:10Z`

- **Command:** `S:\SympAkin\.venv\Scripts\python.exe -m pytest 10_tests/test_repository.py -v`
- **Exit Code:** `0`

```text
============================= test session starts =============================
platform win32 -- Python 3.13.13, pytest-9.2.0, pluggy-1.7.0 -- S:\SympAkin\.venv\Scripts\python.exe
cachedir: .pytest_cache
rootdir: S:\SympAkin
plugins: anyio-4.16.0, huggingface_hub-2.8.0, platformdirs-4.15.1
collecting ... collected 20 items

medical_data_repository/10_tests/test_repository.py::test_registry_completeness_and_columns PASSED [  5%]
medical_data_repository/10_tests/test_repository.py::test_registry_access_status_consistency PASSED [ 10%]
medical_data_repository/10_tests/test_repository.py::test_download_integrity_no_false_completions PASSED [ 15%]
medical_data_repository/10_tests/test_repository.py::test_physical_file_audit_integrity PASSED [ 20%]
medical_data_repository/10_tests/test_repository.py::test_canonical_table_schemas PASSED [ 25%]
medical_data_repository/10_tests/test_repository.py::test_primary_key_uniqueness PASSED [ 30%]
medical_data_repository/10_tests/test_repository.py::test_foreign_key_referential_integrity PASSED [ 35%]
medical_data_repository/10_tests/test_repository.py::test_complete_record_provenance_coverage PASSED [ 40%]
medical_data_repository/10_tests/test_repository.py::test_dataset_level_processing_coverage PASSED [ 45%]
medical_data_repository/10_tests/test_repository.py::test_medical_entity_normalization PASSED [ 50%]
medical_data_repository/10_tests/test_repository.py::test_symptom_presence_states_and_no_fabricated_probabilities PASSED [ 55%]
medical_data_repository/10_tests/test_repository.py::test_patient_facing_question_classification_and_separation PASSED [ 60%]
medical_data_repository/10_tests/test_repository.py::test_question_answer_integrity PASSED [ 65%]
medical_data_repository/10_tests/test_repository.py::test_synthetic_not_labeled_real_clinical_and_split_isolation PASSED [ 70%]
medical_data_repository/10_tests/test_repository.py::test_cross_dataset_duplicate_lineage PASSED [ 75%]
medical_data_repository/10_tests/test_repository.py::test_synthetic_vs_real_separation PASSED [ 80%]
medical_data_repository/10_tests/test_repository.py::test_diagnosis_verification_labels PASSED [ 85%]
medical_data_repository/10_tests/test_repository.py::test_disease_research_eligibility_profiles PASSED [ 90%]
medical_data_repository/10_tests/test_repository.py::test_licensing_boundaries_and_restricted_isolation PASSED [ 95%]
medical_data_repository/10_tests/test_repository.py::test_provenance_duckdb_and_count_reconciliation PASSED [100%]

============================= 20 passed in 39.38s =============================
```
