import { describe, it, expect, vi } from "vitest";
import { render, screen, fireEvent } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { AdaptiveQuestionCard } from "@/features/consultation/AdaptiveQuestionCard";
import { formatEvidenceLabel, formatValueMeaning } from "@/features/consultation/ddxplusLabels";
import { PrivacyPage } from "@/routes/PrivacyPage";
import { ReceptionPage } from "@/routes/ReceptionPage";
import { usePreferencesStore } from "@/stores/preferencesStore";
import { MISSING_SPEECH_ARTICULATION_TARGETS, OFFLINE_VOICE_CONTRACT } from "@/features/voice/contracts";

function wrap(ui: React.ReactElement) {
  const qc = new QueryClient();
  return render(
    <QueryClientProvider client={qc}>
      <MemoryRouter>{ui}</MemoryRouter>
    </QueryClientProvider>,
  );
}

describe("V6.0-C Plain Labels, Question Controls, Provisional Default & Attribution", () => {
  it("resolves DDXPlus evidence codes and V_* tokens to readable English labels", () => {
    expect(formatEvidenceLabel("E_91", "E_91")).toContain("fever");
    expect(formatEvidenceLabel("body_map_notes_correction")).toBe("Updated anatomical symptom localization");
    expect(formatValueMeaning("V_157")).toBe("Red");
    expect(formatValueMeaning("V_101")).toBe("Upper chest");
    expect(formatValueMeaning("V_11")).toBe("None / Not applicable");
  });

  it("renders multi-select options with readable meanings and supports multiple choice submission", () => {
    const onAnswer = vi.fn();
    render(
      <AdaptiveQuestionCard
        question={{
          evidence_id: "E_54",
          question_text: "Characterize your pain:",
          data_type: "M",
          possible_values: ["V_192", "V_181", "V_11"],
          expected_information_gain_bits: 0.35,
          reason: "Differential narrowing",
        }}
        onAnswerText={onAnswer}
      />,
    );
    fireEvent.click(screen.getByRole("button", { name: "Sharp" }));
    fireEvent.click(screen.getByRole("button", { name: "Burning" }));
    fireEvent.click(screen.getByRole("button", { name: /Submit Selected \(2\)/i }));
    expect(onAnswer).toHaveBeenCalledWith("Sharp, Burning");
  });

  it("renders numeric 0-10 severity slider cleanly when possible_values are numeric", () => {
    const onAnswer = vi.fn();
    render(
      <AdaptiveQuestionCard
        question={{
          evidence_id: "E_56",
          question_text: "How intense is the pain?",
          data_type: "C",
          possible_values: [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10],
          expected_information_gain_bits: 0.42,
          reason: "Severity",
        }}
        onAnswerText={onAnswer}
      />,
    );
    expect(screen.getByTestId("adaptive-numeric-scale")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "8" }));
    fireEvent.click(screen.getByRole("button", { name: /Submit Rating \(8\)/i }));
    expect(onAnswer).toHaveBeenCalledWith("8");
  });

  it("uses BALANCED as provisional AUTO quality default and exposes third-party attributions", () => {
    usePreferencesStore.getState().setQualityMode("AUTO");
    expect(usePreferencesStore.getState().resolvedQualityTier).toBe("BALANCED");

    wrap(<PrivacyPage />);
    expect(screen.getByTestId("asset-attribution-card")).toHaveTextContent("CC-BY-SA-2.1-JP");
    expect(screen.getByTestId("asset-attribution-card")).toHaveTextContent("CC0-1.0");
  });

  it("exposes offline voice and missing viseme speech articulation contract without prompting mic", () => {
    expect(OFFLINE_VOICE_CONTRACT.microphoneAutoPromptProhibited).toBe(true);
    expect(MISSING_SPEECH_ARTICULATION_TARGETS.length).toBeGreaterThanOrEqual(9);
    wrap(<ReceptionPage />);
    expect(screen.getByTestId("start-consultation-btn")).toBeInTheDocument();
    expect(screen.getByTestId("reception-fallback-preview")).toBeInTheDocument();
  });
});
