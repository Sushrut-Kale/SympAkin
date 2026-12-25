import { create } from "zustand";
import { ConversationTurnResponse, ResearchMode } from "@/schemas/api";

export interface TimelineEntry {
  id: string;
  timestamp: string;
  role: "patient" | "assistant" | "system" | "safety";
  text: string;
  responseType?: string;
  turnId?: number;
}

/** Strictly in-memory session storage (zero localStorage persistence of patient text or tokens). */
export interface SessionClientState {
  sessionId: string | null;
  sessionToken: string | null;
  revision: number;
  researchMode: ResearchMode;
  licenseProfile: "unrestricted" | "research_only";
  latestTurn: ConversationTurnResponse | null;
  timeline: TimelineEntry[];
  requestPending: boolean;
  lastError: { title: string; detail: string; code: string; status: number } | null;
  setActiveSession: (turn: ConversationTurnResponse, initialPatientMsg?: string | null) => void;
  recordTurnResponse: (turn: ConversationTurnResponse, patientMsg?: string | null) => void;
  appendSystemEvent: (text: string, role?: "system" | "safety") => void;
  setRequestPending: (pending: boolean) => void;
  setLastError: (err: SessionClientState["lastError"]) => void;
  setResearchConfig: (mode: ResearchMode, license: "unrestricted" | "research_only") => void;
  clearSession: () => void;
}

export const useSessionStore = create<SessionClientState>((set) => ({
  sessionId: null,
  sessionToken: null,
  revision: 0,
  researchMode: "LEGACY_BAYESIAN",
  licenseProfile: "research_only",
  latestTurn: null,
  timeline: [],
  requestPending: false,
  lastError: null,

  setActiveSession: (turn, initialPatientMsg) =>
    set(() => {
      const now = new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
      const items: TimelineEntry[] = [];
      if (initialPatientMsg?.trim()) {
        items.push({ id: `p_0_${Date.now()}`, timestamp: now, role: "patient", text: initialPatientMsg.trim(), turnId: 0 });
      }
      items.push({
        id: `a_${turn.turn_id}_${Date.now()}`,
        timestamp: now,
        role: turn.safety_status.escalation_required ? "safety" : "assistant",
        text: turn.assistant_message,
        responseType: turn.response_type,
        turnId: turn.turn_id,
      });
      return {
        sessionId: turn.session_id,
        sessionToken: turn.session_token ?? null,
        revision: turn.revision,
        latestTurn: turn,
        timeline: items,
        lastError: null,
      };
    }),

  recordTurnResponse: (turn, patientMsg) =>
    set((state) => {
      const now = new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
      const next = [...state.timeline];
      if (patientMsg?.trim()) {
        next.push({
          id: `p_${turn.turn_id}_${Date.now()}_${next.length}`,
          timestamp: now,
          role: "patient",
          text: patientMsg.trim(),
          turnId: turn.turn_id,
        });
      }
      next.push({
        id: `a_${turn.turn_id}_${Date.now()}_${next.length}`,
        timestamp: now,
        role: turn.safety_status.escalation_required ? "safety" : "assistant",
        text: turn.assistant_message,
        responseType: turn.response_type,
        turnId: turn.turn_id,
      });
      return {
        revision: turn.revision,
        latestTurn: turn,
        timeline: next,
        lastError: null,
      };
    }),

  appendSystemEvent: (text, role = "system") =>
    set((state) => ({
      timeline: [
        ...state.timeline,
        {
          id: `sys_${Date.now()}_${state.timeline.length}`,
          timestamp: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
          role,
          text,
        },
      ],
    })),

  setRequestPending: (requestPending) => set({ requestPending }),
  setLastError: (lastError) => set({ lastError }),
  setResearchConfig: (researchMode, licenseProfile) => set({ researchMode, licenseProfile }),
  clearSession: () =>
    set({
      sessionId: null,
      sessionToken: null,
      revision: 0,
      latestTurn: null,
      timeline: [],
      requestPending: false,
      lastError: null,
    }),
}));
