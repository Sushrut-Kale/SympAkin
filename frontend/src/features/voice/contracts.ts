/**
 * V7.0-A / V7.0-B Offline Voice Interaction & Lip-Sync Viseme Contracts.
 * Zero external cloud speech APIs and zero automatic microphone prompts.
 */

import { VisemeFrame } from "@/stores/voiceStore";

export interface OfflineVoicePipelineContract {
  asrEngine: "LOCAL_WHISPER_SAFETENSORS_OFFLINE";
  ttsEngine: "LOCAL_KOKORO_PIPER_ONNX_OFFLINE";
  microphoneAutoPromptProhibited: true;
  cloudSpeechApiProhibited: true;
  preliminaryJawEnvelopeActive: true;
  advancedPhonemeLipSyncPendingV7_0_B: true;
  vramHeadroomMbApprox: 6767;
  supportedStates: ReadonlyArray<
    "UNREQUESTED" | "PERMISSION_DENIED" | "IDLE" | "RECORDING" | "TRANSCRIBING_PREVIEW" | "SPEAKING" | "CANCELLED" | "ERROR"
  >;
}

export const OFFLINE_VOICE_CONTRACT: OfflineVoicePipelineContract = {
  asrEngine: "LOCAL_WHISPER_SAFETENSORS_OFFLINE",
  ttsEngine: "LOCAL_KOKORO_PIPER_ONNX_OFFLINE",
  microphoneAutoPromptProhibited: true,
  cloudSpeechApiProhibited: true,
  preliminaryJawEnvelopeActive: true,
  advancedPhonemeLipSyncPendingV7_0_B: true,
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

/** Section 5 / 34 Explicit Gap Analysis: additional phoneme targets required before V7.0-B smooth speech lip sync */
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
