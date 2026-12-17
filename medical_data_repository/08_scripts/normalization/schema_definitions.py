"""Canonical Parquet/JSONL schema definitions for 04_standardized and 05_integrated."""

from __future__ import annotations

import pyarrow as pa

DISEASES_SCHEMA = pa.schema(
    [
        ("disease_id", pa.string()),
        ("canonical_name", pa.string()),
        ("original_name", pa.string()),
        ("synonyms", pa.string()),
        ("description", pa.string()),
        ("disease_category", pa.string()),
        ("disease_subcategory", pa.string()),
        ("affected_body_system", pa.string()),
        ("ICD10_code", pa.string()),
        ("ICD11_code", pa.string()),
        ("SNOMED_CT_code", pa.string()),
        ("UMLS_CUI", pa.string()),
        ("MONDO_id", pa.string()),
        ("DOID", pa.string()),
        ("ORPHA_code", pa.string()),
        ("acute_or_chronic", pa.string()),
        ("severity_information", pa.string()),
        ("source_dataset_id", pa.string()),
        ("source_record_id", pa.string()),
        ("mapping_confidence", pa.float64()),
        ("mapping_method", pa.string()),
        ("validation_status", pa.string()),
    ]
)

SYMPTOMS_SCHEMA = pa.schema(
    [
        ("symptom_id", pa.string()),
        ("canonical_name", pa.string()),
        ("original_name", pa.string()),
        ("synonyms", pa.string()),
        ("layperson_description", pa.string()),
        ("medical_description", pa.string()),
        ("symptom_category", pa.string()),
        ("body_system", pa.string()),
        ("anatomical_location", pa.string()),
        ("HPO_id", pa.string()),
        ("SNOMED_CT_code", pa.string()),
        ("UMLS_CUI", pa.string()),
        ("MeSH_id", pa.string()),
        ("severity_scale", pa.string()),
        ("duration_type", pa.string()),
        ("source_dataset_id", pa.string()),
        ("source_record_id", pa.string()),
        ("mapping_confidence", pa.float64()),
        ("validation_status", pa.string()),
    ]
)

DISEASE_SYMPTOM_RELATIONS_SCHEMA = pa.schema(
    [
        ("relation_id", pa.string()),
        ("disease_id", pa.string()),
        ("symptom_id", pa.string()),
        ("relationship_type", pa.string()),
        ("symptom_presence_status", pa.string()),
        ("probability_symptom_given_disease", pa.float64()),
        ("probability_disease_given_symptom", pa.float64()),
        ("original_probability", pa.float64()),
        ("probability_type", pa.string()),
        ("frequency_category", pa.string()),
        ("frequency_lower_bound", pa.float64()),
        ("frequency_upper_bound", pa.float64()),
        ("likelihood_ratio_positive", pa.float64()),
        ("likelihood_ratio_negative", pa.float64()),
        ("numerator", pa.float64()),
        ("denominator", pa.float64()),
        ("sample_size", pa.int64()),
        ("confidence_interval_lower", pa.float64()),
        ("confidence_interval_upper", pa.float64()),
        ("age_group", pa.string()),
        ("sex", pa.string()),
        ("geographic_region", pa.string()),
        ("population_definition", pa.string()),
        ("symptom_severity", pa.string()),
        ("symptom_duration", pa.string()),
        ("symptom_onset", pa.string()),
        ("source_dataset_id", pa.string()),
        ("source_record_id", pa.string()),
        ("evidence_type", pa.string()),
        ("medical_validation_status", pa.string()),
        ("calculation_method", pa.string()),
        ("provenance_reference", pa.string()),
    ]
)

