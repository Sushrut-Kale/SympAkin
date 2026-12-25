import { describe, it, expect, vi } from "vitest";
import { render, screen, fireEvent } from "@testing-library/react";
import { PendingProposalsPanel } from "@/features/evidence/PendingProposalsPanel";
import { AdaptiveQuestionCard } from "@/features/consultation/AdaptiveQuestionCard";
import { SafetyAlertBanner } from "@/components/SafetyAlertBanner";

describe("Evidence Confirmation, Adaptive Questions & Safety UI", () => {
  it("submits strictly immutable CONFIRM payloads and supports two-step CORRECT staging", () => {
    const onSubmitActions = vi.fn();
    render(
      <PendingProposalsPanel
        proposals={[
          {
            proposal_id: "prop_r1_E_91_1_deadbeef",
            evidence_id: "E_91",
            proposed_assertion: "PRESENT",
            original_span: { text: "fever" },
            status: "AWAITING_CONFIRMATION",
          },
        ]}
        onSubmitActions={onSubmitActions}
        onConfirmAll={vi.fn()}
        onRejectAll={vi.fn()}
      />,
    );

    fireEvent.click(screen.getByTestId("confirm-btn-E_91"));
    expect(onSubmitActions).toHaveBeenCalledWith([{ proposal_id: "prop_r1_E_91_1_deadbeef", action: "CONFIRM" }]);

    fireEvent.click(screen.getByTestId("correct-btn-E_91"));
    fireEvent.click(screen.getByTestId("stage-correction-submit-E_91"));
    expect(onSubmitActions).toHaveBeenLastCalledWith([
      {
        proposal_id: "prop_r1_E_91_1_deadbeef",
        action: "CORRECT",
        presence_status: "ABSENT",
        reason: "user_staged_correction",
      },
    ]);
  });

  it("always offers UNKNOWN and UNCERTAIN choices on adaptive questions", () => {
    const onAnswer = vi.fn();
    render(
      <AdaptiveQuestionCard
        question={{
          evidence_id: "E_201",
          question_text: "Do you have a cough?",
          data_type: "B",
          possible_values: [],
          expected_information_gain_bits: 0.412,
          reason: "EIG differentiation",
        }}
        onAnswerText={onAnswer}
      />,
    );
    fireEvent.click(screen.getByTestId("q-answer-unknown"));
    expect(onAnswer).toHaveBeenCalledWith("I don't know");
    fireEvent.click(screen.getByTestId("q-answer-uncertain"));
    expect(onAnswer).toHaveBeenCalledWith("Not sure");
  });

  it("renders high-priority urgent emergency banner when escalation_required=true", () => {
    render(
      <SafetyAlertBanner
        safety={{
          status: "ESCALATION_REQUIRED",
          escalation_required: true,
          triggered_rules: [{ rule_id: "RF_01", description: "Crushing chest pain", review_status: "REQUIRES_CLINICIAN_REVIEW" }],
          warnings: ["Chest pain with dyspnea detected."],
          ood_detected: false,
          contradictory_evidence: false,
          requires_clinician_review: true,
        }}
      />,
    );
    expect(screen.getByRole("alert")).toHaveTextContent("SAFETY ESCALATION ACTIVE");
    expect(screen.getByRole("alert")).toHaveTextContent("Chest pain with dyspnea detected.");
  });
});
