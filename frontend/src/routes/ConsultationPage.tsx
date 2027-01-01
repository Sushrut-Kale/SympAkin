import React, { useEffect, useRef, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { sympakinApi } from "@/services/api/client";
import { Link, useParams } from "react-router-dom";
import { Activity, Pause, Play, RefreshCw, Send, Square, UserCheck, X } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { SafetyAlertBanner } from "@/components/SafetyAlertBanner";
import { ConsultationCanvas } from "@/three/scenes/ConsultationCanvas";
import { BodyMapCanvas } from "@/three/scenes/BodyMapCanvas";
import { SymptomLocalizationPanel } from "@/features/anatomy/SymptomLocalizationPanel";
import { fetchCanonicalRegionsCatalog } from "@/features/anatomy/regionRegistry";
import { useAnatomyStore } from "@/stores/anatomyStore";
import { SessionProgressStepper } from "@/features/consultation/SessionProgressStepper";
import { PendingProposalsPanel } from "@/features/evidence/PendingProposalsPanel";
import { ClarificationPanel } from "@/features/evidence/ClarificationPanel";
import { AdaptiveQuestionCard } from "@/features/consultation/AdaptiveQuestionCard";
import { ConfirmedObservationsPanel } from "@/features/evidence/ConfirmedObservationsPanel";
import { ConsultationTimeline } from "@/features/consultation/ConsultationTimeline";
import { VoiceControlsPanel } from "@/features/voice/VoiceControlsPanel";
import { VoicePlaybackBar, VoicePlaybackHandle } from "@/features/voice/VoicePlaybackBar";
import { LanguageSwitcherBar } from "@/features/language/LanguageSwitcherBar";
import { useConsultationController } from "@/hooks/useConsultationController";
import { useDoctorAnimationStore } from "@/stores/doctorAnimationStore";
import { useSessionStore } from "@/stores/sessionStore";
import { useVoiceStore } from "@/stores/voiceStore";

export const ConsultationPage: React.FC = () => {
  const { sessionId: routeSessionId } = useParams();
  const {
    sessionId,
    sessionToken,
    latestTurn,
    timeline,
    requestPending,
    lastError,
    ledger,
    dialogueState,
    startConsultation,
    sendMessage,
    confirmProposalsViaBackend,
    submitAnatomyObservations,
    syncSessionState,
    pauseSession,
    resumeSession,
    finishSession,
    deleteAndExit,
  } = useConsultationController();

  const [showInlineBodyMap, setShowInlineBodyMap] = useState(false);
  const anatomyCatalog = useAnatomyStore((s) => s.catalog);
  const setAnatomyCatalog = useAnatomyStore((s) => s.setCatalog);
  const activeRegionId = useAnatomyStore((s) => s.activeRegionId);
  const selectedRegionIds = useAnatomyStore((s) => s.selectedRegionIds);
  const selectedStructureId = useAnatomyStore((s) => s.selectedStructureId);
  const symptomType = useAnatomyStore((s) => s.symptomType);
  const presenceStatus = useAnatomyStore((s) => s.presenceStatus);
  const severity = useAnatomyStore((s) => s.severity);
  const duration = useAnatomyStore((s) => s.duration);
  const onset = useAnatomyStore((s) => s.onset);
  const radiationRegionId = useAnatomyStore((s) => s.radiationRegionId);

  useEffect(() => {
    if (showInlineBodyMap && !anatomyCatalog) {
      void fetchCanonicalRegionsCatalog().then(setAnatomyCatalog).catch(() => {});
    }
  }, [showInlineBodyMap, anatomyCatalog, setAnatomyCatalog]);

  const doctorAnimState = useDoctorAnimationStore((s) => s.animationState);
  const dispatchDoctor = useDoctorAnimationStore((s) => s.dispatchEvent);
  const voiceStatus = useQuery({ queryKey: ["sys-voice"], queryFn: () => sympakinApi.voiceStatus(), staleTime: 30_000 });
  const ttsReady = voiceStatus.data?.tts_ready === true;
  const autoSpeakResponses = useVoiceStore((s) => s.autoSpeakResponses);
  const hasUserGestureConsent = useVoiceStore((s) => s.hasUserGestureConsent);
  const muted = useVoiceStore((s) => s.muted);

  const [inputText, setInputText] = useState("");
  const [inputValidationMsg, setInputValidationMsg] = useState<string | null>(null);
  const notesRef = useRef<HTMLDivElement | null>(null);
  const playbackRef = useRef<VoicePlaybackHandle | null>(null);
  const lastSpokenKeyRef = useRef<string>("");

  useEffect(() => {
    dispatchDoctor({ type: "SCENE_READY" });
  }, [dispatchDoctor]);

  // If user navigated straight to /consultation without an active session, create a clean local greeting session
  const autoBootRef = useRef(false);
  useEffect(() => {
    if (!sessionId && !routeSessionId && !requestPending && !autoBootRef.current) {
      autoBootRef.current = true;
      void startConsultation({ age: 36, sex: "F", initialMessage: null });
    }
  }, [sessionId, routeSessionId, requestPending, startConsultation]);

  const activeSafety = latestTurn?.safety_status ?? {
    status: "SAFE",
    escalation_required: false,
    triggered_rules: [],
    warnings: [],
    ood_detected: false,
    contradictory_evidence: false,
    requires_clinician_review: true,
  };

  const pendingProposals = latestTurn?.pending_proposals ?? [];
  const pendingQuestion = latestTurn?.pending_question ?? null;
  const activeClarification = latestTurn?.clarification_request ?? null;
  const isPaused = latestTurn?.dialogue_state === "ASSESSMENT_PAUSED";
  const isTerminal =
    latestTurn?.dialogue_state === "ASSESSMENT_COMPLETE" ||
    latestTurn?.dialogue_state === "SESSION_TERMINATED" ||
    latestTurn?.dialogue_state === "ESCALATION_REQUIRED";

  const latestSpokenText =
    latestTurn?.speech_friendly_text ||
    latestTurn?.assistant_message ||
    (pendingQuestion ? pendingQuestion.question_text : null);

  useEffect(() => {
    if (!latestTurn || !latestSpokenText) return;
    const key = `${latestTurn.session_id}:${latestTurn.revision}:${latestSpokenText}`;
    if (key === lastSpokenKeyRef.current) return;
    if (ttsReady && hasUserGestureConsent && autoSpeakResponses && !muted && !isPaused && !activeSafety.escalation_required) {
      lastSpokenKeyRef.current = key;
      void playbackRef.current?.speakText(latestSpokenText);
    }
  }, [latestTurn, latestSpokenText, ttsReady, hasUserGestureConsent, autoSpeakResponses, muted, isPaused, activeSafety.escalation_required]);

  const handleSendInput = async (e?: React.FormEvent) => {
    e?.preventDefault();
    playbackRef.current?.stopPlayback();
    useVoiceStore.getState().setPreferences({ hasUserGestureConsent: true });
    const cleaned = inputText.trim();
    if (!cleaned) {
      setInputValidationMsg("Please enter a symptom description or response before sending.");
      return;
    }
    if (cleaned.length > 4000) {
      setInputValidationMsg("Input exceeds 4,000 characters.");
      return;
    }
    setInputValidationMsg(null);
    if (!sessionId || !sessionToken) {
      await startConsultation({ age: 36, sex: "F", initialMessage: cleaned });
      setInputText("");
      return;
    }
    const turn = await sendMessage(cleaned);
    if (turn) {
      setInputText("");
    }
  };

  return (
    <AppShell
      onEndSession={deleteAndExit}
      onFocusObservations={() => notesRef.current?.scrollIntoView({ behavior: "smooth" })}
    >
      <div className="space-y-3">
        <h1 className="sr-only">SympAkin Virtual Consultation Room</h1>
        {/* Top Priority Safety Banner — renders independently of 3D WebGL */}
        <SafetyAlertBanner safety={activeSafety} />

        {/* Backend Degraded / Recoverable Error Notice */}
        {latestTurn?.degraded_mode && (
          <div
            data-testid="worker-degraded-banner"
            className="rounded-xl border border-[#F5D08A] bg-[#FDF7EC] px-4 py-2 text-xs text-[#8F651C]"
          >
            <strong>Offline Rule-Based NLP Fallback Active:</strong> Local PyTorch worker unavailable or bypassed; deterministic clinical rules remain active cleanly.
          </div>
        )}

        {lastError && (
          <div
            role="alert"
            data-testid="api-error-banner"
            className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[#FECDCA] bg-[#FEF3F2] px-4 py-2.5 text-xs text-[#912018]"
          >
            <div>
              <strong>{lastError.title}:</strong> {lastError.detail} ({lastError.code})
            </div>
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={syncSessionState}
                className="inline-flex items-center gap-1 rounded-lg border border-[#FECDCA] bg-white px-2.5 py-1 font-semibold text-[#912018] hover:bg-[#FEF3F2]"
              >
                <RefreshCw className="h-3 w-3" />
                <span>Sync Latest State</span>
              </button>
              <button
                type="button"
                onClick={() => useSessionStore.getState().setLastError(null)}
                aria-label="Dismiss error"
                className="p-1"
              >
                <X className="h-3.5 w-3.5" />
              </button>
            </div>
          </div>
        )}

        {/* Main Responsive Grid: Central 3D Consultation Viewport + Right Consultation Panel */}
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
          {/* Central 3D Consultation Column */}
          <div className="flex flex-col gap-3 lg:col-span-7 xl:col-span-8">
            <LanguageSwitcherBar />
            <ConsultationCanvas
              doctorState={doctorAnimState}
              confirmedCount={latestTurn?.confirmed_evidence_count ?? 0}
              pendingCount={pendingProposals.length}
              bodyMapOpen={showInlineBodyMap}
              summaryViewOpen={false}
              clarificationActive={Boolean(activeClarification)}
              isSafetyAlert={activeSafety.escalation_required}
              isPaused={isPaused}
              isSessionEnded={isTerminal && !activeSafety.escalation_required}
              onSelectTablet={() => notesRef.current?.scrollIntoView({ behavior: "smooth" })}
            />

            <VoicePlaybackBar
              ref={playbackRef}
              sessionId={sessionId}
              sessionToken={sessionToken}
              latestSpokenText={latestSpokenText}
              isSafetyAlert={activeSafety.escalation_required}
              isPaused={isPaused}
            />

            {/* Bottom Consultation Input Area (Section 12 & 27) */}
            <form
              onSubmit={handleSendInput}
              className="hospital-card p-3.5 space-y-2.5"
              aria-label="Symptom description and consultation input"
            >
              <div className="flex items-center justify-between gap-2 text-xs text-[#4D6879]">
                <label htmlFor="symptom-nl-input" className="font-semibold text-[#173C55]">
                  Describe your symptoms or reply in natural language
                </label>
                <div className="flex items-center gap-2">
                  {sessionId && !isTerminal && (
                    <>
                      {isPaused ? (
                        <button
                          type="button"
                          disabled={requestPending}
                          data-testid="resume-consultation-btn"
                          onClick={resumeSession}
                          className="inline-flex items-center gap-1 rounded-lg border border-[#2384B8] bg-[#E8F4FC] px-2.5 py-1 text-[11px] font-semibold text-[#173C55]"
                        >
                          <Play className="h-3 w-3" /> Resume
                        </button>
                      ) : (
                        <button
                          type="button"
                          disabled={requestPending}
                          data-testid="pause-consultation-btn"
                          onClick={pauseSession}
                          className="inline-flex items-center gap-1 rounded-lg border border-[#D9E7EF] bg-white px-2.5 py-1 text-[11px] font-medium text-[#203B4C] hover:bg-[#F5FAFE]"
                        >
                          <Pause className="h-3 w-3" /> Pause
                        </button>
                      )}
                      <button
                        type="button"
                        disabled={requestPending}
                        data-testid="finish-consultation-btn"
                        onClick={finishSession}
                        className="inline-flex items-center gap-1 rounded-lg border border-[#D9E7EF] bg-white px-2.5 py-1 text-[11px] font-medium text-[#173C55] hover:bg-[#E8F4FC]"
                      >
                        <Square className="h-3 w-3" /> Finish &amp; View Summary
                      </button>
                    </>
                  )}
                </div>
              </div>

              <textarea
                id="symptom-nl-input"
                data-testid="symptom-nl-input"
                rows={2}
                disabled={requestPending || isPaused}
                placeholder={
                  isPaused
                    ? "Session paused — click Resume above to continue..."
                    : "e.g., I have fever, cough, and chest discomfort since yesterday morning..."
                }
                value={inputText}
                onFocus={() => dispatchDoctor({ type: "INPUT_TYPING" })}
                onChange={(e) => {
                  setInputText(e.target.value);
                  if (e.target.value.trim()) dispatchDoctor({ type: "INPUT_TYPING" });
                }}
                onKeyDown={(e) => {
                  if (e.key === "Enter" && !e.shiftKey) {
                    e.preventDefault();
                    void handleSendInput();
                  }
                }}
                className="w-full rounded-xl border border-[#D9E7EF] bg-[#F5FAFE] px-3.5 py-2.5 text-sm text-[#173C55] placeholder:text-[#617B8C] disabled:opacity-60"
              />

              {inputValidationMsg && (
                <p className="text-xs font-medium text-[#B42318]">{inputValidationMsg}</p>
              )}

              <VoiceControlsPanel
                sessionId={sessionId}
                sessionToken={sessionToken}
                disabled={requestPending || isPaused}
                onStopDoctorSpeech={() => playbackRef.current?.stopPlayback()}
                onSubmitApprovedTranscript={async (approved) => {
                  await sendMessage(approved);
                }}
              />

              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex flex-wrap items-center gap-1.5">
                  <button
                    type="button"
                    data-testid="toggle-inline-bodymap-btn"
                    onClick={() => setShowInlineBodyMap((v) => !v)}
                    className={`inline-flex items-center gap-1 rounded-lg border px-2.5 py-1.5 text-[11px] font-medium ${
                      showInlineBodyMap
                        ? "border-[#2384B8] bg-[#E8F4FC] text-[#173C55]"
                        : "border-[#D9E7EF] bg-white text-[#4D6879] hover:bg-[#F5FAFE]"
                    }`}
                  >
                    <UserCheck className="h-3.5 w-3.5" /> {showInlineBodyMap ? "Hide Inline Body Map" : "Inline Body Map"}
                  </button>
                  <Link
                    to="/body-map"
                    data-testid="open-full-bodymap-link"
                    className="inline-flex items-center gap-1 rounded-lg border border-[#D9E7EF] bg-white px-2.5 py-1.5 text-[11px] font-medium text-[#2384B8] hover:bg-[#F5FAFE]"
                  >
                    <UserCheck className="h-3.5 w-3.5" /> Full 3D Anatomy
                  </Link>
                  <button
                    type="button"
                    onClick={() => setInputText("")}
                    disabled={!inputText}
                    className="rounded-lg px-2 py-1.5 text-[11px] font-medium text-[#4D6879] hover:bg-[#F5FAFE] disabled:opacity-40"
                  >
                    Clear
                  </button>
                </div>

                <div className="flex items-center gap-2">
                  <button
                    type="submit"
                    disabled={requestPending || isPaused}
                    data-testid="send-symptom-btn"
                    className="inline-flex items-center gap-1.5 rounded-xl bg-[#2384B8] px-4 py-2 text-xs font-semibold text-white hover:bg-[#1B6E9B] disabled:opacity-50"
                  >
                    <Send className="h-3.5 w-3.5" />
                    <span>{requestPending ? "Processing..." : "Send"}</span>
                  </button>
                </div>
              </div>
            </form>

            {showInlineBodyMap && (
              <div
                data-testid="inline-consultation-bodymap"
                className="grid grid-cols-1 gap-3 md:grid-cols-2 rounded-2xl border border-[#BFE0F3] bg-[#F9FCFF] p-3"
              >
                <BodyMapCanvas compact />
                <SymptomLocalizationPanel
                  sessionActive={Boolean(sessionId && sessionToken)}
                  busy={requestPending}
                  onSubmitObservation={async () => {
                    const targets = selectedRegionIds.length
                      ? selectedRegionIds
                      : activeRegionId
                        ? [activeRegionId]
                        : [];
                    if (!targets.length) return;
                    await submitAnatomyObservations({
                      regionIds: targets,
                      symptomType,
                      presenceStatus,
                      severity,
                      duration,
                      onset,
                      radiationRegionId,
                      layer: "surface",
                      selectedStructureId,
                    });
                  }}
                />
              </div>
            )}
          </div>

          {/* Right Structured Consultation Panel (~360-400px desktop) */}
          <div className="flex flex-col gap-3 lg:col-span-5 xl:col-span-4">
            <SessionProgressStepper
              dialogueState={latestTurn?.dialogue_state}
              questionsAsked={dialogueState?.previously_asked_questions?.length ?? 0}
              confirmedCount={latestTurn?.confirmed_evidence_count ?? 0}
            />

            {!activeSafety.escalation_required && (
              <>
                <PendingProposalsPanel
                  proposals={pendingProposals}
                  busy={requestPending}
                  onSubmitActions={async (items) => {
                    await confirmProposalsViaBackend(items, "PROCESS_ITEMS");
                  }}
                  onConfirmAll={async () => {
                    await confirmProposalsViaBackend([], "CONFIRM_ALL");
                  }}
                  onRejectAll={async () => {
                    await confirmProposalsViaBackend([], "REJECT_ALL");
                  }}
                />

                <ClarificationPanel
                  clarification={activeClarification}
                  busy={requestPending}
                  onSelectChoice={async (label) => {
                    await sendMessage(label);
                  }}
                />

                {!pendingProposals.length && !activeClarification && !isPaused && (
                  <AdaptiveQuestionCard
                    question={pendingQuestion}
                    busy={requestPending}
                    onAnswerText={async (ans) => {
                      await sendMessage(ans);
                    }}
                  />
                )}
              </>
            )}

            <div ref={notesRef}>
              <ConfirmedObservationsPanel
                ledger={ledger}
                unsupportedObservations={latestTurn?.unsupported_observations}
                rejectedObservations={dialogueState?.rejected_observations}
                busy={requestPending}
                onStageCorrection={async (eid, newStatus) => {
                  await confirmProposalsViaBackend(
                    [{ action: "CORRECT", evidence_id: eid, presence_status: newStatus, reason: "notes_panel_correction" }],
                    "PROCESS_ITEMS",
                  );
                }}
              />
            </div>

            <ConsultationTimeline entries={timeline} />

            {latestTurn?.dialogue_state === "INSUFFICIENT_INFORMATION" && (
              <div className="rounded-xl border border-[#F5D08A] bg-[#FDF7EC] p-3 text-xs text-[#8F651C]">
                <div className="flex items-center gap-1.5 font-semibold">
                  <Activity className="h-4 w-4" /> Insufficient Confirmed Evidence — Safe Abstention
                </div>
                <p className="mt-1">
                  SympAkin abstained from forcing an unsupported differential. Describe recognizable symptoms or review your summary.
                </p>
              </div>
            )}
          </div>
        </div>
      </div>
    </AppShell>
  );
};
