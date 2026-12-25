import { useCallback } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "react-router-dom";
import { getApiErrorGuidance, sympakinApi } from "@/services/api/client";
import { ProposalActionItem, ResearchMode } from "@/schemas/api";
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
    [sessionId, sessionToken, revision, requestPending, setRequestPending, setLastError, dispatchDoctor, recordTurnResponse, syncDoctorFromTurn, queryClient],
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
    [sessionId, sessionToken, revision, requestPending, setRequestPending, setLastError, dispatchDoctor, queryClient, appendSystemEvent],
  );

  const pauseSession = useCallback(async () => {
    if (!sessionId || !sessionToken || requestPending) return;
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
  }, [sessionId, sessionToken, revision, requestPending, setRequestPending, recordTurnResponse, dispatchDoctor, setLastError]);

  const resumeSession = useCallback(async () => {
    if (!sessionId || !sessionToken || requestPending) return;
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
  }, [sessionId, sessionToken, revision, requestPending, setRequestPending, recordTurnResponse, dispatchDoctor, syncDoctorFromTurn, setLastError]);

  const finishSession = useCallback(async () => {
    if (!sessionId || !sessionToken || requestPending) return;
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
  }, [sessionId, sessionToken, revision, requestPending, setRequestPending, recordTurnResponse, dispatchDoctor, navigate, setLastError]);

  const deleteAndExit = useCallback(async () => {
    if (sessionId && sessionToken) {
      try {
        await sympakinApi.deleteConversation(sessionId, sessionToken);
      } catch {
        // Proceed clearing client memory even if backend already expired
      }
    }
    clearSession();
    dispatchDoctor({ type: "IDLE_TIMEOUT" });
    navigate("/");
  }, [sessionId, sessionToken, clearSession, dispatchDoctor, navigate]);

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
    syncSessionState,
    pauseSession,
    resumeSession,
    finishSession,
    deleteAndExit,
  };
}
