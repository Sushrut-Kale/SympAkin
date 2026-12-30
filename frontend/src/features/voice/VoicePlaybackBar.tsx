import React, { useCallback, useEffect, useImperativeHandle, useRef } from "react";
import { Pause, Play, RotateCcw, Square, Volume2, VolumeX } from "lucide-react";
import { sympakinApi } from "@/services/api/client";
import { SpeechAnimationTimeline } from "@/schemas/api";
import { sampleCoarticulatedVisemes } from "@/features/voice/synchronization/coarticulationEngine";
import { useDoctorAnimationStore } from "@/stores/doctorAnimationStore";
import { usePreferencesStore } from "@/stores/preferencesStore";
import { useVoiceStore } from "@/stores/voiceStore";

export interface VoicePlaybackHandle {
  speakText: (text: string) => Promise<void>;
  stopPlayback: () => void;
  togglePauseResume: () => void;
}

interface VoicePlaybackBarProps {
  sessionId: string | null;
  sessionToken: string | null;
  latestSpokenText: string | null;
  isSafetyAlert?: boolean;
  isPaused?: boolean;
}

function recordConvLatency(patch: Record<string, number | string | null>) {
  if (typeof window === "undefined") return;
  const w = window as unknown as Record<string, unknown>;
  const existing = (w.__SYMPAKIN_CONV_LATENCY__ as Record<string, unknown> | undefined) ?? {};
  w.__SYMPAKIN_CONV_LATENCY__ = { ...existing, ...patch, updated_at_ms: Math.round(performance.now()) };
}

