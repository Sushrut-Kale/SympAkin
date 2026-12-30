import { create } from "zustand";
import { SafetyScreen, VoiceTranscribeResponse } from "@/schemas/api";

export interface VisemeFrame {
  audio_id: string | null;
  playback_time: number;
  duration: number;
  viseme_id: string | null;
  viseme_weight: number;
  speech_state: "IDLE" | "SYNTHESIZING" | "PLAYING" | "INTERRUPTED";
  interruption_event: boolean;
}

export interface SentenceTimingSpan {
  index: number;
  text: string;
  start_sec: number;
  end_sec: number;
}

export interface VoiceState {
  microphonePermission: "NOT_REQUESTED" | "GRANTED" | "DENIED" | "UNAVAILABLE";
  recordingState: "IDLE" | "REQUESTING_PERMISSION" | "RECORDING" | "PROCESSING_ASR" | "REVIEW_TRANSCRIPT" | "ERROR";
  recordingSeconds: number;
  waveformBins: number[];
  transcriptionPreview: string;
  rawTranscript: string;
  transcriptionUncertainty: number | null;
  lowConfidence: boolean;
  confidenceNote: string;
  asrMeta: { model_id: string; device: string; latency_ms: number; speech_ratio: number } | null;
  safetyPreview: SafetyScreen | null;
  voiceError: string | null;

  // TTS Playback State
  ttsPlaybackState: "IDLE" | "SYNTHESIZING" | "PLAYING" | "PAUSED" | "INTERRUPTED" | "ERROR";
  activeUtteranceId: string | null;
  activeSubtitle: string;
  activeSentenceTimings: SentenceTimingSpan[];
  audioDurationSec: number;
  playbackPositionSec: number;
  lastSynthesizedText: string | null;

  // User Voice Preferences (session-local, zero automatic mic prompts)
  autoSpeakResponses: boolean;
  muted: boolean;
  volume: number;
  speechRate: number;
  selectedVoice: string;
  hasUserGestureConsent: boolean;

  activeViseme: VisemeFrame;

  setMicrophonePermission: (perm: VoiceState["microphonePermission"]) => void;
  setRecordingState: (st: VoiceState["recordingState"], err?: string | null) => void;
  setRecordingProgress: (sec: number, bins: number[]) => void;
  setTranscriptionResult: (res: VoiceTranscribeResponse) => void;
  setEditedTranscript: (text: string) => void;
  clearTranscriptReview: () => void;

  setTtsPlaybackState: (st: VoiceState["ttsPlaybackState"], err?: string | null) => void;
  startPlaybackMetadata: (meta: {
    utteranceId: string;
    subtitle: string;
    durationSec: number;
    timings: SentenceTimingSpan[];
  }) => void;
  setPlaybackPosition: (posSec: number, envWeight?: number) => void;
  setPreferences: (prefs: Partial<Pick<VoiceState, "autoSpeakResponses" | "muted" | "volume" | "speechRate" | "selectedVoice" | "hasUserGestureConsent">>) => void;
  setVisemeFrame: (frame: Partial<VisemeFrame>) => void;
  interruptSpeech: () => void;
  resetAllVoiceState: () => void;
}

const DEFAULT_VISEME: VisemeFrame = {
  audio_id: null,
  playback_time: 0,
  duration: 0,
  viseme_id: null,
  viseme_weight: 0,
  speech_state: "IDLE",
  interruption_event: false,
};

