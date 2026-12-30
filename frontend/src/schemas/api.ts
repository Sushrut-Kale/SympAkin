import { z } from "zod";

export const ResearchModeSchema = z.enum([
  "LEGACY_BAYESIAN",
  "DDXPLUS_MODEL_COMPARISON",
  "EXPANDED_ASSOCIATION_RESEARCH",
  "NHAMCS_ED_RESEARCH",
  "NAMCS_AMBULATORY_RESEARCH",
  "PHENOTYPE_CONDITIONAL_RESEARCH",
  "BAYESIAN_WITH_ASSOCIATION_SHADOW",
  "MULTI_ENGINE_RESEARCH",
]);
export type ResearchMode = z.infer<typeof ResearchModeSchema>;

export const PresenceStatusSchema = z.enum([
  "PRESENT",
  "ABSENT",
  "UNKNOWN",
  "UNCERTAIN",
  "NOT_ASKED",
  "NOT_APPLICABLE",
]);
export type PresenceStatus = z.infer<typeof PresenceStatusSchema>;

export const SafetyScreenSchema = z
  .object({
    status: z.string(),
    escalation_required: z.boolean().default(false),
    triggered_rules: z.array(z.record(z.string(), z.any())).default([]),
    warnings: z.array(z.string()).default([]),
    ood_detected: z.boolean().default(false),
    contradictory_evidence: z.boolean().default(false),
    requires_clinician_review: z.boolean().default(true),
  })
  .passthrough();
export type SafetyScreen = z.infer<typeof SafetyScreenSchema>;

export const ProposalSchema = z
  .object({
    proposal_id: z.string(),
    session_id: z.string().optional(),
    evidence_id: z.string(),
    canonical_concept_id: z.string().optional(),
    proposed_assertion: PresenceStatusSchema,
    proposed_value: z.union([z.string(), z.number(), z.null()]).optional(),
    original_span: z
      .object({
        text: z.string().optional(),
        start: z.number().nullable().optional(),
        end: z.number().nullable().optional(),
      })
      .passthrough()
      .optional(),
    confidence: z.record(z.string(), z.any()).optional(),
    mapping_confidence: z.number().optional(),
    ambiguity_status: z.string().optional(),
    status: z.string(),
    is_correction_proposal: z.boolean().optional(),
    supersedes_proposal_id: z.string().nullable().optional(),
    expires_at: z.string().optional(),
  })
  .passthrough();
export type EvidenceProposal = z.infer<typeof ProposalSchema>;

export const PendingQuestionOptionSchema = z.union([
  z.string(),
  z.number(),
  z
    .object({
      value: z.union([z.string(), z.number()]).optional(),
      code: z.string().optional(),
      label: z.string().optional(),
      meaning: z.string().optional(),
    })
    .passthrough(),
]);

export const PendingQuestionSchema = z
  .object({
    evidence_id: z.string(),
    question_text: z.string(),
    displayed_question: z.string().optional(),
    data_type: z.string(),
    possible_values: z.array(PendingQuestionOptionSchema).default([]),
    expected_information_gain_bits: z.number().optional(),
    reason: z.string().optional(),
  })
  .passthrough();
export type PendingQuestion = z.infer<typeof PendingQuestionSchema>;

export const ClarificationOptionSchema = z.union([
  z.string(),
  z
    .object({
      label: z.string(),
      concept_id: z.string().optional(),
      evidence_id: z.string().optional(),
      backend_evidence_id: z.string().optional(),
    })
    .passthrough(),
]);

export const ClarificationRequestSchema = z
  .object({
    clarification_id: z.string(),
    category: z.string().optional(),
    reason: z.string().optional(),
    trigger_text: z.string().optional(),
    prompt: z.string(),
    options: z.array(ClarificationOptionSchema).default([]),
    attempt: z.number().optional(),
    max_attempts: z.number().optional(),
  })
  .passthrough();
export type ClarificationRequest = z.infer<typeof ClarificationRequestSchema>;