PATIENTS_SCHEMA = pa.schema(
    [
        ("patient_id", pa.string()),
        ("encounter_id", pa.string()),
        ("source_dataset_id", pa.string()),
        ("original_patient_id", pa.string()),
        ("age", pa.float64()),
        ("age_group", pa.string()),
        ("sex", pa.string()),
        ("chief_complaint", pa.string()),
        ("initial_symptom_id", pa.string()),
        ("medical_history", pa.string()),
        ("family_history", pa.string()),
        ("medication_history", pa.string()),
        ("allergy_history", pa.string()),
        ("lifestyle_factors", pa.string()),
        ("exposure_history", pa.string()),
        ("travel_history", pa.string()),
        ("vital_signs", pa.string()),
        ("laboratory_results", pa.string()),
        ("diagnosis_id", pa.string()),
        ("diagnosis_status", pa.string()),
        ("diagnosis_confirmation_method", pa.string()),
        ("triage_label", pa.string()),
        ("data_origin", pa.string()),
        ("original_split", pa.string()),
        ("permitted_usage", pa.string()),
    ]
)

PATIENT_EVIDENCE_SCHEMA = pa.schema(
    [
        ("evidence_id", pa.string()),
        ("patient_id", pa.string()),
        ("encounter_id", pa.string()),
        ("symptom_id", pa.string()),
        ("evidence_type", pa.string()),
        ("presence_status", pa.string()),
        ("severity", pa.string()),
        ("severity_scale", pa.string()),
        ("duration_value", pa.float64()),
        ("duration_unit", pa.string()),
        ("onset", pa.string()),
        ("progression", pa.string()),
        ("anatomical_location", pa.string()),
        ("pain_character", pa.string()),
        ("pain_radiation", pa.string()),
        ("aggravating_factors", pa.string()),
        ("relieving_factors", pa.string()),
        ("associated_symptoms", pa.string()),
        ("evidence_source", pa.string()),
        ("observation_time", pa.string()),
        ("source_dataset_id", pa.string()),
        ("source_record_id", pa.string()),
    ]
)

QUESTIONS_SCHEMA = pa.schema(
    [
        ("question_id", pa.string()),
        ("question_text", pa.string()),
        ("original_question_text", pa.string()),
        ("language", pa.string()),
        ("question_type", pa.string()),
        ("target_symptom_id", pa.string()),
        ("target_evidence_type", pa.string()),
        ("target_body_system", pa.string()),
        ("answer_type", pa.string()),
        ("answer_options", pa.string()),
        ("question_category", pa.string()),
        ("prerequisite_question_ids", pa.string()),
        ("prerequisite_evidence", pa.string()),
        ("clinical_context", pa.string()),
        ("source_dataset_id", pa.string()),
        ("source_record_id", pa.string()),
        ("question_origin", pa.string()),
        ("validation_status", pa.string()),
    ]
)

QUESTION_ANSWERS_SCHEMA = pa.schema(
    [
        ("qa_id", pa.string()),
        ("patient_id", pa.string()),
        ("encounter_id", pa.string()),
        ("dialogue_id", pa.string()),
        ("question_id", pa.string()),
        ("question_order", pa.int64()),
        ("original_answer", pa.string()),
        ("normalized_answer", pa.string()),
        ("answer_status", pa.string()),
        ("categorical_value", pa.string()),
        ("numerical_value", pa.float64()),
        ("measurement_unit", pa.string()),
        ("selected_options", pa.string()),
        ("response_uncertainty", pa.string()),
        ("source_dataset_id", pa.string()),
        ("source_record_id", pa.string()),
        ("annotation_method", pa.string()),
    ]
)

DIFFERENTIAL_DIAGNOSES_SCHEMA = pa.schema(
    [
        ("differential_id", pa.string()),
        ("patient_id", pa.string()),
        ("encounter_id", pa.string()),
        ("disease_id", pa.string()),
        ("rank", pa.int64()),
        ("original_score", pa.float64()),
        ("score_type", pa.string()),
        ("probability", pa.float64()),
        ("probability_origin", pa.string()),
        ("supporting_evidence_ids", pa.string()),
        ("contradictory_evidence_ids", pa.string()),
        ("unknown_evidence_ids", pa.string()),
        ("confirmed_diagnosis_flag", pa.bool_()),
        ("diagnosis_confirmation_method", pa.string()),
        ("source_dataset_id", pa.string()),
        ("source_record_id", pa.string()),
    ]
)

