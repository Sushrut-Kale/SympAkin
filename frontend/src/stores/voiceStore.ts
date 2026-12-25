import { create } from "zustand";

/** Future Section 36-37 Voice & Viseme Foundation (inactive until V7.0-A / V7.0-B). */
export interface VisemeFrame {
  audio_id: string | null;
  playback_time: number;
  duration: number;
  viseme_id: string | null;
  viseme_weight: number;
  speech_state: "IDLE" | "SYNTHESIZING" | "PLAYING" | "INTERRUPTED";
  interruption_event: boolean;
}

export interface VoiceFoundationState {
  microphonePermission: "NOT_REQUESTED" | "GRANTED" | "DENIED" | "UNAVAILABLE";
  recordingState: "IDLE" | "UNAVAILABLE_V7_0_A";
  sttState: "IDLE" | "UNAVAILABLE_V7_0_A";
  transcriptionPreview: string;
  transcriptionUncertainty: number | null;
  ttsPlaybackState: "IDLE" | "UNAVAILABLE_V7_0_B";
  activeViseme: VisemeFrame;
  requestMicrophoneNote: () => void;
  setVisemeFrame: (frame: Partial<VisemeFrame>) => void;
  interruptSpeech: () => void;
}

export const useVoiceStore = create<VoiceFoundationState>((set) => ({
  microphonePermission: "NOT_REQUESTED",
  recordingState: "UNAVAILABLE_V7_0_A",
  sttState: "UNAVAILABLE_V7_0_A",
  transcriptionPreview: "",
  transcriptionUncertainty: null,
  ttsPlaybackState: "UNAVAILABLE_V7_0_B",
  activeViseme: {
    audio_id: null,
    playback_time: 0,
    duration: 0,
    viseme_id: null,
    viseme_weight: 0,
    speech_state: "IDLE",
    interruption_event: false,
  },
  requestMicrophoneNote: () =>
    set({
      // Never prompt browser microphone until V7.0-A functional offline ASR exists (Section 36)
      microphonePermission: "NOT_REQUESTED",
      recordingState: "UNAVAILABLE_V7_0_A",
    }),
  setVisemeFrame: (frame) =>
    set((s) => ({
      activeViseme: { ...s.activeViseme, ...frame },
    })),
  interruptSpeech: () =>
    set((s) => ({
      activeViseme: {
        ...s.activeViseme,
        viseme_weight: 0,
        speech_state: "INTERRUPTED",
        interruption_event: true,
      },
    })),
}));