export const ConversationTurnResponseSchema = z
  .object({
    contract_version: z.string().default("4.1.0"),
    session_id: z.string(),
    session_token: z.string().nullable().optional(),
    revision: z.number(),
    turn_id: z.number(),
    dialogue_state: z.string(),
    recognized_intents: z.array(z.string()).default([]),
    assistant_message: z.string(),
    speech_friendly_text: z.string(),
    response_type: z.string(),
    pending_question: PendingQuestionSchema.nullable().optional(),
    pending_proposals: z.array(ProposalSchema).default([]),
    clarification_request: ClarificationRequestSchema.nullable().optional(),
    confirmed_evidence_count: z.number(),
    unsupported_observations: z.array(z.record(z.string(), z.any())).default([]),
    safety_status: SafetyScreenSchema,
    assessment_status: z.string(),
    allowed_actions: z.array(z.string()).default([]),
    requires_confirmation: z.boolean(),
    degraded_mode: z.boolean().default(false),
    model_versions: z.record(z.string(), z.any()).default({}),
    differential_summary: z.array(z.record(z.string(), z.any())).default([]),
    research_disclaimer: z.string(),
    presentation_metadata: z.record(z.string(), z.any()).default({}),
    idempotent_replay: z.boolean().default(false),
  })
  .passthrough();
export type ConversationTurnResponse = z.infer<typeof ConversationTurnResponseSchema>;

export const ConversationStateResponseSchema = z
  .object({
    session_id: z.string(),
    revision: z.number(),
    turn_number: z.number(),
    dialogue_state: z.string(),
    current_pending_question: PendingQuestionSchema.nullable().optional(),
    current_question_type: z.string().nullable().optional(),
    current_question_options: z.array(PendingQuestionOptionSchema).default([]),
    confirmed_observations: z.record(z.string(), z.record(z.string(), z.any())).default({}),
    confirmed_attributes: z.record(z.string(), z.any()).default({}),
    pending_evidence_proposals: z.array(ProposalSchema).default([]),
    rejected_observations: z.array(z.record(z.string(), z.any())).default([]),
    superseded_observations: z.array(z.record(z.string(), z.any())).default([]),
    pending_clarifications: z.array(ClarificationRequestSchema).default([]),
    unsupported_medical_concepts: z.array(z.record(z.string(), z.any())).default([]),
    patient_corrections: z.array(z.record(z.string(), z.any())).default([]),
    contradictions: z.array(z.record(z.string(), z.any())).default([]),
    previously_asked_questions: z.array(z.record(z.string(), z.any())).default([]),
    skipped_questions: z.array(z.any()).default([]),
    progress_guard: z.record(z.string(), z.any()).default({}),
    safety_status: SafetyScreenSchema,
    assessment_stopping_status: z.string().nullable().optional(),
    active_model_version: z.string().optional(),
    license_profile: z.string().optional(),
    created_at: z.string().optional(),
  })
  .passthrough();
export type ConversationStateResponse = z.infer<typeof ConversationStateResponseSchema>;

export const ObservationSummaryItemSchema = z
  .object({
    evidence_id: z.string(),
    question_en: z.string(),
    presence_status: z.string(),
    value: z.union([z.string(), z.number(), z.null()]).optional(),
  })
  .passthrough();

export const ConversationSummaryResponseSchema = z
  .object({
    session_id: z.string(),
    initial_complaint: z.string(),
    confirmed_present_symptoms: z.array(ObservationSummaryItemSchema).default([]),
    confirmed_absent_symptoms: z.array(ObservationSummaryItemSchema).default([]),
    confirmed_clinical_attributes: z.record(z.string(), z.any()).default({}),
    uncertain_observations: z.array(ObservationSummaryItemSchema).default([]),
    historical_observations: z.array(z.record(z.string(), z.any())).default([]),
    unsupported_observations: z.array(z.record(z.string(), z.any())).default([]),
    pending_unconfirmed_proposals: z.array(ProposalSchema).default([]),
    unresolved_ambiguities: z.array(z.record(z.string(), z.any())).default([]),
    confirmed_corrections: z.array(z.record(z.string(), z.any())).default([]),
    safety_status: SafetyScreenSchema,
    assessment_completeness: z.string(),
    research_disclaimer: z.string(),
    multi_engine_research_summary: z.record(z.string(), z.any()).optional(),
  })
  .passthrough();
export type ConversationSummaryResponse = z.infer<typeof ConversationSummaryResponseSchema>;

export const EvidenceLedgerEntrySchema = z
  .object({
    observation_id: z.string(),
    canonical_concept_id: z.string(),
    original_source_concept: z.string(),
    evidence_state: z.string(),
    original_text_span: z.string().nullable().optional(),
    confirmation_status: z.string(),
    experiencer: z.string().optional(),
    temporality: z.string().optional(),
    anatomical_location: z.string().nullable().optional(),
    provenance: z.string().optional(),
    supersession_status: z.string().optional(),
    timestamp: z.string().optional(),
  })
  .passthrough();

