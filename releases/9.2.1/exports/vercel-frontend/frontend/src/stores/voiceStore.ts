import { create } from "zustand";
import { SafetyScreen, SpeechAnimationTimeline, VoiceTranscribeResponse } from "@/schemas/api";
import { CoarticulatedFrame } from "@/features/voice/synchronization/coarticulationEngine";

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
  activeTimeline: SpeechAnimationTimeline | null;
  activeEnvelope50ms: number[];
  alignmentStatus: "MEASURED_EXACT" | "MODEL_DERIVED_DURATION" | "ALIGNED_APPROXIMATE" | "ENVELOPE_FALLBACK" | "NONE";
  alignmentMethod: string;
  voiceLicense: string;
  audioDurationSec: number;
  playbackPositionSec: number;
  audioPaused: boolean;
  lastSynthesizedText: string | null;
  activeCoarticulated: CoarticulatedFrame | null;

  // User Voice Preferences (session-local, zero automatic mic prompts)
  autoSpeakResponses: boolean;
  muted: boolean;
  volume: number;
  speechRate: number;
  selectedVoice: string;
  hasUserGestureConsent: boolean;
  experimentalIndicVoice: boolean;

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
    timeline?: SpeechAnimationTimeline | null;
    envelope50ms?: number[];
    voiceLicense?: string;
  }) => void;
  setPlaybackPosition: (posSec: number, envWeight?: number, coarticulated?: CoarticulatedFrame | null) => void;
  setAudioPaused: (paused: boolean) => void;
  setPreferences: (prefs: Partial<Pick<VoiceState, "autoSpeakResponses" | "muted" | "volume" | "speechRate" | "selectedVoice" | "hasUserGestureConsent" | "experimentalIndicVoice">>) => void;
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
  activeTimeline: null,
  activeEnvelope50ms: [],
  alignmentStatus: "NONE",
  alignmentMethod: "none",
  voiceLicense: "Apache-2.0 (Kokoro-82M)",
  audioDurationSec: 0,
  playbackPositionSec: 0,
  audioPaused: false,
  lastSynthesizedText: null,
  activeCoarticulated: null,

  autoSpeakResponses: true,
  muted: false,
  volume: 0.9,
  speechRate: 1.0,
  selectedVoice: "am_michael",
  hasUserGestureConsent: false,
  experimentalIndicVoice: false,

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
      audioPaused: ttsPlaybackState === "PAUSED",
      voiceError: err,
      activeCoarticulated:
        ttsPlaybackState === "IDLE" || ttsPlaybackState === "INTERRUPTED" || ttsPlaybackState === "ERROR"
          ? null
          : s.activeCoarticulated,
      activeViseme:
        ttsPlaybackState === "IDLE" || ttsPlaybackState === "PAUSED" || ttsPlaybackState === "INTERRUPTED" || ttsPlaybackState === "ERROR"
          ? { ...s.activeViseme, viseme_weight: 0, viseme_id: null, speech_state: ttsPlaybackState === "INTERRUPTED" ? "INTERRUPTED" : "IDLE" }
          : s.activeViseme,
    })),

  startPlaybackMetadata: ({ utteranceId, subtitle, durationSec, timings, timeline = null, envelope50ms = [], voiceLicense = "" }) => {
    const resolvedStatus: VoiceState["alignmentStatus"] =
      timeline && timeline.valid !== false && timeline.visemes?.length
        ? timeline.alignment_quality_status === "MEASURED_EXACT"
          ? "MEASURED_EXACT"
          : timeline.alignment_quality_status === "MODEL_DERIVED_DURATION"
            ? "MODEL_DERIVED_DURATION"
            : "ALIGNED_APPROXIMATE"
        : envelope50ms.length > 0
          ? "ENVELOPE_FALLBACK"
          : "NONE";
    set({
      ttsPlaybackState: "PLAYING",
      audioPaused: false,
      activeUtteranceId: utteranceId,
      activeSubtitle: subtitle,
      activeSentenceTimings: timings,
      activeTimeline: timeline,
      activeEnvelope50ms: envelope50ms,
      alignmentStatus: resolvedStatus,
      alignmentMethod: timeline?.alignment_method ?? (envelope50ms.length ? "envelope_50ms" : "none"),
      voiceLicense: voiceLicense || "unknown",
      audioDurationSec: durationSec,
      playbackPositionSec: 0,
      lastSynthesizedText: subtitle,
      voiceError: null,
      activeViseme: {
        audio_id: utteranceId,
        playback_time: 0,
        duration: durationSec,
        viseme_id: "viseme_sil",
        viseme_weight: 0,
        speech_state: "PLAYING",
        interruption_event: false,
      },
    });
  },

  setPlaybackPosition: (posSec, envWeight = 0, coarticulated = null) =>
    set((s) => ({
      playbackPositionSec: posSec,
      activeCoarticulated: coarticulated ?? s.activeCoarticulated,
      activeViseme:
        s.ttsPlaybackState === "PLAYING"
          ? {
              ...s.activeViseme,
              playback_time: posSec,
              viseme_id: coarticulated?.dominantViseme ?? "jawOpen",
              viseme_weight: coarticulated?.dominantWeight ?? envWeight,
              speech_state: "PLAYING",
            }
          : s.activeViseme,
    })),

  setAudioPaused: (audioPaused) => set({ audioPaused }),

  setPreferences: (prefs) => set((s) => ({ ...s, ...prefs })),

  setVisemeFrame: (frame) =>
    set((s) => ({
      activeViseme: { ...s.activeViseme, ...frame },
    })),

  interruptSpeech: () =>
    set((s) => ({
      ttsPlaybackState: "INTERRUPTED",
      audioPaused: false,
      activeCoarticulated: null,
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
      activeTimeline: null,
      activeEnvelope50ms: [],
      alignmentStatus: "NONE",
      alignmentMethod: "none",
      audioDurationSec: 0,
      playbackPositionSec: 0,
      audioPaused: false,
      activeCoarticulated: null,
      activeViseme: { ...DEFAULT_VISEME },
    }),
}));
