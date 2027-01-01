import { z } from "zod";
import { useConnectionStore } from "@/services/connection/connectionManager";
import {
  AnatomyObserveResponseSchema,
  AnatomyRegionsResponseSchema,
  ConversationStateResponseSchema,
  ConversationSummaryResponseSchema,
  ConversationTurnResponseSchema,
  DifferentialResponseSchema,
  EvidenceConfirmResponseSchema,
  EvidenceLedgerResponseSchema,
  HealthReadyResponseSchema,
  ProposalActionItem,
  ReasoningStatusResponseSchema,
  ResearchMode,
  VoiceCapabilitiesResponseSchema,
  VoiceStatusResponseSchema,
  VoiceSynthesizeResponseSchema,
  VoiceTranscribeResponseSchema,
} from "@/schemas/api";

export class ApiError extends Error {
  readonly httpStatus: number;
  readonly errorCode: string;
  readonly correlationId?: string;
  readonly retryable: boolean;

  constructor(httpStatus: number, errorCode: string, message: string, correlationId?: string) {
    super(message);
    this.name = "ApiError";
    this.httpStatus = httpStatus;
    this.errorCode = errorCode;
    this.correlationId = correlationId;
    this.retryable = httpStatus === 409 || httpStatus === 429 || httpStatus >= 500;
  }
}

export function getApiErrorGuidance(err: unknown): {
  title: string;
  detail: string;
  actionLabel: string;
  code: string;
  status: number;
} {
  if (err instanceof ApiError) {
    switch (err.httpStatus) {
      case 401:
      case 403:
        return {
          title: "Session authorization invalid",
          detail: "Your session token is missing or rejected. Please start a new consultation.",
          actionLabel: "Start new session",
          code: err.errorCode,
          status: err.httpStatus,
        };
      case 404:
      case 410:
        return {
          title: "Session no longer available",
          detail: "This local consultation session expired or was deleted.",
          actionLabel: "Return to reception",
          code: err.errorCode,
          status: err.httpStatus,
        };
      case 409:
        return {
          title: "Session updated elsewhere",
          detail: "Your session state advanced before this request. Synchronize latest state before retrying.",
          actionLabel: "Sync session state",
          code: err.errorCode,
          status: err.httpStatus,
        };
      case 413:
        return {
          title: "Message exceeds size limit",
          detail: "Please shorten your symptom description before resending.",
          actionLabel: "Edit input",
          code: err.errorCode,
          status: err.httpStatus,
        };
      case 422:
        return {
          title: "Invalid or stale confirmation action",
          detail: err.message,
          actionLabel: "Refresh proposals",
          code: err.errorCode,
          status: err.httpStatus,
        };
      case 429:
        return {
          title: "Too many local requests",
          detail: "Please wait a moment before sending another update.",
          actionLabel: "Wait & retry",
          code: err.errorCode,
          status: err.httpStatus,
        };
      case 503:
        return {
          title: "Medical safety subsystem unavailable",
          detail: "Automated questioning is paused because the safety check failed to confirm availability. Seek clinician guidance for urgent symptoms.",
          actionLabel: "Retry health check",
          code: err.errorCode,
          status: err.httpStatus,
        };
      default:
        return {
          title: `Backend error (${err.httpStatus})`,
          detail: err.message,
          actionLabel: "Retry",
          code: err.errorCode,
          status: err.httpStatus,
        };
    }
  }
  return {
    title: "Local backend connection failed",
    detail: err instanceof Error ? err.message : "Could not reach SympAkin backend at 127.0.0.1.",
    actionLabel: "Retry",
    code: "NETWORK_ERROR",
    status: 0,
  };
}

function makeCorrelationId(): string {
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
    return crypto.randomUUID().replace(/-/g, "").slice(0, 16);
  }
  return `sym_${Date.now().toString(16)}`;
}

