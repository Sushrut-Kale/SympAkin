import { describe, it, expect } from "vitest";
import { render, screen, fireEvent } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { SettingsPage } from "@/routes/SettingsPage";
import { BodyMapPage } from "@/routes/BodyMapPage";
import { PrivacyPage } from "@/routes/PrivacyPage";
import { ConsultationCanvas } from "@/three/scenes/ConsultationCanvas";
import { usePreferencesStore } from "@/stores/preferencesStore";

function wrap(ui: React.ReactElement) {
  const qc = new QueryClient();
  return render(
    <QueryClientProvider client={qc}>
      <MemoryRouter>{ui}</MemoryRouter>
    </QueryClientProvider>,
  );
}

describe("Accessibility, Quality Modes, Fallback, & Privacy", () => {
  it("switches graphics modes including 2D_FALLBACK and reduced motion", () => {
    wrap(<SettingsPage />);
    fireEvent.click(screen.getByTestId("quality-btn-2D_FALLBACK"));
    expect(usePreferencesStore.getState().qualityMode).toBe("2D_FALLBACK");
    expect(usePreferencesStore.getState().resolvedQualityTier).toBe("2D_FALLBACK");

    fireEvent.click(screen.getByTestId("reduced-motion-toggle"));
    expect(usePreferencesStore.getState().reducedMotion).toBe(true);
  });

  it("renders accessible 2D fallback consultation panel cleanly when WebGL unavailable", () => {
    usePreferencesStore.getState().setQualityMode("2D_FALLBACK");
    render(<ConsultationCanvas doctorState="IDLE" confirmedCount={2} pendingCount={1} />);
    expect(screen.getByTestId("fallback-2d-panel")).toBeInTheDocument();
    expect(screen.getByTestId("doctor-activity-badge")).toHaveAttribute("data-doctor-state", "IDLE");
  });

  it("renders interactive V6.0-B Patient Body Map route cleanly in 2D_FALLBACK mode with layer attributions", () => {
    usePreferencesStore.getState().setQualityMode("2D_FALLBACK");
    wrap(<BodyMapPage />);
    expect(screen.getByTestId("anatomy-2d-fallback")).toBeInTheDocument();
    expect(screen.getByTestId("anatomy-layer-controls")).toHaveTextContent("CC0-1.0");
    expect(screen.getByTestId("anatomy-layer-controls")).toHaveTextContent("CC-BY-SA-2.1-JP");
  });

  it("documents local storage & offline privacy without localStorage patient persistence", () => {
    wrap(<PrivacyPage />);
    expect(screen.getByTestId("privacy-page")).toHaveTextContent("Zero External AI APIs");
  });
});