RISK_FACTORS_SCHEMA = pa.schema(
    [
        ("risk_factor_id", pa.string()),
        ("disease_id", pa.string()),
        ("risk_factor_name", pa.string()),
        ("risk_factor_type", pa.string()),
        ("demographic_group", pa.string()),
        ("exposure_definition", pa.string()),
        ("relative_risk", pa.float64()),
        ("odds_ratio", pa.float64()),
        ("confidence_interval", pa.string()),
        ("population", pa.string()),
        ("source_dataset_id", pa.string()),
        ("evidence_quality", pa.string()),
        ("provenance_reference", pa.string()),
    ]
)

TRIAGE_EVIDENCE_SCHEMA = pa.schema(
    [
        ("triage_id", pa.string()),
        ("disease_id", pa.string()),
        ("symptom_id", pa.string()),
        ("evidence_combination", pa.string()),
        ("original_triage_label", pa.string()),
        ("standardized_triage_label", pa.string()),
        ("source_guideline", pa.string()),
        ("source_version", pa.string()),
        ("population_scope", pa.string()),
        ("clinical_context", pa.string()),
        ("medical_validation_status", pa.string()),
        ("source_dataset_id", pa.string()),
        ("source_record_id", pa.string()),
    ]
)

DISEASE_PREVALENCE_SCHEMA = pa.schema(
    [
        ("prevalence_id", pa.string()),
        ("disease_id", pa.string()),
        ("prevalence_value", pa.float64()),
        ("incidence_value", pa.float64()),
        ("measurement_type", pa.string()),
        ("denominator", pa.float64()),
        ("population", pa.string()),
        ("age_group", pa.string()),
        ("sex", pa.string()),
        ("country", pa.string()),
        ("region", pa.string()),
        ("season", pa.string()),
        ("observation_year", pa.int64()),
        ("source_dataset_id", pa.string()),
        ("confidence_interval", pa.string()),
        ("estimation_method", pa.string()),
    ]
)

MEDICAL_ENTITY_MAPPINGS_SCHEMA = pa.schema(
    [
        ("mapping_id", pa.string()),
        ("entity_type", pa.string()),
        ("original_term", pa.string()),
        ("normalized_term", pa.string()),
        ("source_vocabulary", pa.string()),
        ("source_code", pa.string()),
        ("target_vocabulary", pa.string()),
        ("target_code", pa.string()),
        ("mapping_method", pa.string()),
        ("mapping_confidence", pa.float64()),
        ("mapping_status", pa.string()),
        ("source_dataset_id", pa.string()),
        ("reviewer_status", pa.string()),
    ]
)

RECORD_PROVENANCE_SCHEMA = pa.schema(
    [
        ("canonical_record_id", pa.string()),
        ("canonical_table", pa.string()),
        ("source_dataset_id", pa.string()),
        ("source_version", pa.string()),
        ("source_file", pa.string()),
        ("source_record_id", pa.string()),
        ("source_row_number", pa.int64()),
        ("transformation_id", pa.string()),
        ("transformation_timestamp", pa.string()),
        ("original_record_hash", pa.string()),
        ("license_id", pa.string()),
        ("data_origin", pa.string()),
        ("quality_flags", pa.string()),
    ]
)

ALLOWED_PRESENCE_STATUSES = {
    "PRESENT",
    "ABSENT",
    "UNKNOWN",
    "UNCERTAIN",
    "NOT_ASKED",
    "NOT_APPLICABLE",
}

ALLOWED_EVIDENCE_ORIGINS = {
    "REAL_CLINICAL",
    "REAL_ONLINE_CONSULTATION",
    "CLINICIAN_AUTHORED",
    "CLINICIAN_CURATED_KNOWLEDGE",
    "LITERATURE_MINED",
    "AGGREGATED_CLINICAL_STATISTICS",
    "SIMULATED_PATIENT",
    "SYNTHETIC_PROBABILISTIC",
    "LLM_GENERATED",
    "CROWDSOURCED",
    "DERIVED",
    "UNKNOWN",
}