async function requestJson<T>(
  path: string,
  options: RequestInit & { sessionToken?: string | null; schema?: z.ZodType<T> } = {},
): Promise<T> {
  const { sessionToken, schema, headers, ...init } = options;
  const corrId = makeCorrelationId();
  const reqHeaders = new Headers(headers);
  reqHeaders.set("X-Correlation-ID", corrId);
  if (init.body && !reqHeaders.has("Content-Type")) {
    reqHeaders.set("Content-Type", "application/json");
  }
  if (sessionToken) {
    reqHeaders.set("X-Session-Token", sessionToken);
  }
  const conn = useConnectionStore.getState();
  for (const [k, v] of Object.entries(conn.getAuthHeaders())) {
    reqHeaders.set(k, v);
  }
  const targetUrl = path.startsWith("http") ? path : `${conn.activeApiBaseUrl}${path}`;

  const res = await fetch(targetUrl, { ...init, headers: reqHeaders });
  const text = await res.text();
  let parsed: unknown = null;
  if (text) {
    try {
      parsed = JSON.parse(text);
    } catch {
      parsed = { message: text };
    }
  }

  if (!res.ok) {
    const errObj = (parsed && typeof parsed === "object" ? parsed : {}) as Record<string, unknown>;
    const errCode = typeof errObj.error_code === "string" ? errObj.error_code : `HTTP_${res.status}`;
    const errMsg =
      typeof errObj.message === "string"
        ? errObj.message
        : typeof errObj.detail === "string"
          ? errObj.detail
          : `Request failed with status ${res.status}`;
    const respCorr = typeof errObj.correlation_id === "string" ? errObj.correlation_id : corrId;
    throw new ApiError(res.status, errCode, errMsg, respCorr);
  }

  return schema ? schema.parse(parsed) : (parsed as T);
}

/** Strict sanitized payload builder — enforces that CONFIRM never sends editable evidence fields. */
export function sanitizeProposalActions(items: ProposalActionItem[]): ProposalActionItem[] {
  return items.map((item) => {
    if (item.action === "CONFIRM") {
      return { proposal_id: item.proposal_id, action: "CONFIRM" };
    }
    if (item.action === "REJECT") {
      return item.reason ? { proposal_id: item.proposal_id, action: "REJECT", reason: item.reason } : { proposal_id: item.proposal_id, action: "REJECT" };
    }
    return {
      action: "CORRECT",
      ...(item.proposal_id ? { proposal_id: item.proposal_id } : {}),
      ...(item.evidence_id ? { evidence_id: item.evidence_id } : {}),
      presence_status: item.presence_status,
      ...(item.value !== undefined ? { value: item.value } : {}),
      ...(item.reason ? { reason: item.reason } : {}),
    };
  });
}

