## `sympakin_ner_biomedbert_gold_plus_weak_s42`
- **Task**: `medical_ner`
- **Architecture**: `biomedbert-base-uncased-token-classification-bio` (base `microsoft/BiomedNLP-BiomedBERT-base-uncased-abstract-fulltext` @ `e1354b7a3a09`)
- **License Tier**: `RESEARCH_ONLY_MIXED_MEDMENTIONS_AND_PUBLIC_NCBI`
- **Validation Metrics**: `{"exact_tp": 9490, "exact_fp": 5725, "exact_fn": 6228, "precision": 0.6237, "recall": 0.6038, "micro_f1": 0.6136, "relaxed_f1": 0.7278, "macro_f1": 0.5093, "boundary_overlap_errors": 1766, "entity_type_confusions": 556, "per_label_f1": {"SYMPTOM": 0.5754, "CLINICAL_SIGN": 0.3131, "DISEASE": 0.7684, `
- **Known Limitations**: Gold NER trained on biomedical literature (MedMentions + NCBI Disease), not patient dialogue.; Zero gold ALLERGY or RISK_FACTOR spans available; 7 core entity classes supported.; Patient conversational language coverage requires V4.0-D hybrid rule+neural fusion.

## `sympakin_semantic_bge_small_en_v1_5_ft`
- **Task**: `semantic_matching_and_retrieval`
- **Architecture**: `bge-small-en-v1.5-siamese-biencoder` (base `BAAI/bge-small-en-v1.5` @ `5c38ec7c405e`)
- **License Tier**: `RESEARCH_ONLY_CHV_AND_CURATED_SYNONYMS`
- **Validation Metrics**: `{"threshold": 0.56, "total_pairs": 4810, "precision": 0.9707, "recall": 0.9327, "f1": 0.9514, "pr_auc": 0.9935, "roc_auc": 0.9907, "mean_pos_cos": 0.8725, "mean_hard_neg_cos": 0.3571, "mean_random_neg_cos": 0.144, "hard_negative_fp_rate": 0.2857, "hard_negative_count": 35, "random_negative_fp_rate":`
- **Known Limitations**: Hard negative false positives require top1-vs-top2 margin abstention & explicit symptom clarification.; Never replaces clinical disambiguation for confusable pairs (e.g., dizziness vs vertigo).

## `sympakin_context_assertion_distilbert`
- **Task**: `clinical_assertion_classification`
- **Architecture**: `distilbert-base-uncased-sequence-classification` (base `distilbert/distilbert-base-uncased` @ `12040accade4`)
- **License Tier**: `UNRESTRICTED_SIMULATED_DIALOGUE_WEAK_LABELS`
- **Validation Metrics**: `{"run_name": "distilbert_assertion", "model_type": "TRANSFORMER_DISTILBERT", "labels": ["PRESENT", "ABSENT", "UNCERTAIN", "UNKNOWN"], "best_epoch": 3, "accuracy": 0.9587, "macro_f1": 0.7242, "weighted_f1": 0.9547, "calibration_metrics": {"ece_15bins": 0.01775, "brier_score": 0.07628, "nll": 0.1765},`
- **Known Limitations**: Trained strictly on LOCAL_WEAK_SUPERVISION_1.0.0 cues; metrics measure agreement with weak labels rather than gold clinician judgment.; Rule-based NegEx clause guards remain mandatory in hybrid safety validation.

## `sympakin_dialogue_answer_distilbert`
- **Task**: `dialogue_answer_understanding`
- **Architecture**: `distilbert-base-uncased-sequence-classification` (base `distilbert/distilbert-base-uncased` @ `12040accade4`)
- **License Tier**: `UNRESTRICTED_DIALOGUE_WEAK_LABELS`
- **Validation Metrics**: `{"run_name": "distilbert_answer", "model_type": "TRANSFORMER_DISTILBERT", "labels": ["POSITIVE_OR_INFORMATIVE", "NEGATIVE_ANSWER", "UNCERTAIN"], "best_epoch": 1, "accuracy": 0.996, "macro_f1": 0.995, "weighted_f1": 0.996, "calibration_metrics": {"ece_15bins": 0.00402, "brier_score": 0.00803, "nll": `
- **Known Limitations**: Trained on LOCAL_WEAK_SUPERVISION_1.0.0 labels over heterogeneous dialogue turns; not clinically validated.
