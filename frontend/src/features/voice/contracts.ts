/**
 * V7.0-A / V7.0-B Offline Voice & Doctor Viseme Contracts (Sections 36-37).
 * Strictly no cloud/external speech services and no browser ASR calls until V7.0.
 */

import { VisemeFrame } from "@/stores/voiceStore";

export interface OfflineVoicePipelineContract {
  asrEngine: "LOCAL_OFFLINE_ONLY_PENDING_V7_0_A";
  ttsEngine: "LOCAL_OFFLINE_ONLY_PENDING_V7_0_B";
  microphoneAutoPromptProhibited: true;
  cloudSpeechApiProhibited: true;
  vramHeadroomMbApprox: 6767; // 8151 MB RTX 5050 - 1384 MB CUDA NLP worker
}

export const OFFLINE_VOICE_CONTRACT: OfflineVoicePipelineContract = {
  asrEngine: "LOCAL_OFFLINE_ONLY_PENDING_V7_0_A",
  ttsEngine: "LOCAL_OFFLINE_ONLY_PENDING_V7_0_B",
  microphoneAutoPromptProhibited: true,
  cloudSpeechApiProhibited: true,
  vramHeadroomMbApprox: 6767,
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
