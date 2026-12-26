/**
 * V7.0-A / V7.0-B Offline Voice Interaction & Lip-Sync Viseme Contracts (Sections 37-38).
 * Zero external cloud speech APIs and zero automatic microphone prompts in V6.0-C.
 */

import { VisemeFrame } from "@/stores/voiceStore";

export interface OfflineVoicePipelineContract {
  asrEngine: "LOCAL_OFFLINE_ONLY_PENDING_V7_0_A";
  ttsEngine: "LOCAL_OFFLINE_ONLY_PENDING_V7_0_B";
  microphoneAutoPromptProhibited: true;
  cloudSpeechApiProhibited: true;
  vramHeadroomMbApprox: 6767;
  supportedStates: ReadonlyArray<
    "UNREQUESTED" | "PERMISSION_DENIED" | "IDLE" | "RECORDING" | "TRANSCRIBING_PREVIEW" | "SPEAKING" | "CANCELLED" | "ERROR"
  >;
}

export const OFFLINE_VOICE_CONTRACT: OfflineVoicePipelineContract = {
  asrEngine: "LOCAL_OFFLINE_ONLY_PENDING_V7_0_A",
  ttsEngine: "LOCAL_OFFLINE_ONLY_PENDING_V7_0_B",
  microphoneAutoPromptProhibited: true,
  cloudSpeechApiProhibited: true,
  vramHeadroomMbApprox: 6767,
  supportedStates: [
    "UNREQUESTED",
    "PERMISSION_DENIED",
    "IDLE",
    "RECORDING",
    "TRANSCRIBING_PREVIEW",
    "SPEAKING",
    "CANCELLED",
    "ERROR",
  ],
};

export interface VisemeControllerInterface {
  applyVisemeFrame: (frame: VisemeFrame) => void;
  clearVisemes: () => void;
  getSupportedMorphTargets: () => string[];
}

export const EXPECTED_MORPH_TARGETS = [
  "eyeBlinkLeft",
  "eyeBlinkRight",
  "jawOpen",
  "mouthSmile",
  "browInnerUp",
  "browDownLeft",
  "browDownRight",
  "eyeLookInLeft",
  "eyeLookOutRight",
  "viseme_aa",
  "viseme_oh",
  "viseme_ee",
  "viseme_sil",
] as const;

/** Section 38 Explicit Gap Analysis: additional phoneme targets required before smooth V7.0 continuous TTS lip sync */
export const MISSING_SPEECH_ARTICULATION_TARGETS = [
  "viseme_PP",
  "viseme_FF",
  "viseme_TH",
  "viseme_DD",
  "viseme_kk",
  "viseme_CH",
  "viseme_SS",
  "viseme_nn",
  "viseme_RR",
  "mouthFunnel",
  "mouthPucker",
] as const;