export const sympakinApi = {
  healthLive: () => requestJson<{ status: string }>("/health/live"),
  healthReady: () => requestJson("/health/ready", { schema: HealthReadyResponseSchema }),
  systemVersion: () =>
    requestJson<{ backend_version: string; dataset_snapshot_version: string; model_version: string; calibration_version: string }>(
      "/api/v1/system/version",
    ),
  systemHardwareProfile: () => requestJson<Record<string, unknown>>("/api/v1/system/hardware-profile"),
  systemAbout: () => requestJson<Record<string, unknown>>("/api/v1/system/about"),
  systemDiagnostics: () => requestJson<Record<string, unknown>>("/api/v1/system/diagnostics"),
  nlpStatus: () => requestJson<Record<string, unknown>>("/api/v1/nlp/status"),
  reasoningStatus: () => requestJson("/api/v1/reasoning/status", { schema: ReasoningStatusResponseSchema }),
  reasoningCapabilities: () => requestJson<Record<string, unknown>>("/api/v1/reasoning/capabilities"),
  conversationStatus: () => requestJson<Record<string, unknown>>("/api/v1/conversation/status"),

  startConversation: (body: {
    age?: number | null;
    sex?: "M" | "F" | "OTHER" | "UNKNOWN" | null;
    initial_message?: string | null;
    max_questions?: number;
    include_kg_context?: boolean;
    research_mode?: ResearchMode;
    license_profile?: "unrestricted" | "research_only";
  }) =>
    requestJson("/api/v1/conversation/start", {
      method: "POST",
      body: JSON.stringify(body),
      schema: ConversationTurnResponseSchema,
    }),

  sendConversationMessage: (
    sessionId: string,
    sessionToken: string,
    body: {
      message: string;
      expected_revision?: number;
      idempotency_key?: string;
      proposal_actions?: ProposalActionItem[];
    },
  ) =>
    requestJson(`/api/v1/conversation/${encodeURIComponent(sessionId)}/message`, {
      method: "POST",
      sessionToken,
      body: JSON.stringify({
        ...body,
        ...(body.proposal_actions ? { proposal_actions: sanitizeProposalActions(body.proposal_actions) } : {}),
      }),
      schema: ConversationTurnResponseSchema,
    }),

  getConversationState: (sessionId: string, sessionToken: string) =>
    requestJson(`/api/v1/conversation/${encodeURIComponent(sessionId)}/state`, {
      sessionToken,
      schema: ConversationStateResponseSchema,
    }),

  getConversationSummary: (sessionId: string, sessionToken: string) =>
    requestJson(`/api/v1/conversation/${encodeURIComponent(sessionId)}/summary`, {
      sessionToken,
      schema: ConversationSummaryResponseSchema,
    }),

  getConversationHistory: (sessionId: string, sessionToken: string) =>
    requestJson<{
      session_id: string;
      revision: number;
      turn_number: number;
      dialogue_state: string;
      recent_turns: Array<Record<string, unknown>>;
      state_history: Array<Record<string, unknown>>;
    }>(`/api/v1/conversation/${encodeURIComponent(sessionId)}/history`, { sessionToken }),

  pauseConversation: (sessionId: string, sessionToken: string, expectedRevision?: number, idempotencyKey?: string) =>
    requestJson(`/api/v1/conversation/${encodeURIComponent(sessionId)}/pause`, {
      method: "POST",
      sessionToken,
      body: JSON.stringify({ expected_revision: expectedRevision, idempotency_key: idempotencyKey }),
      schema: ConversationTurnResponseSchema,
    }),

  resumeConversation: (sessionId: string, sessionToken: string, expectedRevision?: number, idempotencyKey?: string) =>
    requestJson(`/api/v1/conversation/${encodeURIComponent(sessionId)}/resume`, {
      method: "POST",
      sessionToken,
      body: JSON.stringify({ expected_revision: expectedRevision, idempotency_key: idempotencyKey }),
      schema: ConversationTurnResponseSchema,
    }),

  finishConversation: (sessionId: string, sessionToken: string, expectedRevision?: number, idempotencyKey?: string) =>
    requestJson(`/api/v1/conversation/${encodeURIComponent(sessionId)}/finish`, {
      method: "POST",
      sessionToken,
      body: JSON.stringify({ expected_revision: expectedRevision, idempotency_key: idempotencyKey }),
      schema: ConversationTurnResponseSchema,
    }),

  deleteConversation: (sessionId: string, sessionToken: string) =>
    requestJson<{ status: string }>(`/api/v1/conversation/${encodeURIComponent(sessionId)}`, {
      method: "DELETE",
      sessionToken,
    }),

  confirmEvidenceBatch: (
    sessionId: string,
    sessionToken: string,
    body: {
      items?: ProposalActionItem[];
      batch_action?: "PROCESS_ITEMS" | "CONFIRM_ALL" | "REJECT_ALL";
      expected_revision?: number;
      idempotency_key?: string;
    },
  ) =>
    requestJson(`/api/v1/assessment/${encodeURIComponent(sessionId)}/evidence-confirm`, {
      method: "POST",
      sessionToken,
      body: JSON.stringify({
        batch_action: body.batch_action ?? "PROCESS_ITEMS",
        items: body.items ? sanitizeProposalActions(body.items) : [],
        ...(body.expected_revision !== undefined ? { expected_revision: body.expected_revision } : {}),
        ...(body.idempotency_key ? { idempotency_key: body.idempotency_key } : {}),
      }),
      schema: EvidenceConfirmResponseSchema,
    }),

  clarifyObservation: (
    sessionId: string,
    sessionToken: string,
    body: {
      clarification_id: string;
      presence_status?: "PRESENT" | "ABSENT" | "UNKNOWN" | "UNCERTAIN";
      evidence_id?: string | null;
      selected_concept_id?: string | null;
      value?: string | number | null;
      expected_revision?: number;
      idempotency_key?: string;
    },
  ) =>
    requestJson<Record<string, unknown>>(`/api/v1/assessment/${encodeURIComponent(sessionId)}/clarify`, {
      method: "POST",
      sessionToken,
      body: JSON.stringify(body),
    }),

  getProposals: (sessionId: string, sessionToken: string) =>
    requestJson<Record<string, unknown>>(`/api/v1/assessment/${encodeURIComponent(sessionId)}/proposals`, {
      sessionToken,
    }),

  getEvidenceLedger: (sessionId: string, sessionToken: string) =>
    requestJson(`/api/v1/assessment/${encodeURIComponent(sessionId)}/evidence-ledger`, {
      sessionToken,
      schema: EvidenceLedgerResponseSchema,
    }),

  getDifferential: (sessionId: string, sessionToken: string, topK = 5) =>
    requestJson(`/api/v1/assessment/${encodeURIComponent(sessionId)}/differential?top_k=${topK}`, {
      sessionToken,
      schema: DifferentialResponseSchema,
    }),

  getResearchSummary: (sessionId: string, sessionToken: string, topK = 10) =>
    requestJson<Record<string, unknown>>(
      `/api/v1/assessment/${encodeURIComponent(sessionId)}/research-summary?top_k=${topK}`,
      { sessionToken },
    ),

  getEngineExplanations: (sessionId: string, sessionToken: string, topK = 10) =>
    requestJson<Record<string, unknown>>(
      `/api/v1/assessment/${encodeURIComponent(sessionId)}/engine-explanations?top_k=${topK}`,
      { sessionToken },
    ),

  getAnatomyRegions: () =>
    requestJson("/api/v1/anatomy/regions", {
      schema: AnatomyRegionsResponseSchema,
    }),

  observeAnatomy: (
    sessionId: string,
    sessionToken: string,
    body: {
      region_id: string;
      symptom_type: string;
      presence_status?: "PRESENT" | "ABSENT" | "UNCERTAIN";
      laterality?: "LEFT" | "RIGHT" | "BILATERAL" | "CENTRAL" | "NONE";
      surface_orientation?: "ANTERIOR" | "POSTERIOR" | "LATERAL" | "MEDIAL" | "SUPERIOR" | "INFERIOR" | "MIXED" | "INTERNAL";
      severity?: number | null;
      duration?: string | null;
      onset?: string | null;
      frequency?: string | null;
      radiation_region_id?: string | null;
      layer?: "surface" | "skeletal" | "muscular" | "organs";
      selected_structure_id?: string | null;
      notes?: string | null;
      expected_revision?: number;
      idempotency_key?: string;
    },
  ) =>
    requestJson(`/api/v1/anatomy/${encodeURIComponent(sessionId)}/observe`, {
      method: "POST",
      sessionToken,
      body: JSON.stringify(body),
      schema: AnatomyObserveResponseSchema,
    }),

  voiceStatus: () =>
    requestJson("/api/v1/voice/status", {
      schema: VoiceStatusResponseSchema,
    }),

  voiceCapabilities: () =>
    requestJson("/api/v1/voice/capabilities", {
      schema: VoiceCapabilitiesResponseSchema,
    }),

  voiceTranscribeAudio: (
    sessionId: string,
    sessionToken: string,
    body: {
      audio_base64: string;
      content_type?: string;
      language?: string;
      use_medical_prompt?: boolean;
      request_id?: string;
    },
  ) =>
    requestJson("/api/v1/voice/transcribe", {
      method: "POST",
      sessionToken,
      body: JSON.stringify({
        session_id: sessionId,
        audio_base64: body.audio_base64,
        content_type: body.content_type ?? "audio/wav",
        language: body.language ?? "en",
        use_medical_prompt: body.use_medical_prompt ?? true,
        ...(body.request_id ? { request_id: body.request_id } : {}),
      }),
      schema: VoiceTranscribeResponseSchema,
    }),

  voiceSynthesize: (
    sessionId: string,
    sessionToken: string,
    body: {
      text: string;
      engine?: string;
      voice_id?: string;
      speed?: number;
      request_id?: string;
    },
  ) =>
    requestJson("/api/v1/voice/synthesize", {
      method: "POST",
      sessionToken,
      body: JSON.stringify({
        session_id: sessionId,
        text: body.text,
        ...(body.engine ? { engine: body.engine } : {}),
        ...(body.voice_id ? { voice_id: body.voice_id } : {}),
        ...(body.speed !== undefined ? { speed: body.speed } : {}),
        ...(body.request_id ? { request_id: body.request_id } : {}),
      }),
      schema: VoiceSynthesizeResponseSchema,
    }),

  voiceCancel: (sessionId: string, sessionToken: string, requestId?: string) =>
    requestJson<{ cancelled_count: number; request_id: string | null }>("/api/v1/voice/cancel", {
      method: "POST",
      sessionToken,
      body: JSON.stringify({ session_id: sessionId, ...(requestId ? { request_id: requestId } : {}) }),
    }),
};
