import { describe, it, expect, vi, afterEach } from "vitest";
import { ApiError, getApiErrorGuidance, sanitizeProposalActions, sympakinApi } from "@/services/api/client";
import { ProposalActionItem } from "@/schemas/api";

describe("API Client Security, Immutability, & Error Guidance", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("strips extra override fields from CONFIRM payloads strictly", () => {
    const dirtyConfirm = {
      proposal_id: "prop_r1_E_91_1_abc",
      action: "CONFIRM",
      presence_status: "ABSENT",
      evidence_id: "E_55",
      value: "V_101",
    } as unknown as ProposalActionItem;

    const clean = sanitizeProposalActions([dirtyConfirm]);
    expect(clean).toEqual([{ proposal_id: "prop_r1_E_91_1_abc", action: "CONFIRM" }]);
    expect("presence_status" in clean[0]!).toBe(false);
    expect("evidence_id" in clean[0]!).toBe(false);
  });

  it("preserves explicit CORRECT staging fields without bypassing two-step workflow", () => {
    const corr: ProposalActionItem = {
      proposal_id: "prop_r1_E_91_1_abc",
      action: "CORRECT",
      presence_status: "ABSENT",
      reason: "user correction",
    };
    expect(sanitizeProposalActions([corr])).toEqual([corr]);
  });

  it("validates ConversationTurnResponse with Zod and attaches X-Session-Token & X-Correlation-ID", async () => {
    const fakeResp = {
      contract_version: "4.1.0",
      session_id: "sess_1",
      session_token: "tok_1",
      revision: 1,
      turn_id: 1,
      dialogue_state: "AWAITING_EVIDENCE_CONFIRMATION",
      recognized_intents: ["INITIAL_COMPLAINT"],
      assistant_message: "Please confirm extracted observations.",
      speech_friendly_text: "Please confirm.",
      response_type: "EVIDENCE_CONFIRMATION",
      pending_question: null,
      pending_proposals: [
        {
          proposal_id: "prop_r1_E_91_1_1234",
          evidence_id: "E_91",
          proposed_assertion: "PRESENT",
          status: "AWAITING_CONFIRMATION",
        },
      ],
      clarification_request: null,
      confirmed_evidence_count: 0,
      unsupported_observations: [],
      safety_status: {
        status: "SAFE",
        escalation_required: false,
        triggered_rules: [],
        warnings: [],
        ood_detected: false,
        contradictory_evidence: false,
        requires_clinician_review: true,
      },
      assessment_status: "QUESTION_PENDING",
      allowed_actions: ["CONFIRM", "REJECT"],
      requires_confirmation: true,
      degraded_mode: false,
      model_versions: {},
      differential_summary: [],
      research_disclaimer: "Research prototype only.",
      presentation_metadata: {},
      idempotent_replay: false,
    };

    const fetchMock = vi.fn().mockResolvedValue(
      new Response(JSON.stringify(fakeResp), { status: 200, headers: { "Content-Type": "application/json" } }),
    );
    vi.stubGlobal("fetch", fetchMock);

    const out = await sympakinApi.sendConversationMessage("sess_1", "tok_1", {
      message: "fever",
      expected_revision: 1,
    });
    expect(out.session_id).toBe("sess_1");
    const callHeaders = fetchMock.mock.calls[0]?.[1]?.headers as Headers;
    expect(callHeaders.get("X-Session-Token")).toBe("tok_1");
    expect(callHeaders.get("X-Correlation-ID")).toBeTruthy();
  });

  it("maps HTTP 409, 413, 422, 429, and 503 into safe user recovery guidance", () => {
    for (const [code, expSub] of [
      [409, "updated elsewhere"],
      [413, "size limit"],
      [422, "Invalid or stale"],
      [429, "Too many local requests"],
      [503, "safety subsystem unavailable"],
    ] as const) {
      const g = getApiErrorGuidance(new ApiError(code, `ERR_${code}`, "backend msg"));
      expect(g.title.toLowerCase()).toContain(expSub.toLowerCase());
    }
  });
});
