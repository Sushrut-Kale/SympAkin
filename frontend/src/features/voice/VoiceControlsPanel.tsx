import React, { useEffect, useRef } from "react";
import { AlertTriangle, Check, Hash, Mic, MicOff, RotateCcw, Send, ShieldAlert, Square, Trash2 } from "lucide-react";
import { LocalMicrophoneRecorder, RecordedWavResult } from "@/features/voice/audioCapture";
import { analyzeTranscriptQuantities, hasAmbiguousQuantityRisk } from "@/features/voice/numericalSafety";
import { getApiErrorGuidance, sympakinApi } from "@/services/api/client";
import { useDoctorAnimationStore } from "@/stores/doctorAnimationStore";
import { useLanguageStore } from "@/stores/languageStore";
import { useVoiceStore } from "@/stores/voiceStore";

interface VoiceControlsPanelProps {
  sessionId: string | null;
  sessionToken: string | null;
  disabled?: boolean;
  onStopDoctorSpeech: () => void;
  onSubmitApprovedTranscript: (text: string) => Promise<void>;
}

export const VoiceControlsPanel: React.FC<VoiceControlsPanelProps> = ({
  sessionId,
  sessionToken,
  disabled = false,
  onStopDoctorSpeech,
  onSubmitApprovedTranscript,
}) => {
  const recorderRef = useRef<LocalMicrophoneRecorder | null>(null);
  const activeReqIdRef = useRef<string | null>(null);

  const microphonePermission = useVoiceStore((s) => s.microphonePermission);
  const recordingState = useVoiceStore((s) => s.recordingState);
  const recordingSeconds = useVoiceStore((s) => s.recordingSeconds);
  const waveformBins = useVoiceStore((s) => s.waveformBins);
  const experimentalIndicVoice = useVoiceStore((s) => s.experimentalIndicVoice);
  const interfaceLanguage = useLanguageStore((s) => s.interfaceLanguage);
  const isIndicRestricted = (interfaceLanguage === "hi" || interfaceLanguage === "mr") && !experimentalIndicVoice;
  const transcriptionPreview = useVoiceStore((s) => s.transcriptionPreview);
  const lowConfidence = useVoiceStore((s) => s.lowConfidence);
  const transcriptionUncertainty = useVoiceStore((s) => s.transcriptionUncertainty);
  const confidenceNote = useVoiceStore((s) => s.confidenceNote);
  const asrMeta = useVoiceStore((s) => s.asrMeta);
  const safetyPreview = useVoiceStore((s) => s.safetyPreview);
  const voiceError = useVoiceStore((s) => s.voiceError);

  const setMicrophonePermission = useVoiceStore((s) => s.setMicrophonePermission);
  const setRecordingState = useVoiceStore((s) => s.setRecordingState);
  const setRecordingProgress = useVoiceStore((s) => s.setRecordingProgress);
  const setTranscriptionResult = useVoiceStore((s) => s.setTranscriptionResult);
  const setEditedTranscript = useVoiceStore((s) => s.setEditedTranscript);
  const clearTranscriptReview = useVoiceStore((s) => s.clearTranscriptReview);
  const setPreferences = useVoiceStore((s) => s.setPreferences);
  const dispatchDoctor = useDoctorAnimationStore((s) => s.dispatchEvent);

  useEffect(() => {
    return () => {
      recorderRef.current?.cancel();
    };
  }, []);

  const uploadForLocalAsr = async (rec: RecordedWavResult) => {
    if (!sessionId || !sessionToken) {
      setRecordingState("ERROR", "No active session for transcription.");
      return;
    }
    setRecordingState("PROCESSING_ASR");
    dispatchDoctor({ type: "NLP_REQUEST_ACTIVE" });
    const reqId = `asr_${Date.now()}`;
    activeReqIdRef.current = reqId;
    try {
      const res = await sympakinApi.voiceTranscribeAudio(sessionId, sessionToken, {
        audio_base64: rec.base64,
        content_type: "audio/wav",
        language: "en",
        use_medical_prompt: true,
        request_id: reqId,
      });
      setTranscriptionResult(res);
      if (res.safety_preview?.escalation_required) {
        dispatchDoctor({ type: "SAFETY_ESCALATION" }, { isSafetyActive: true });
      } else {
        dispatchDoctor({ type: "PROPOSALS_RECEIVED" });
      }
    } catch (err) {
      const g = getApiErrorGuidance(err);
      setRecordingState("ERROR", `${g.title}: ${g.detail} You can continue typing below.`);
      dispatchDoctor({ type: "ERROR_RECOVERED" });
    } finally {
      activeReqIdRef.current = null;
    }
  };

  const handleStartRecording = async () => {
    if (!sessionId || !sessionToken || disabled) return;
    // Half-duplex acoustic feedback prevention (Section 36): always interrupt TTS before mic capture
    onStopDoctorSpeech();
    setPreferences({ hasUserGestureConsent: true });
    clearTranscriptReview();
    setRecordingState("REQUESTING_PERMISSION");

    const recorder = new LocalMicrophoneRecorder();
    recorderRef.current = recorder;
    try {
      await recorder.start(
        {
          onProgress: (sec, bins) => setRecordingProgress(sec, bins),
          onAutoStop: (res) => {
            void uploadForLocalAsr(res);
          },
          onDeviceDisconnected: (reason) => {
            setMicrophonePermission("UNAVAILABLE");
            setRecordingState("ERROR", reason);
            dispatchDoctor({ type: "ERROR_RECOVERED" });
          },
        },
        60,
      );
      setMicrophonePermission("GRANTED");
      setRecordingState("RECORDING");
      dispatchDoctor({ type: "INPUT_TYPING" });
    } catch (err) {
      recorder.cancel();
      if (err instanceof DOMException && err.name === "AbortError") return;
      const msg = err instanceof Error ? err.message : "Microphone unavailable";
      const isDenied = /denied|permission|NotAllowed/i.test(msg);
      const isUnavail = /NotFound|unavailable|device/i.test(msg);
      setMicrophonePermission(isDenied ? "DENIED" : isUnavail ? "UNAVAILABLE" : "UNAVAILABLE");
      setRecordingState(
        "ERROR",
        isDenied
          ? "Microphone permission was denied. You can enable it in browser settings or type symptoms below."
          : `${msg} Typed symptom input remains fully available.`,
      );
      dispatchDoctor({ type: "ERROR_RECOVERED" });
    }
  };

  const handleStopAndTranscribe = async () => {
    const res = recorderRef.current?.stop();
    if (!res) {
      setRecordingState("ERROR", "No audio frames captured. Please hold microphone capture briefly.");
      dispatchDoctor({ type: "ERROR_RECOVERED" });
      return;
    }
    await uploadForLocalAsr(res);
  };

  const handleCancelRecording = () => {
    recorderRef.current?.cancel();
    if (activeReqIdRef.current && sessionId && sessionToken) {
      void sympakinApi.voiceCancel(sessionId, sessionToken, activeReqIdRef.current).catch(() => {});
    }
    clearTranscriptReview();
    dispatchDoctor({ type: "ERROR_RECOVERED" });
  };

  const handleApproveAndSubmit = async () => {
    const approved = transcriptionPreview.trim();
    if (!approved) return;
    clearTranscriptReview();
    await onSubmitApprovedTranscript(approved);
  };

  const fmtTimer = (sec: number) => {
    const whole = Math.floor(sec);
    const m = String(Math.floor(whole / 60)).padStart(2, "0");
    const s = String(whole % 60).padStart(2, "0");
    return `${m}:${s}`;
  };

  return (
    <div className="space-y-2" data-testid="voice-controls-container">
      {/* Microphone Trigger & Permission Status Row */}
      <div className="flex flex-wrap items-center gap-2">
        {recordingState === "RECORDING" ? (
          <div
            data-testid="voice-recording-panel"
            className="flex flex-1 flex-wrap items-center justify-between gap-2 rounded-xl border border-[#398DC5] bg-[#E1EFF8] px-3 py-2"
          >
            <div className="flex items-center gap-2.5">
              <span className="h-2.5 w-2.5 animate-pulse rounded-full bg-[#B42318]" aria-hidden="true" />
              <span className="text-xs font-semibold text-[#183247]">
                Listening locally · <span data-testid="voice-timer">{fmtTimer(recordingSeconds)}</span> / 01:00
              </span>
              <div
                data-testid="voice-waveform"
                aria-label="Local microphone waveform"
                className="flex h-5 items-end gap-0.5"
              >
                {(waveformBins.length ? waveformBins : [15, 25, 18, 35, 22, 40, 28, 20]).map((v, idx) => (
                  <span
                    key={idx}
                    className="w-1 rounded-full bg-[#216690] transition-all duration-75"
                    style={{ height: `${Math.max(20, Math.min(100, v))}%` }}
                  />
                ))}
              </div>
            </div>
            <div className="flex items-center gap-1.5">
              <button
                type="button"
                data-testid="voice-stop-btn"
                onClick={handleStopAndTranscribe}
                className="inline-flex items-center gap-1 rounded-lg bg-[#216690] px-2.5 py-1 text-xs font-semibold text-white hover:bg-[#2874A8]"
              >
                <Square className="h-3 w-3" /> Stop &amp; Transcribe
              </button>
              <button
                type="button"
                data-testid="voice-cancel-btn"
                onClick={handleCancelRecording}
                className="inline-flex items-center gap-1 rounded-lg border border-[#DCE8F0] bg-white px-2.5 py-1 text-xs font-medium text-[#516575] hover:bg-[#F7FBFF]"
              >
                <Trash2 className="h-3 w-3" /> Cancel
              </button>
            </div>
          </div>
        ) : (
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              data-testid="voice-mic-btn"
              disabled={disabled || isIndicRestricted || recordingState === "PROCESSING_ASR" || recordingState === "REQUESTING_PERMISSION"}
              onClick={handleStartRecording}
              aria-label="Record symptoms using local offline microphone"
              className="inline-flex items-center gap-1.5 rounded-lg border border-[#398DC5] bg-[#E1EFF8] px-3 py-1.5 text-xs font-semibold text-[#183247] hover:bg-[#CFE6F5] disabled:opacity-50"
            >
              {microphonePermission === "DENIED" ? <MicOff className="h-3.5 w-3.5 text-[#B42318]" /> : <Mic className="h-3.5 w-3.5 text-[#398DC5]" />}
              <span>
                {isIndicRestricted
                  ? `Mic Disabled for ${interfaceLanguage.toUpperCase()} (Experimental)`
                  : recordingState === "REQUESTING_PERMISSION"
                    ? "Requesting Mic..."
                    : recordingState === "PROCESSING_ASR"
                      ? "Transcribing Locally..."
                      : "Speak (Local Mic · EN)"}
              </span>
            </button>
            {isIndicRestricted && (
              <span data-testid="indic-voice-restricted-note" className="text-[11px] text-[#8F5B00]">
                Hindi/Marathi ASR exceeds 20% WER — reliable typed input is active below.
              </span>
            )}
          </div>
        )}
      </div>

      {/* Voice Error Notice (never blocks text input fallback) */}
      {voiceError && (
        <div
          role="alert"
          data-testid="voice-error-banner"
          className="flex items-start justify-between gap-2 rounded-xl border border-[#F5D08A] bg-[#FFF8EB] px-3 py-2 text-xs text-[#8F5B00]"
        >
          <div className="flex items-start gap-2">
            <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" />
            <span>{voiceError}</span>
          </div>
          <button
            type="button"
            onClick={clearTranscriptReview}
            className="text-[11px] font-semibold underline"
          >
            Dismiss
          </button>
        </div>
      )}

      {/* Stage A: Explicit Transcription Review & Approval Before Medical Submission (Section 14 & 37) */}
      {recordingState === "REVIEW_TRANSCRIPT" && (
        <div
          data-testid="transcription-review-card"
          className="space-y-2 rounded-xl border border-[#398DC5] bg-[#F7FBFF] p-3"
        >
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="text-xs font-bold text-[#183247]">
              Stage 1 · Review Local Speech Transcription (Edit or Approve Before Medical Submission)
            </span>
            {asrMeta && (
              <span
                data-testid="asr-confidence-badge"
                className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${
                  lowConfidence ? "bg-[#FFF8EB] text-[#9A5B00]" : "bg-[#E1EFF8] text-[#183247]"
                }`}
              >
                {asrMeta.model_id} · Acoustic signal {Math.round((transcriptionUncertainty ?? 0) * 100)}% · {asrMeta.latency_ms}ms
              </span>
            )}
          </div>

          {lowConfidence && (
            <p className="text-[11px] text-[#9A5B00]">
              {confidenceNote || "Low acoustic signal detected — please verify or edit every word before submitting."}
            </p>
          )}

          {safetyPreview?.escalation_required && (
            <div
              data-testid="voice-safety-preview"
              className="flex items-start gap-2 rounded-lg border border-[#FECDCA] bg-[#FEF2F2] p-2 text-xs text-[#B42318]"
            >
              <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0" />
              <div>
                <strong>Preliminary Safety Notice (Unconfirmed Transcript):</strong> Potential urgent symptom wording detected; if accurate, seek immediate in-person care.
              </div>
            </div>
          )}

          <textarea
            data-testid="transcript-review-input"
            aria-label="Review and edit transcribed symptom text"
            rows={2}
            value={transcriptionPreview}
            onChange={(e) => setEditedTranscript(e.target.value)}
            placeholder="No clear words recognized — type or retry recording..."
            className="w-full rounded-lg border border-[#DCE8F0] bg-white px-3 py-2 text-sm text-[#183247]"
          />

          {(() => {
            const qtyFlags = analyzeTranscriptQuantities(transcriptionPreview);
            if (qtyFlags.length === 0) return null;
            const ambiguous = hasAmbiguousQuantityRisk(qtyFlags);
            return (
              <div
                data-testid="quantity-safety-review"
                className={`space-y-1.5 rounded-lg border p-2 text-[11px] ${
                  ambiguous
                    ? "border-[#F5D08A] bg-[#FFF8EB] text-[#8F5B00]"
                    : "border-[#DCE8F0] bg-white text-[#183247]"
                }`}
              >
                <div className="flex items-center gap-1.5 font-semibold">
                  <Hash className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                  <span>
                    Recognized Quantities &amp; Units ({qtyFlags.length}) — Verify exact values before approving (never auto-inferred)
                  </span>
                </div>
                <div className="flex flex-wrap gap-1.5">
                  {qtyFlags.map((f) => (
                    <span
                      key={f.id}
                      data-testid={`qty-flag-${f.category}`}
                      className={`rounded-full border px-2 py-0.5 font-medium ${
                        f.missingUnitHint || f.category === "RANGE"
                          ? "border-[#F5D08A] bg-[#FEF3C7] text-[#92400E]"
                          : f.negated
                            ? "border-[#FECDCA] bg-[#FEF2F2] text-[#991B1B]"
                            : "border-[#CFE6F5] bg-[#E1EFF8] text-[#183247]"
                      }`}
                    >
                      {f.category.replace("_", " ")}: &ldquo;{f.spanText}&rdquo;
                      {f.negated ? " (negated)" : ""}
                    </span>
                  ))}
                </div>
                {qtyFlags.some((f) => f.clarificationPrompt) && (
                  <ul className="list-disc pl-4 space-y-0.5 text-[11px]">
                    {qtyFlags
                      .filter((f) => f.clarificationPrompt)
                      .map((f) => (
                        <li key={`${f.id}_p`}>{f.clarificationPrompt}</li>
                      ))}
                  </ul>
                )}
              </div>
            );
          })()}

          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-1.5">
              <button
                type="button"
                data-testid="transcript-retry-btn"
                onClick={handleStartRecording}
                className="inline-flex items-center gap-1 rounded-lg border border-[#DCE8F0] bg-white px-2.5 py-1.5 text-xs font-medium text-[#183247] hover:bg-[#E1EFF8]"
              >
                <RotateCcw className="h-3 w-3" /> Retry Mic
              </button>
              <button
                type="button"
                data-testid="transcript-discard-btn"
                onClick={clearTranscriptReview}
                className="inline-flex items-center gap-1 rounded-lg border border-[#DCE8F0] bg-white px-2.5 py-1.5 text-xs font-medium text-[#516575] hover:bg-[#FEF2F2]"
              >
                <Trash2 className="h-3 w-3" /> Discard
              </button>
            </div>
            <button
              type="button"
              data-testid="transcript-submit-btn"
              disabled={!transcriptionPreview.trim()}
              onClick={handleApproveAndSubmit}
              className="inline-flex items-center gap-1.5 rounded-lg bg-[#1E6B52] px-3 py-1.5 text-xs font-semibold text-white hover:bg-[#175540] disabled:opacity-45"
            >
              <Check className="h-3.5 w-3.5" />
              <Send className="h-3 w-3" />
              <span>Approve &amp; Send to Doctor</span>
            </button>
          </div>
        </div>
      )}
    </div>
  );
};