export const useVoiceStore = create<VoiceState>((set) => ({
  microphonePermission: "NOT_REQUESTED",
  recordingState: "IDLE",
  recordingSeconds: 0,
  waveformBins: [],
  transcriptionPreview: "",
  rawTranscript: "",
  transcriptionUncertainty: null,
  lowConfidence: false,
  confidenceNote: "",
  asrMeta: null,
  safetyPreview: null,
  voiceError: null,

  ttsPlaybackState: "IDLE",
  activeUtteranceId: null,
  activeSubtitle: "",
  activeSentenceTimings: [],
  audioDurationSec: 0,
  playbackPositionSec: 0,
  lastSynthesizedText: null,

  autoSpeakResponses: true,
  muted: false,
  volume: 0.9,
  speechRate: 1.0,
  selectedVoice: "en_US-ryan-medium",
  hasUserGestureConsent: false,

  activeViseme: { ...DEFAULT_VISEME },

  setMicrophonePermission: (microphonePermission) => set({ microphonePermission }),
  setRecordingState: (recordingState, err = null) => set({ recordingState, voiceError: err }),
  setRecordingProgress: (recordingSeconds, waveformBins) => set({ recordingSeconds, waveformBins }),

  setTranscriptionResult: (res) =>
    set({
      recordingState: "REVIEW_TRANSCRIPT",
      transcriptionPreview: res.transcript,
      rawTranscript: res.raw_transcript,
      transcriptionUncertainty: res.confidence_signal,
      lowConfidence: res.low_confidence,
      confidenceNote: res.confidence_note,
      asrMeta: {
        model_id: res.model_id,
        device: res.device,
        latency_ms: res.latency_ms,
        speech_ratio: res.vad.speech_ratio,
      },
      safetyPreview: res.safety_preview ?? null,
      voiceError: res.has_speech ? null : res.confidence_note,
    }),

  setEditedTranscript: (transcriptionPreview) => set({ transcriptionPreview }),

  clearTranscriptReview: () =>
    set({
      recordingState: "IDLE",
      transcriptionPreview: "",
      rawTranscript: "",
      transcriptionUncertainty: null,
      lowConfidence: false,
      confidenceNote: "",
      asrMeta: null,
      safetyPreview: null,
      recordingSeconds: 0,
      waveformBins: [],
      voiceError: null,
    }),

  setTtsPlaybackState: (ttsPlaybackState, err = null) =>
    set((s) => ({
      ttsPlaybackState,
      voiceError: err,
      activeViseme:
        ttsPlaybackState === "IDLE" || ttsPlaybackState === "PAUSED" || ttsPlaybackState === "INTERRUPTED" || ttsPlaybackState === "ERROR"
          ? { ...s.activeViseme, viseme_weight: 0, viseme_id: null, speech_state: ttsPlaybackState === "INTERRUPTED" ? "INTERRUPTED" : "IDLE" }
          : s.activeViseme,
    })),

  startPlaybackMetadata: ({ utteranceId, subtitle, durationSec, timings }) =>
    set({
      ttsPlaybackState: "PLAYING",
      activeUtteranceId: utteranceId,
      activeSubtitle: subtitle,
      activeSentenceTimings: timings,
      audioDurationSec: durationSec,
      playbackPositionSec: 0,
      lastSynthesizedText: subtitle,
      voiceError: null,
      activeViseme: {
        audio_id: utteranceId,
        playback_time: 0,
        duration: durationSec,
        viseme_id: "jawOpen",
        viseme_weight: 0,
        speech_state: "PLAYING",
        interruption_event: false,
      },
    }),

  setPlaybackPosition: (posSec, envWeight = 0) =>
    set((s) => ({
      playbackPositionSec: posSec,
      activeViseme:
        s.ttsPlaybackState === "PLAYING"
          ? {
              ...s.activeViseme,
              playback_time: posSec,
              viseme_id: "jawOpen",
              viseme_weight: envWeight,
              speech_state: "PLAYING",
            }
          : s.activeViseme,
    })),

  setPreferences: (prefs) => set((s) => ({ ...s, ...prefs })),

  setVisemeFrame: (frame) =>
    set((s) => ({
      activeViseme: { ...s.activeViseme, ...frame },
    })),

  interruptSpeech: () =>
    set((s) => ({
      ttsPlaybackState: "INTERRUPTED",
      activeViseme: {
        ...s.activeViseme,
        viseme_weight: 0,
        viseme_id: null,
        speech_state: "INTERRUPTED",
        interruption_event: true,
      },
    })),

  resetAllVoiceState: () =>
    set({
      recordingState: "IDLE",
      recordingSeconds: 0,
      waveformBins: [],
      transcriptionPreview: "",
      rawTranscript: "",
      transcriptionUncertainty: null,
      lowConfidence: false,
      confidenceNote: "",
      asrMeta: null,
      safetyPreview: null,
      voiceError: null,
      ttsPlaybackState: "IDLE",
      activeUtteranceId: null,
      activeSubtitle: "",
      activeSentenceTimings: [],
      audioDurationSec: 0,
      playbackPositionSec: 0,
      activeViseme: { ...DEFAULT_VISEME },
    }),
}));