export const EvidenceLedgerResponseSchema = z.object({
  session_id: z.string(),
  revision: z.number(),
  confirmed_count: z.number(),
  total_ledger_records: z.number(),
  entries: z.array(EvidenceLedgerEntrySchema),
});
export type EvidenceLedgerResponse = z.infer<typeof EvidenceLedgerResponseSchema>;

export const EvidenceConfirmResponseSchema = z
  .object({
    session_id: z.string(),
    state: z.string(),
    revision: z.number(),
    questions_asked: z.number().optional(),
    shannon_entropy_bits: z.number().optional(),
    safety_screen: SafetyScreenSchema.optional(),
    next_question: PendingQuestionSchema.nullable().optional(),
    stopping_reason: z.string().nullable().optional(),
    clarification_requests: z.array(ClarificationRequestSchema).default([]),
    idempotent_replay: z.boolean().default(false),
    confirmed_items_count: z.number().optional(),
    rejected_items_count: z.number().optional(),
    corrected_items_count: z.number().optional(),
    correction_confirmation_required: z.boolean().optional(),
    staged_correction_proposals: z.array(ProposalSchema).default([]),
    pending_proposals: z.array(ProposalSchema).default([]),
  })
  .passthrough();
export type EvidenceConfirmResponse = z.infer<typeof EvidenceConfirmResponseSchema>;

export const DifferentialCandidateSchema = z
  .object({
    rank: z.number(),
    disease_id: z.string(),
    canonical_name: z.string(),
    calibrated_benchmark_score: z.number(),
    score_semantics: z.string(),
    kg_profile: z.record(z.string(), z.any()).nullable().optional(),
  })
  .passthrough();

export const DifferentialResponseSchema = z
  .object({
    session_id: z.string(),
    state: z.string(),
    shannon_entropy_bits: z.number(),
    abstained: z.boolean(),
    stopping_reason: z.string().nullable(),
    candidates: z.array(DifferentialCandidateSchema),
    tier_b_associations: z.array(z.record(z.string(), z.any())).default([]),
    research_disclaimer: z.string(),
  })
  .passthrough();
export type DifferentialResponse = z.infer<typeof DifferentialResponseSchema>;

export const HealthReadyResponseSchema = z
  .object({
    status: z.string(),
    sqlite_integrity_ok: z.boolean(),
    safety_subsystem: z.string(),
    model_loaded: z.string(),
    association_readiness: z
      .object({
        state: z.string(),
        warmed_bundles: z.array(z.string()).default([]),
        last_error: z.string().nullable().optional(),
      })
      .optional(),
  })
  .passthrough();
export type HealthReadyResponse = z.infer<typeof HealthReadyResponseSchema>;

export const ReasoningStatusResponseSchema = z
  .object({
    release_id: z.string(),
    default_research_mode: z.string(),
    activation_policy: z.string(),
    registered_engines_count: z.number(),
    default_active_engines: z.array(z.string()),
    runtime_artifacts: z.record(z.string(), z.any()).optional(),
    association_readiness: z.record(z.string(), z.any()).optional(),
    offline_only: z.boolean(),
  })
  .passthrough();
export type ReasoningStatusResponse = z.infer<typeof ReasoningStatusResponseSchema>;

export const SpatialObservationRecordSchema = z
  .object({
    spatial_observation_id: z.string(),
    region_id: z.string(),
    display_name: z.string(),
    anatomical_system: z.string(),
    layer: z.enum(["surface", "skeletal", "muscular", "organs"]),
    selected_structure_id: z.string().nullable().optional(),
    laterality: z.string(),
    surface_orientation: z.string(),
    symptom_type: z.string(),
    presence_status: z.enum(["PRESENT", "ABSENT", "UNCERTAIN"]),
    severity: z.number().nullable().optional(),
    duration: z.string().nullable().optional(),
    onset: z.string().nullable().optional(),
    frequency: z.string().nullable().optional(),
    radiation_region_id: z.string().nullable().optional(),
    ontology_source: z.string(),
    ontology_concept_id: z.string().nullable().optional(),
    ontology_label: z.string().nullable().optional(),
    mapping_type: z.string(),
    mapping_status: z.enum(["SUPPORTED", "PARTIAL_BROADER", "UNSUPPORTED"]),
    confirmation_status: z.enum(["PENDING_CONFIRMATION", "CONFIRMED", "REJECTED", "SUPERSEDED", "UNSUPPORTED"]),
    mapped_evidence_ids: z.array(z.string()).default([]),
    mapped_location_token: z.string().nullable().optional(),
    contradiction_warning: z.string().nullable().optional(),
    duplicate_suppressed: z.boolean().default(false),
    unsupported_reason: z.string().nullable().optional(),
    proposal_ids: z.array(z.string()).default([]),
    created_at: z.string(),
    updated_at: z.string(),
  })
  .passthrough();
