/**
 * V6.0-B Anatomy & Body Map Integration Contracts (Section 35 & V5.0-E-R Contract).
 * Foundation interface only — interactive 3D patient anatomy body map scheduled for V6.0-B.
 */

export interface BodyMapSelectionEvent {
  region_id: string;
  uberon_id: string | null;
  anatomical_label: string;
  laterality: "LEFT" | "RIGHT" | "BILATERAL" | "MIDLINE" | "UNSPECIFIED";
  orientation: "ANTERIOR" | "POSTERIOR";
  ddxplus_evidence_id: "E_55" | "E_57" | null;
  ddxplus_value_token: string | null;
  parent_pain_evidence_id: "E_53" | null;
  mapping_status: "MAPPED_DDXPLUS_TOKEN" | "CANONICAL_ONLY" | "UNSUPPORTED_V6_0_A_PLACEHOLDER";
}

export interface BodyMapSubmissionDraft {
  selections: BodyMapSelectionEvent[];
  severity?: "MILD" | "MODERATE" | "SEVERE" | null;
  duration_text?: string | null;
  requires_explicit_patient_confirmation: true;
  never_auto_diagnoses: true;
}

export const BODY_MAP_ANATOMY_MANIFEST = {
  version: "6.0-a-foundation",
  status: "UNDER_DEVELOPMENT_SCHEDULED_V6_0_B",
  lexicon_source: "nlp/data/terminology/anatomy_lexicon.parquet",
  uberon_entry_count: 15047,
  ddxplus_pain_location_tokens: 165,
  evidence_parent_requirement: "E_53 must remain confirmed/paired when submitting E_55 or E_57 body-map tokens",
  separate_from_doctor_mesh: true,
} as const;