export const VoicePlaybackBar = React.forwardRef<VoicePlaybackHandle, VoicePlaybackBarProps>(
  ({ sessionId, sessionToken, latestSpokenText, isSafetyAlert = false, isPaused = false }, ref) => {
    const audioRef = useRef<HTMLAudioElement | null>(null);
    const blobUrlRef = useRef<string | null>(null);
    const rafRef = useRef<number | null>(null);
    const envelopeRef = useRef<number[]>([]);
    const timelineRef = useRef<SpeechAnimationTimeline | null>(null);
    const synthesizedRateRef = useRef<number>(1.0);
    const synthNonceRef = useRef(0);

    const ttsPlaybackState = useVoiceStore((s) => s.ttsPlaybackState);
    const activeSubtitle = useVoiceStore((s) => s.activeSubtitle);
    const alignmentStatus = useVoiceStore((s) => s.alignmentStatus);
    const audioPaused = useVoiceStore((s) => s.audioPaused);
    const muted = useVoiceStore((s) => s.muted);
    const speechRate = useVoiceStore((s) => s.speechRate);
    const autoSpeakResponses = useVoiceStore((s) => s.autoSpeakResponses);
    const selectedVoice = useVoiceStore((s) => s.selectedVoice);
    const volume = useVoiceStore((s) => s.volume);

    const setTtsPlaybackState = useVoiceStore((s) => s.setTtsPlaybackState);
    const startPlaybackMetadata = useVoiceStore((s) => s.startPlaybackMetadata);
    const setPlaybackPosition = useVoiceStore((s) => s.setPlaybackPosition);
    const setPreferences = useVoiceStore((s) => s.setPreferences);
    const interruptSpeech = useVoiceStore((s) => s.interruptSpeech);
    const dispatchDoctor = useDoctorAnimationStore((s) => s.dispatchEvent);
    const reducedMotion = usePreferencesStore((s) => s.reducedMotion);

    const cleanupAudio = useCallback(() => {
      if (rafRef.current !== null) {
        cancelAnimationFrame(rafRef.current);
        rafRef.current = null;
      }
      if (audioRef.current) {
        audioRef.current.onended = null;
        audioRef.current.onerror = null;
        audioRef.current.pause();
        audioRef.current.src = "";
        audioRef.current = null;
      }
      if (blobUrlRef.current) {
        URL.revokeObjectURL(blobUrlRef.current);
        blobUrlRef.current = null;
      }
      envelopeRef.current = [];
      timelineRef.current = null;
    }, []);

    const startRafPump = useCallback(() => {
      if (rafRef.current !== null) cancelAnimationFrame(rafRef.current);
      const pump = () => {
        const audio = audioRef.current;
        if (!audio || audio.paused || audio.ended) return;
        const pos = audio.currentTime;
        const frame = sampleCoarticulatedVisemes(
          timelineRef.current,
          pos,
          useVoiceStore.getState().speechRate,
          envelopeRef.current,
          usePreferencesStore.getState().reducedMotion,
        );
        setPlaybackPosition(pos, frame.jawWeight, frame);
        rafRef.current = requestAnimationFrame(pump);
      };
      rafRef.current = requestAnimationFrame(pump);
    }, [setPlaybackPosition]);

    const stopPlayback = useCallback(() => {
      synthNonceRef.current += 1;
      cleanupAudio();
      interruptSpeech();
      dispatchDoctor({ type: "TTS_SPEECH_ACTIVE", active: false }, { isSafetyActive: isSafetyAlert, isPaused });
      if (sessionId && sessionToken) {
        void sympakinApi.voiceCancel(sessionId, sessionToken).catch(() => {});
      }
    }, [cleanupAudio, interruptSpeech, dispatchDoctor, sessionId, sessionToken, isSafetyAlert, isPaused]);

    const togglePauseResume = useCallback(() => {
      const audio = audioRef.current;
      if (!audio) return;
      if (audio.paused && !audio.ended) {
        void audio.play().then(() => {
          setTtsPlaybackState("PLAYING");
          dispatchDoctor({ type: "TTS_SPEECH_ACTIVE", active: true }, { isSafetyActive: isSafetyAlert, isPaused });
          startRafPump();
        }).catch(() => {});
      } else if (!audio.paused) {
        if (rafRef.current !== null) {
          cancelAnimationFrame(rafRef.current);
          rafRef.current = null;
        }
        audio.pause();
        // Freeze exact audio-clock frame at paused currentTime instead of dropping silently or drifting
        const frozenFrame = sampleCoarticulatedVisemes(
          timelineRef.current,
          audio.currentTime,
          speechRate,
          envelopeRef.current,
          reducedMotion,
        );
        setTtsPlaybackState("PAUSED");
        useVoiceStore.setState({ playbackPositionSec: audio.currentTime, activeCoarticulated: frozenFrame, audioPaused: true });
        dispatchDoctor({ type: "TTS_SPEECH_ACTIVE", active: false }, { isSafetyActive: isSafetyAlert, isPaused });
      }
    }, [setTtsPlaybackState, dispatchDoctor, isSafetyAlert, isPaused, startRafPump, speechRate, reducedMotion]);

    const speakText = useCallback(
      async (rawText: string) => {
        const cleaned = (rawText || "").trim();
        if (!cleaned || !sessionId || !sessionToken) return;
        if (muted || isPaused) {
          useVoiceStore.setState({ activeSubtitle: cleaned, lastSynthesizedText: cleaned });
          return;
        }
        const myNonce = ++synthNonceRef.current;
        cleanupAudio();
        setTtsPlaybackState("SYNTHESIZING");
        const ttsStartMs = performance.now();
        recordConvLatency({ tts_request_start_ms: Math.round(ttsStartMs), tts_voice_id: selectedVoice });

        try {
          const res = await sympakinApi.voiceSynthesize(sessionId, sessionToken, {
            text: cleaned,
            voice_id: selectedVoice,
            speed: speechRate,
          });
          if (myNonce !== synthNonceRef.current) return;
          const ttsDoneMs = performance.now();

          const bin = atob(res.audio_base64);
          const bytes = new Uint8Array(bin.length);
          for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
          const url = URL.createObjectURL(new Blob([bytes], { type: res.content_type || "audio/wav" }));
          blobUrlRef.current = url;
          envelopeRef.current = res.envelope_50ms ?? [];
          timelineRef.current = (res.speech_timeline ?? null) as SpeechAnimationTimeline | null;
          synthesizedRateRef.current = res.speech_rate || speechRate || 1.0;

          const audio = new Audio(url);
          audio.volume = volume;
          audio.playbackRate = 1.0;
          audioRef.current = audio;

          startPlaybackMetadata({
            utteranceId: res.utterance_id,
            subtitle: res.original_text,
            durationSec: res.duration_seconds,
            timings: res.sentence_timings,
            timeline: timelineRef.current,
            envelope50ms: envelopeRef.current,
            voiceLicense: res.voice_license ?? "",
          });
          dispatchDoctor({ type: "TTS_SPEECH_ACTIVE", active: true }, { isSafetyActive: isSafetyAlert, isPaused });

          recordConvLatency({
            tts_synthesis_done_ms: Math.round(ttsDoneMs),
            tts_synthesis_latency_ms: Math.round(res.latency_ms),
            first_playable_audio_ms: Math.round(res.first_playable_audio_ms ?? res.time_to_first_audio_ms),
            alignment_method: timelineRef.current?.alignment_method ?? "envelope_50ms",
            alignment_quality_status: timelineRef.current?.alignment_quality_status ?? "ENVELOPE_FALLBACK",
            viseme_span_count: timelineRef.current?.visemes?.length ?? 0,
            audio_duration_ms: Math.round(res.duration_seconds * 1000),
          });

          audio.onended = () => {
            cleanupAudio();
            setTtsPlaybackState("IDLE");
            dispatchDoctor({ type: "TTS_SPEECH_ACTIVE", active: false }, { isSafetyActive: isSafetyAlert, isPaused });
            recordConvLatency({ playback_end_ms: Math.round(performance.now()) });
          };
          audio.onerror = () => {
            cleanupAudio();
            setTtsPlaybackState("ERROR", "Local audio playback blocked or failed; visual captions remain active.");
            dispatchDoctor({ type: "TTS_SPEECH_ACTIVE", active: false }, { isSafetyActive: isSafetyAlert, isPaused });
          };

          try {
            await audio.play();
            recordConvLatency({
              playback_start_ms: Math.round(performance.now()),
              first_lip_sync_frame_ms: Math.round(performance.now()),
              roundtrip_tts_to_play_ms: Math.round(performance.now() - ttsStartMs),
            });
            startRafPump();
          } catch {
            // Browser autoplay policy blocked unprompted audio; show subtitle + ready to click Play
            setTtsPlaybackState("PAUSED", "Click Speak Response to enable audible speech playback.");
            dispatchDoctor({ type: "TTS_SPEECH_ACTIVE", active: false }, { isSafetyActive: isSafetyAlert, isPaused });
          }
        } catch (err) {
          if (myNonce !== synthNonceRef.current) return;
          const msg = err instanceof Error ? err.message : "Local TTS failed";
          setTtsPlaybackState("ERROR", msg);
        }
      },
      [
        sessionId,
        sessionToken,
        muted,
        isPaused,
        isSafetyAlert,
        cleanupAudio,
        setTtsPlaybackState,
        selectedVoice,
        speechRate,
        volume,
        startPlaybackMetadata,
        dispatchDoctor,
        startRafPump,
      ],
    );

    useImperativeHandle(ref, () => ({ speakText, stopPlayback, togglePauseResume }), [speakText, stopPlayback, togglePauseResume]);

    // Scale active playbackRate smoothly when user changes speed mid-utterance
    useEffect(() => {
      if (audioRef.current && synthesizedRateRef.current > 0) {
        audioRef.current.playbackRate = Math.max(0.75, Math.min(1.35, speechRate / synthesizedRateRef.current));
      }
    }, [speechRate]);

    // Safety alerts or consultation pause immediately cut stale speech playback cleanly
    useEffect(() => {
      if (isSafetyAlert || isPaused) {
        stopPlayback();
      }
    }, [isSafetyAlert, isPaused, stopPlayback]);

    useEffect(() => {
      return () => {
        cleanupAudio();
      };
    }, [cleanupAudio]);

    const badgeLabel =
      alignmentStatus === "MODEL_DERIVED_DURATION"
        ? "Model-Derived Timing"
        : alignmentStatus === "MEASURED_EXACT"
          ? "Exact Phoneme Sync"
          : alignmentStatus === "ALIGNED_APPROXIMATE"
            ? "Acoustic DP Aligned"
            : alignmentStatus === "ENVELOPE_FALLBACK"
              ? "Envelope Fallback"
              : null;
    const badgeTitle =
      alignmentStatus === "MEASURED_EXACT" || alignmentStatus === "MODEL_DERIVED_DURATION"
        ? "Model-emitted ONNX duration tensor (not independently validated acoustic phoneme boundary)."
        : undefined;

    return (
      <div
        data-testid="voice-playback-bar"
        className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[#DCE8F0] bg-[#F7FBFF] px-3 py-2 text-xs"
      >
        <div className="flex flex-1 items-center gap-2 min-w-[200px]">
          {muted ? (
            <VolumeX className="h-4 w-4 shrink-0 text-[#516575]" aria-hidden="true" />
          ) : (
            <Volume2 className={`h-4 w-4 shrink-0 ${ttsPlaybackState === "PLAYING" ? "text-[#398DC5]" : "text-[#183247]"}`} aria-hidden="true" />
          )}
          <div className="min-w-0 flex-1 flex items-center gap-2">
            <p
              data-testid="doctor-speech-caption"
              className="truncate font-medium text-[#183247]"
              title={activeSubtitle || latestSpokenText || ""}
            >
              {ttsPlaybackState === "SYNTHESIZING"
                ? "Preparing offline voice & phoneme alignment..."
                : activeSubtitle || latestSpokenText || "Doctor voice captions appear here."}
            </p>
            {badgeLabel && (
              <span
                data-testid="alignment-quality-badge"
                data-alignment-status={alignmentStatus}
                data-alignment-basis={
                  alignmentStatus === "MEASURED_EXACT" || alignmentStatus === "MODEL_DERIVED_DURATION"
                    ? "model_duration_tensor"
                    : alignmentStatus === "ALIGNED_APPROXIMATE"
                      ? "acoustic_energy_dp"
                      : "amplitude_envelope"
                }
                title={badgeTitle}
                className={`shrink-0 rounded-full border px-2 py-0.5 text-[10px] font-semibold ${
                  alignmentStatus === "MEASURED_EXACT" || alignmentStatus === "MODEL_DERIVED_DURATION"
                    ? "border-[#B7DFCE] bg-[#EFFAF5] text-[#1E6B52]"
                    : alignmentStatus === "ALIGNED_APPROXIMATE"
                      ? "border-[#C6DFEF] bg-[#E8F4FC] text-[#1D5E86]"
                      : "border-[#F5D08A] bg-[#FDF7EC] text-[#8F651C]"
                }`}
              >
                {badgeLabel}
              </span>
            )}
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-1.5">
          {ttsPlaybackState === "PLAYING" || ttsPlaybackState === "PAUSED" ? (
            <>
              <button
                type="button"
                data-testid="tts-pause-btn"
                disabled={!audioRef.current}
                onClick={togglePauseResume}
                className="inline-flex items-center gap-1 rounded-lg border border-[#DCE8F0] bg-white px-2.5 py-1 text-[11px] font-semibold text-[#183247] hover:bg-[#E1EFF8] disabled:opacity-45"
              >
                {audioPaused || ttsPlaybackState === "PAUSED" ? (
                  <>
                    <Play className="h-3 w-3 text-[#398DC5]" /> Resume
                  </>
                ) : (
                  <>
                    <Pause className="h-3 w-3 text-[#183247]" /> Pause
                  </>
                )}
              </button>
              <button
                type="button"
                data-testid="tts-stop-btn"
                onClick={stopPlayback}
                className="inline-flex items-center gap-1 rounded-lg border border-[#FECDCA] bg-[#FEF2F2] px-2.5 py-1 text-[11px] font-semibold text-[#B42318]"
              >
                <Square className="h-3 w-3" /> Stop
              </button>
            </>
          ) : ttsPlaybackState === "SYNTHESIZING" ? (
            <button
              type="button"
              data-testid="tts-stop-btn"
              onClick={stopPlayback}
              className="inline-flex items-center gap-1 rounded-lg border border-[#FECDCA] bg-[#FEF2F2] px-2.5 py-1 text-[11px] font-semibold text-[#B42318]"
            >
              <Square className="h-3 w-3" /> Stop Speech
            </button>
          ) : (
            <button
              type="button"
              data-testid="tts-play-btn"
              disabled={!latestSpokenText || isPaused}
              onClick={() => {
                setPreferences({ hasUserGestureConsent: true, muted: false });
                if (latestSpokenText) void speakText(latestSpokenText);
              }}
              className="inline-flex items-center gap-1 rounded-lg border border-[#DCE8F0] bg-white px-2.5 py-1 text-[11px] font-semibold text-[#183247] hover:bg-[#E1EFF8] disabled:opacity-45"
            >
              <Play className="h-3 w-3 text-[#398DC5]" /> Speak Response
            </button>
          )}

          <button
            type="button"
            data-testid="tts-replay-btn"
            disabled={!latestSpokenText || isPaused}
            onClick={() => {
              setPreferences({ hasUserGestureConsent: true, muted: false });
              if (latestSpokenText) void speakText(latestSpokenText);
            }}
            aria-label="Replay latest doctor speech"
            className="inline-flex items-center gap-1 rounded-lg border border-[#DCE8F0] bg-white px-2 py-1 text-[11px] text-[#516575] hover:bg-[#E1EFF8] disabled:opacity-45"
          >
            <RotateCcw className="h-3 w-3" /> Replay
          </button>

          <button
            type="button"
            data-testid="tts-mute-btn"
            onClick={() => {
              const nextMuted = !muted;
              setPreferences({ muted: nextMuted });
              if (nextMuted) stopPlayback();
            }}
            aria-pressed={muted}
            className={`inline-flex items-center gap-1 rounded-lg border px-2 py-1 text-[11px] font-medium ${
              muted ? "border-[#183247] bg-[#183247] text-white" : "border-[#DCE8F0] bg-white text-[#516575]"
            }`}
          >
            {muted ? <VolumeX className="h-3 w-3" /> : <Volume2 className="h-3 w-3" />}
            <span>{muted ? "Muted" : "Sound On"}</span>
          </button>

          <label className="inline-flex items-center gap-1 text-[11px] text-[#516575]">
            <span className="sr-only">Doctor speech speed</span>
            <select
              data-testid="tts-speed-select"
              aria-label="Doctor speech speed"
              value={speechRate}
              onChange={(e) => setPreferences({ speechRate: Number(e.target.value) })}
              className="rounded-lg border border-[#DCE8F0] bg-white px-1.5 py-1 text-[11px] text-[#183247]"
            >
              <option value={0.85}>0.85x</option>
              <option value={1}>1.0x</option>
              <option value={1.15}>1.15x</option>
              <option value={1.25}>1.25x</option>
            </select>
          </label>

          <label className="inline-flex items-center gap-1 text-[11px] text-[#516575] cursor-pointer">
            <input
              type="checkbox"
              data-testid="tts-autospeak-toggle"
              checked={autoSpeakResponses}
              onChange={(e) => setPreferences({ autoSpeakResponses: e.target.checked, hasUserGestureConsent: true })}
              className="h-3.5 w-3.5 accent-[#398DC5]"
            />
            <span>Auto-Speak</span>
          </label>
        </div>
      </div>
    );
  },
);
VoicePlaybackBar.displayName = "VoicePlaybackBar";