export type SpatialObservationRecord = z.infer<typeof SpatialObservationRecordSchema>;

export const AnatomicalRegionSpecSchema = z
  .object({
    region_id: z.string(),
    display_name: z.string(),
    anatomical_system: z.string(),
    parent_region_id: z.string().nullable().optional(),
    mesh_node_ids: z.array(z.string()).default([]),
    laterality: z.string(),
    surface_orientation: z.string(),
    ontology_source: z.string(),
    ontology_concept_id: z.string().nullable().optional(),
    ontology_label: z.string().nullable().optional(),
    mapping_type: z.string(),
    supported_symptom_types: z.array(z.string()).default([]),
    ddxplus_location_tokens: z.record(z.string(), z.string()).default({}),
    backend_mapping_status: z.enum(["SUPPORTED", "PARTIAL_BROADER", "UNSUPPORTED"]),
    source_provenance: z.string(),
    review_status: z.string(),
    camera_focus: z.array(z.number()).default([0, 1.0, 0]),
  })
  .passthrough();
export type AnatomicalRegionSpec = z.infer<typeof AnatomicalRegionSpecSchema>;

export const AnatomyRegionsResponseSchema = z
  .object({
    region_count: z.number(),
    supported_count: z.number(),
    partial_count: z.number(),
    unsupported_count: z.number(),
    supported_symptom_types: z.array(z.string()),
    layers: z.record(z.string(), z.record(z.string(), z.any())),
    regions: z.array(AnatomicalRegionSpecSchema),
    ontology_provenance: z.string(),
  })
  .passthrough();
export type AnatomyRegionsResponse = z.infer<typeof AnatomyRegionsResponseSchema>;

export const AnatomyObserveResponseSchema = z
  .object({
    session_id: z.string(),
    state: z.string(),
    revision: z.number(),
    shannon_entropy_bits: z.number(),
    safety_screen: SafetyScreenSchema,
    spatial_observation: SpatialObservationRecordSchema,
    pending_proposals: z.array(ProposalSchema).default([]),
    proposed_evidence: z.array(ProposalSchema).default([]),
    spatial_observations: z.array(SpatialObservationRecordSchema).default([]),
    unsupported_observations: z.array(SpatialObservationRecordSchema).default([]),
    clarification_requests: z.array(ClarificationRequestSchema).default([]),
    requires_confirmation: z.boolean(),
    confirmation_policy: z.string().default("POLICY_C_CONFIRMATION_FIRST"),
    duplicate_suppressed: z.boolean().default(false),
    doctor_cue: z.string(),
    research_disclaimer: z.string(),
    idempotent_replay: z.boolean().default(false),
  })
  .passthrough();
export type AnatomyObserveResponse = z.infer<typeof AnatomyObserveResponseSchema>;

/** Discriminated proposal action union matching DEF_01 backend immutability contracts strictly. */
export type ProposalActionItem =
  | { proposal_id: string; action: "CONFIRM" }
  | { proposal_id: string; action: "REJECT"; reason?: string }
  | {
      action: "CORRECT";
      proposal_id?: string;
      evidence_id?: string;
      presence_status: "PRESENT" | "ABSENT" | "UNKNOWN" | "UNCERTAIN";
      value?: string | number | null;
      reason?: string;
    };

export const VoiceStatusResponseSchema = z
  .object({
    available: z.boolean(),
    status: z.string(),
    offline_only: z.boolean().default(true),
    asr_ready: z.boolean().default(false),
    tts_ready: z.boolean().default(false),
    vad_ready: z.boolean().default(false),
    text_fallback_ready: z.boolean().default(true),
    asr_model: z.string().nullable().optional(),
    asr_device: z.string().nullable().optional(),
    asr_identity: z.record(z.string(), z.any()).nullable().optional(),
    tts_marathi_quantized_q8: z.boolean().optional(),
    onnx_intra_threads: z.number().optional(),
  })
  .passthrough();
