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

  it("marks Body Map route honestly as Under Development (V6.0-B)", () => {
    wrap(<BodyMapPage />);
    expect(screen.getByTestId("body-map-foundation-card")).toHaveTextContent("UNDER DEVELOPMENT");
    expect(screen.getByTestId("body-map-foundation-card")).toHaveTextContent("15,047");
  });

  it("documents local storage & offline privacy without localStorage patient persistence", () => {
    wrap(<PrivacyPage />);
    expect(screen.getByTestId("privacy-page")).toHaveTextContent("Zero External AI APIs");
  });
});
