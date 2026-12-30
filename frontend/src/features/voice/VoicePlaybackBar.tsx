import React, { useCallback, useEffect, useImperativeHandle, useRef } from "react";
import { Play, RotateCcw, Square, Volume2, VolumeX } from "lucide-react";
import { sympakinApi } from "@/services/api/client";
import { useDoctorAnimationStore } from "@/stores/doctorAnimationStore";
import { usePreferencesStore } from "@/stores/preferencesStore";
import { useVoiceStore } from "@/stores/voiceStore";

export interface VoicePlaybackHandle {
  speakText: (text: string) => Promise<void>;
  stopPlayback: () => void;
}

interface VoicePlaybackBarProps {
  sessionId: string | null;
  sessionToken: string | null;
  latestSpokenText: string | null;
  isSafetyAlert?: boolean;
  isPaused?: boolean;
}

export const VoicePlaybackBar = React.forwardRef<VoicePlaybackHandle, VoicePlaybackBarProps>(
  ({ sessionId, sessionToken, latestSpokenText, isSafetyAlert = false, isPaused = false }, ref) => {
    const audioRef = useRef<HTMLAudioElement | null>(null);
    const blobUrlRef = useRef<string | null>(null);
    const rafRef = useRef<number | null>(null);
    const envelopeRef = useRef<number[]>([]);
    const synthNonceRef = useRef(0);

    const ttsPlaybackState = useVoiceStore((s) => s.ttsPlaybackState);
    const activeSubtitle = useVoiceStore((s) => s.activeSubtitle);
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
    }, []);

    const stopPlayback = useCallback(() => {
      synthNonceRef.current += 1;
      cleanupAudio();
      interruptSpeech();
      dispatchDoctor({ type: "TTS_SPEECH_ACTIVE", active: false }, { isSafetyActive: isSafetyAlert, isPaused });
      if (sessionId && sessionToken) {
        void sympakinApi.voiceCancel(sessionId, sessionToken).catch(() => {});
      }
    }, [cleanupAudio, interruptSpeech, dispatchDoctor, sessionId, sessionToken, isSafetyAlert, isPaused]);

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

        try {
          const res = await sympakinApi.voiceSynthesize(sessionId, sessionToken, {
            text: cleaned,
            voice_id: selectedVoice,
            speed: speechRate,
          });
          if (myNonce !== synthNonceRef.current) return;

          const bin = atob(res.audio_base64);
          const bytes = new Uint8Array(bin.length);
          for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
          const url = URL.createObjectURL(new Blob([bytes], { type: res.content_type || "audio/wav" }));
          blobUrlRef.current = url;
          envelopeRef.current = res.envelope_50ms ?? [];

          const audio = new Audio(url);
          audio.volume = volume;
          audioRef.current = audio;

          startPlaybackMetadata({
            utteranceId: res.utterance_id,
            subtitle: res.original_text,
            durationSec: res.duration_seconds,
            timings: res.sentence_timings,
          });
          dispatchDoctor({ type: "TTS_SPEECH_ACTIVE", active: true }, { isSafetyActive: isSafetyAlert, isPaused });

          const pumpEnvelope = () => {
            if (!audioRef.current || audioRef.current.paused || audioRef.current.ended) return;
            const pos = audioRef.current.currentTime;
            const binIdx = Math.min(envelopeRef.current.length - 1, Math.floor(pos / 0.05));
            const rawEnv = binIdx >= 0 ? (envelopeRef.current[binIdx] ?? 0) : 0;
            const jawWeight = reducedMotion ? rawEnv * 0.25 : Math.min(0.85, rawEnv * 0.78);
            setPlaybackPosition(pos, jawWeight);
            rafRef.current = requestAnimationFrame(pumpEnvelope);
          };

          audio.onended = () => {
            cleanupAudio();
            setTtsPlaybackState("IDLE");
            dispatchDoctor({ type: "TTS_SPEECH_ACTIVE", active: false }, { isSafetyActive: isSafetyAlert, isPaused });
          };
          audio.onerror = () => {
            cleanupAudio();
            setTtsPlaybackState("ERROR", "Local audio playback blocked or failed; visual captions remain active.");
            dispatchDoctor({ type: "TTS_SPEECH_ACTIVE", active: false }, { isSafetyActive: isSafetyAlert, isPaused });
          };

          try {
            await audio.play();
            rafRef.current = requestAnimationFrame(pumpEnvelope);
          } catch {
            // Browser autoplay policy blocked unprompted audio; show subtitle + ready to click Play
            setTtsPlaybackState("PAUSED", "Click Play Response to enable audible speech playback.");
            dispatchDoctor({ type: "TTS_SPEECH_ACTIVE", active: false }, { isSafetyActive: isSafetyAlert, isPaused });
          }
        } catch {
          if (myNonce !== synthNonceRef.current) return;
          setTtsPlaybackState("IDLE");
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
        reducedMotion,
        setPlaybackPosition,
      ],
    );

    useImperativeHandle(ref, () => ({ speakText, stopPlayback }), [speakText, stopPlayback]);

    // Safety alerts or pause immediately cut stale speech playback cleanly (Section 35 & 38)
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
          <div className="min-w-0 flex-1">
            <p
              data-testid="doctor-speech-caption"
              className="truncate font-medium text-[#183247]"
              title={activeSubtitle || latestSpokenText || ""}
            >
              {ttsPlaybackState === "SYNTHESIZING"
                ? "Preparing offline voice response..."
                : activeSubtitle || latestSpokenText || "Doctor voice captions appear here."}
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-1.5">
          {ttsPlaybackState === "PLAYING" || ttsPlaybackState === "SYNTHESIZING" ? (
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