export type VoiceStatusResponse = z.infer<typeof VoiceStatusResponseSchema>;

export const VoiceCapabilitiesResponseSchema = z
  .object({
    candidate_id: z.string().default("SYMPAKIN_OFFLINE_VOICE_V7_0_A_DEV"),
    offline_only: z.boolean().default(true),
    available: z.boolean().default(false),
    asr_models: z.array(z.string()).default([]),
    tts_engines: z.array(z.string()).default([]),
    tts_voices: z.array(z.string()).default([]),
    speech_rate_range: z.array(z.number()).default([0.75, 1.35]),
    max_audio_bytes: z.number().default(10 * 1024 * 1024),
    max_audio_seconds: z.number().default(60),
  })
  .passthrough();
export type VoiceCapabilitiesResponse = z.infer<typeof VoiceCapabilitiesResponseSchema>;

export const VoiceTranscribeResponseSchema = z
  .object({
    request_id: z.string(),
    has_speech: z.boolean(),
    transcript: z.string(),
    raw_transcript: z.string(),
    segments: z.array(z.record(z.string(), z.any())).default([]),
    language: z.string().default("en"),
    confidence_signal: z.number(),
    low_confidence: z.boolean(),
    confidence_note: z.string(),
    model_id: z.string(),
    device: z.string(),
    latency_ms: z.number(),
    audio_duration_sec: z.number(),
    real_time_factor: z.number(),
    vad: z
      .object({
        engine: z.string(),
        has_speech: z.boolean(),
        speech_ratio: z.number(),
        speech_duration_sec: z.number(),
      })
      .passthrough(),
    preprocessing_warnings: z.array(z.string()).default([]),
    review_required: z.boolean().default(true),
    evidence_mutated: z.boolean().default(false),
    safety_preview: SafetyScreenSchema.nullable().optional(),
  })
  .passthrough();
export type VoiceTranscribeResponse = z.infer<typeof VoiceTranscribeResponseSchema>;

export const SpeechVisemeSpanSchema = z.object({
  viseme_id: z.string(),
  start_sec: z.number(),
  end_sec: z.number(),
  jaw_hint: z.number().optional(),
  is_bilabial: z.boolean().optional(),
  phonemes: z.array(z.string()).default([]),
});

export const SpeechAnimationTimelineSchema = z
  .object({
    timeline_version: z.string().default("1.0.0"),
    utterance_id: z.string(),
    session_id: z.string().nullable().optional(),
    audio_id: z.string().optional(),
    normalized_text: z.string().default(""),
    voice_id: z.string().default(""),
    sample_rate: z.number().default(24000),
    audio_duration_sec: z.number(),
    alignment_method: z.string(),
    alignment_quality_status: z.string(),
    phonemizer: z.string().optional(),
    phonemes: z
      .array(
        z.object({
          phoneme: z.string(),
          viseme_id: z.string(),
          start_sec: z.number(),
          end_sec: z.number(),
        }),
      )
      .default([]),
    visemes: z.array(SpeechVisemeSpanSchema).default([]),
    valid: z.boolean().default(true),
  })
  .passthrough();
export type SpeechAnimationTimeline = z.infer<typeof SpeechAnimationTimelineSchema>;

export const VoiceSynthesizeResponseSchema = z
  .object({
    request_id: z.string(),
    utterance_id: z.string(),
    audio_base64: z.string(),
    content_type: z.string(),
    sample_rate: z.number(),
    duration_seconds: z.number(),
    latency_ms: z.number(),
    time_to_first_audio_ms: z.number(),
    first_playable_audio_ms: z.number().nullable().optional(),
    engine: z.string(),
    voice_id: z.string(),
    voice_license: z.string().nullable().optional(),
    speech_rate: z.number(),
    original_text: z.string(),
    normalized_text: z.string(),
    sentence_timings: z
      .array(
        z.object({
          index: z.number(),
          text: z.string(),
          start_sec: z.number(),
          end_sec: z.number(),
        }),
      )
      .default([]),
    envelope_50ms: z.array(z.number()).default([]),
    speech_timeline: SpeechAnimationTimelineSchema.nullable().optional(),
  })
  .passthrough();
export type VoiceSynthesizeResponse = z.infer<typeof VoiceSynthesizeResponseSchema>;
