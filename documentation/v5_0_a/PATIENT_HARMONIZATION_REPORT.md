# Cross-Source Patient Harmonization Report
View/streaming schema across `6` sources without duplicating 26M rows:
```json
{
  "schema_version": "5.0.0-a",
  "materialization_policy": "VIEW_AND_STREAMING_BACKED_ZERO_DUPLICATION",
  "canonical_fields": [
    "internal_patient_record_id",
    "surrogate_patient_id",
    "source_dataset_id",
    "canonical_disease_id",
    "disease_target_status",
    "canonical_symptom_observations",
    "original_symptom_observations",
    "presence_status_6val",
    "clinical_attributes",
    "demographic_attributes",
    "temporal_context",
    "clinical_setting",
    "evidence_origin",
    "split_assignment",
    "license_profile",
    "provenance_reference"
  ]
}
```
