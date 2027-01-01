import { useCallback } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "react-router-dom";
import { ApiError, getApiErrorGuidance, sympakinApi } from "@/services/api/client";
import { ProposalActionItem, ResearchMode } from "@/schemas/api";
import { useVoiceStore } from "@/stores/voiceStore";
import { useAnatomyStore } from "@/stores/anatomyStore";
import { useSessionStore } from "@/stores/sessionStore";
import { useDoctorAnimationStore } from "@/stores/doctorAnimationStore";

function mkIdemKey(prefix: string): string {
  return `${prefix}_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`;
}

export function useConsultationController() {
  const queryClient = useQueryClient();
  const navigate = useNavigate();

  const {
    sessionId,
    sessionToken,
    revision,
    researchMode,
    licenseProfile,
    latestTurn,
    timeline,
    requestPending,
    lastError,
    setActiveSession,
    recordTurnResponse,
    appendSystemEvent,
    setRequestPending,
    setLastError,
    clearSession,
  } = useSessionStore();

  const dispatchDoctor = useDoctorAnimationStore((s) => s.dispatchEvent);

  const ledgerQuery = useQuery({
    queryKey: ["evidence-ledger", sessionId, revision],
    queryFn: () => sympakinApi.getEvidenceLedger(sessionId!, sessionToken!),
    enabled: Boolean(sessionId && sessionToken),
    staleTime: 10_000,
  });

  const stateQuery = useQuery({
    queryKey: ["conversation-state", sessionId, revision],
    queryFn: () => sympakinApi.getConversationState(sessionId!, sessionToken!),
    enabled: Boolean(sessionId && sessionToken),
    staleTime: 10_000,
  });

  const syncDoctorFromTurn = useCallback(
    (turn: NonNullable<typeof latestTurn>) => {
      const isSafety = Boolean(turn.safety_status?.escalation_required);
      const isPaused = turn.dialogue_state === "ASSESSMENT_PAUSED";
      const isCompleted =
        turn.dialogue_state === "ASSESSMENT_COMPLETE" ||
        turn.dialogue_state === "SESSION_TERMINATED" ||
        turn.dialogue_state === "INSUFFICIENT_INFORMATION";

      if (isSafety) {
        dispatchDoctor({ type: "SAFETY_ESCALATION" }, { isSafetyActive: true });
      } else if (isCompleted) {
        dispatchDoctor({ type: "SESSION_COMPLETED" }, { isCompleted: true });
      } else if (isPaused) {
        dispatchDoctor({ type: "SESSION_PAUSED" }, { isPaused: true });
      } else if (turn.clarification_request) {
        dispatchDoctor({ type: "CLARIFICATION_REQUESTED" });
      } else if ((turn.pending_proposals?.length ?? 0) > 0) {
        dispatchDoctor({ type: "PROPOSALS_RECEIVED" });
      } else if (turn.pending_question) {
        dispatchDoctor({ type: "QUESTION_RECEIVED" });
      } else {
        dispatchDoctor({ type: "OBSERVATION_CONFIRMED" });
      }
    },
    [dispatchDoctor],
  );

  const syncSessionState = useCallback(async () => {
    if (!sessionId || !sessionToken) return;
    setRequestPending(true);
    try {
      const st = await sympakinApi.getConversationState(sessionId, sessionToken);
      useSessionStore.setState({ revision: st.revision, lastError: null });
      await queryClient.invalidateQueries({ queryKey: ["evidence-ledger", sessionId] });
      await queryClient.invalidateQueries({ queryKey: ["conversation-state", sessionId] });
      appendSystemEvent(`Synchronized authoritative backend state at revision ${st.revision}.`);
      dispatchDoctor({ type: "ERROR_RECOVERED" });
    } catch (err) {
      const g = getApiErrorGuidance(err);
      setLastError({ title: g.title, detail: g.detail, code: g.code, status: g.status });
    } finally {
      setRequestPending(false);
    }
  }, [sessionId, sessionToken, queryClient, appendSystemEvent, dispatchDoctor, setRequestPending, setLastError]);

  const startConsultation = useCallback(
    async (params: {
      age?: number | null;
      sex?: "M" | "F" | "OTHER" | "UNKNOWN" | null;
      initialMessage?: string | null;
      researchMode?: ResearchMode;
      licenseProfile?: "unrestricted" | "research_only";
    }) => {
      if (requestPending) return null;
      setRequestPending(true);
      setLastError(null);
      dispatchDoctor({ type: "CONSULTATION_STARTED" });
      try {
        const res = await sympakinApi.startConversation({
          age: params.age ?? null,
          sex: params.sex ?? null,
          initial_message: params.initialMessage?.trim() || null,
          research_mode: params.researchMode ?? researchMode,
          license_profile: params.licenseProfile ?? licenseProfile,
        });
        setActiveSession(res, params.initialMessage);
        if (res.safety_status.escalation_required) {
          dispatchDoctor({ type: "SAFETY_ESCALATION" }, { isSafetyActive: true });
        } else if ((res.pending_proposals?.length ?? 0) > 0) {
          dispatchDoctor({ type: "PROPOSALS_RECEIVED" });
        } else if (res.clarification_request) {
          dispatchDoctor({ type: "CLARIFICATION_REQUESTED" });
        } else if (res.pending_question) {
          dispatchDoctor({ type: "QUESTION_RECEIVED" });
        }
        navigate(`/consultation/${encodeURIComponent(res.session_id)}`);
        return res;
      } catch (err) {
        const g = getApiErrorGuidance(err);
        setLastError({ title: g.title, detail: g.detail, code: g.code, status: g.status });
        dispatchDoctor({ type: "REQUEST_FAILED" });
        return null;
      } finally {
        setRequestPending(false);
      }
    },
    [requestPending, researchMode, licenseProfile, setRequestPending, setLastError, dispatchDoctor, setActiveSession, navigate],
  );

  const sendMessage = useCallback(
    async (message: string, proposalActions?: ProposalActionItem[], displayPatientText = true) => {
      if (!sessionId || !sessionToken || useSessionStore.getState().requestPending) return null;
      const trimmed = message.trim();
      if (!trimmed) return null;
      useSessionStore.getState().setRequestPending(true);
      setLastError(null);
      dispatchDoctor({ type: "INPUT_SUBMITTED" });
      try {
        dispatchDoctor({ type: "NLP_REQUEST_ACTIVE" });
        const turn = await sympakinApi.sendConversationMessage(sessionId, sessionToken, {
          message: trimmed,
          expected_revision: useSessionStore.getState().revision,
          idempotency_key: mkIdemKey("msg"),
          proposal_actions: proposalActions,
        });
        recordTurnResponse(turn, displayPatientText ? trimmed : null);
        syncDoctorFromTurn(turn);
        await queryClient.invalidateQueries({ queryKey: ["evidence-ledger", sessionId] });
        await queryClient.invalidateQueries({ queryKey: ["conversation-state", sessionId] });
        return turn;
      } catch (err) {
        const g = getApiErrorGuidance(err);
        setLastError({ title: g.title, detail: g.detail, code: g.code, status: g.status });
        dispatchDoctor({ type: "REQUEST_FAILED" });
        return null;
      } finally {
        setRequestPending(false);
      }
    },
    [sessionId, sessionToken, setRequestPending, setLastError, dispatchDoctor, recordTurnResponse, syncDoctorFromTurn, queryClient],
  );

  const confirmProposalsViaBackend = useCallback(
    async (items: ProposalActionItem[], batchAction: "PROCESS_ITEMS" | "CONFIRM_ALL" | "REJECT_ALL" = "PROCESS_ITEMS") => {
      if (!sessionId || !sessionToken || useSessionStore.getState().requestPending) return null;
      useSessionStore.getState().setRequestPending(true);
      setLastError(null);
      dispatchDoctor({ type: "NLP_REQUEST_ACTIVE" });
      try {
        const res = await sympakinApi.confirmEvidenceBatch(sessionId, sessionToken, {
          items,
          batch_action: batchAction,
          expected_revision: useSessionStore.getState().revision,
          idempotency_key: mkIdemKey("conf"),
        });
        // Refresh full dialogue view & ledger cleanly from authoritative backend
        const [stView] = await Promise.all([
          sympakinApi.getConversationState(sessionId, sessionToken),
          queryClient.invalidateQueries({ queryKey: ["evidence-ledger", sessionId] }),
        ]);
        const prev = useSessionStore.getState().latestTurn;
        if (prev) {
          useSessionStore.setState({
            revision: stView.revision,
            latestTurn: {
              ...prev,
              revision: stView.revision,
              dialogue_state: stView.dialogue_state,
              pending_proposals: stView.pending_evidence_proposals,
              pending_question: stView.current_pending_question ?? null,
              clarification_request: stView.pending_clarifications[0] ?? null,
              confirmed_evidence_count: Object.keys(stView.confirmed_observations).length,
              safety_status: stView.safety_status,
              assessment_status: res.state,
              requires_confirmation: stView.pending_evidence_proposals.length > 0,
            },
          });
        } else {
          useSessionStore.setState({ revision: stView.revision });
        }

        if (res.correction_confirmation_required) {
          appendSystemEvent("Replacement correction proposal staged. Please explicitly Confirm to replace prior value.");
          dispatchDoctor({ type: "PROPOSALS_RECEIVED" });
        } else if (batchAction === "REJECT_ALL") {
          appendSystemEvent("Pending symptom proposals rejected without committing.");
          if (stView.pending_clarifications.length > 0) {
            dispatchDoctor({ type: "CLARIFICATION_REQUESTED" });
          } else {
            dispatchDoctor({ type: "OBSERVATION_CONFIRMED" });
          }
        } else {
          appendSystemEvent(
            `Confirmed ${res.confirmed_items_count ?? 0} observation(s)` +
              (res.rejected_items_count ? `, rejected ${res.rejected_items_count}` : "") +
              ".",
          );
          if (Array.isArray((res as Record<string, unknown>).spatial_observations)) {
            useAnatomyStore
              .getState()
              .setSpatialObservations(
                (res as Record<string, unknown>).spatial_observations as ReturnType<
                  typeof useAnatomyStore.getState
                >["spatialObservations"],
              );
          }
          if (stView.safety_status.escalation_required) {
            dispatchDoctor({ type: "SAFETY_ESCALATION" }, { isSafetyActive: true });
          } else if (stView.pending_evidence_proposals.length > 0) {
            dispatchDoctor({ type: "PROPOSALS_RECEIVED" });
          } else if (stView.current_pending_question) {
            dispatchDoctor({ type: "QUESTION_RECEIVED" });
          } else {
            dispatchDoctor({ type: "OBSERVATION_CONFIRMED" });
          }
        }
        return res;
      } catch (err) {
        const g = getApiErrorGuidance(err);
        setLastError({ title: g.title, detail: g.detail, code: g.code, status: g.status });
        dispatchDoctor({ type: "REQUEST_FAILED" });
        return null;
      } finally {
        setRequestPending(false);
      }
    },
    [sessionId, sessionToken, setRequestPending, setLastError, dispatchDoctor, queryClient, appendSystemEvent],
  );

  const pauseSession = useCallback(async () => {
    if (!sessionId || !sessionToken || useSessionStore.getState().requestPending) return;
    setRequestPending(true);
    try {
      const turn = await sympakinApi.pauseConversation(sessionId, sessionToken, useSessionStore.getState().revision, mkIdemKey("pause"));
      recordTurnResponse(turn, null);
      dispatchDoctor({ type: "SESSION_PAUSED" }, { isPaused: true });
    } catch (err) {
      const g = getApiErrorGuidance(err);
      setLastError({ title: g.title, detail: g.detail, code: g.code, status: g.status });
    } finally {
      setRequestPending(false);
    }
  }, [sessionId, sessionToken, setRequestPending, recordTurnResponse, dispatchDoctor, setLastError]);

  const resumeSession = useCallback(async () => {
    if (!sessionId || !sessionToken || useSessionStore.getState().requestPending) return;
    setRequestPending(true);
    try {
      const turn = await sympakinApi.resumeConversation(sessionId, sessionToken, useSessionStore.getState().revision, mkIdemKey("resume"));
      recordTurnResponse(turn, null);
      dispatchDoctor({ type: "SESSION_RESUMED" });
      syncDoctorFromTurn(turn);
    } catch (err) {
      const g = getApiErrorGuidance(err);
      setLastError({ title: g.title, detail: g.detail, code: g.code, status: g.status });
    } finally {
      setRequestPending(false);
    }
  }, [sessionId, sessionToken, setRequestPending, recordTurnResponse, dispatchDoctor, syncDoctorFromTurn, setLastError]);

  const submitAnatomyObservations = useCallback(
    async (params: {
      regionIds: string[];
      symptomType: string;
      presenceStatus: "PRESENT" | "ABSENT" | "UNCERTAIN";
      severity?: number | null;
      duration?: string | null;
      onset?: string | null;
      radiationRegionId?: string | null;
      layer?: "surface" | "skeletal" | "muscular" | "organs";
      selectedStructureId?: string | null;
    }) => {
      if (!sessionId || !sessionToken || useSessionStore.getState().requestPending) return null;
      if (!params.regionIds.length) return null;
      useSessionStore.getState().setRequestPending(true);
      setLastError(null);
      dispatchDoctor({ type: "INPUT_SUBMITTED" });
      dispatchDoctor({ type: "NLP_REQUEST_ACTIVE" });

      let lastResp = null;
      try {
        for (const rid of params.regionIds) {
          lastResp = await sympakinApi.observeAnatomy(sessionId, sessionToken, {
            region_id: rid,
            symptom_type: params.symptomType,
            presence_status: params.presenceStatus,
            severity: params.severity ?? null,
            duration: params.duration ?? null,
            onset: params.onset ?? null,
            radiation_region_id: params.radiationRegionId ?? null,
            layer: params.layer ?? "surface",
            selected_structure_id: params.selectedStructureId ?? null,
            expected_revision: useSessionStore.getState().revision,
            idempotency_key: mkIdemKey(`anat_${rid}`),
          });

          const prevTurn = useSessionStore.getState().latestTurn;
          useSessionStore.setState({
            revision: lastResp.revision,
            latestTurn: prevTurn
              ? {
                  ...prevTurn,
                  revision: lastResp.revision,
                  pending_proposals: lastResp.pending_proposals,
                  clarification_request: lastResp.clarification_requests[0] ?? null,
                  safety_status: lastResp.safety_screen,
                  unsupported_observations: lastResp.unsupported_observations,
                  requires_confirmation: lastResp.requires_confirmation,
                }
              : prevTurn,
          });
          useAnatomyStore.getState().setSpatialObservations(lastResp.spatial_observations, lastResp.doctor_cue);
          appendSystemEvent(lastResp.doctor_cue, lastResp.safety_screen.escalation_required ? "safety" : "system");
        }

        if (lastResp) {
          if (lastResp.safety_screen.escalation_required) {
            dispatchDoctor({ type: "SAFETY_ESCALATION" }, { isSafetyActive: true });
          } else if (lastResp.pending_proposals.length > 0) {
            dispatchDoctor({ type: "PROPOSALS_RECEIVED" });
          } else {
            dispatchDoctor({ type: "OBSERVATION_CONFIRMED" });
          }
          await Promise.all([
            queryClient.invalidateQueries({ queryKey: ["evidence-ledger", sessionId] }),
            queryClient.invalidateQueries({ queryKey: ["conversation-state", sessionId] }),
          ]);
        }
        return lastResp;
      } catch (err) {
        const g = getApiErrorGuidance(err);
        setLastError({ title: g.title, detail: g.detail, code: g.code, status: g.status });
        dispatchDoctor({ type: "REQUEST_FAILED" });
        return null;
      } finally {
        setRequestPending(false);
      }
    },
    [sessionId, sessionToken, setRequestPending, setLastError, dispatchDoctor, appendSystemEvent, queryClient],
  );

  const finishSession = useCallback(async () => {
    if (!sessionId || !sessionToken || useSessionStore.getState().requestPending) return;
    setRequestPending(true);
    try {
      const turn = await sympakinApi.finishConversation(sessionId, sessionToken, useSessionStore.getState().revision, mkIdemKey("finish"));
      recordTurnResponse(turn, null);
      dispatchDoctor({ type: "SESSION_COMPLETED" }, { isCompleted: true });
      navigate(`/assessment/${encodeURIComponent(sessionId)}`);
    } catch (err) {
      const g = getApiErrorGuidance(err);
      setLastError({ title: g.title, detail: g.detail, code: g.code, status: g.status });
    } finally {
      setRequestPending(false);
    }
  }, [sessionId, sessionToken, setRequestPending, recordTurnResponse, dispatchDoctor, navigate, setLastError]);

  const deleteAndExit = useCallback(async () => {
    if (sessionId && sessionToken) {
      try {
        await sympakinApi.deleteConversation(sessionId, sessionToken);
      } catch (err) {
        if (!(err instanceof ApiError && err.httpStatus === 404)) {
          const guidance = getApiErrorGuidance(err);
          setLastError({ title: "Session deletion failed", detail: guidance.detail, code: guidance.code, status: guidance.status });
          return;
        }
      }
      queryClient.removeQueries({ predicate: (query) => query.queryKey.includes(sessionId) });
    }
    useAnatomyStore.getState().resetAnatomySessionState();
    useVoiceStore.getState().resetAllVoiceState();
    clearSession();
    dispatchDoctor({ type: "IDLE_TIMEOUT" });
    navigate("/");
  }, [sessionId, sessionToken, clearSession, dispatchDoctor, navigate, queryClient, setLastError]);

  return {
    sessionId,
    sessionToken,
    revision,
    latestTurn,
    timeline,
    requestPending,
    lastError,
    ledger: ledgerQuery.data,
    dialogueState: stateQuery.data,
    startConsultation,
    sendMessage,
    confirmProposalsViaBackend,
    submitAnatomyObservations,
    syncSessionState,
    pauseSession,
    resumeSession,
    finishSession,
    deleteAndExit,
  };
}
