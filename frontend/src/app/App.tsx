import React, { useEffect } from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { ReceptionPage } from "@/routes/ReceptionPage";
import { ConsultationPage } from "@/routes/ConsultationPage";
import { AssessmentSummaryPage } from "@/routes/AssessmentSummaryPage";
import { BodyMapPage } from "@/routes/BodyMapPage";
import { SettingsPage } from "@/routes/SettingsPage";
import { PrivacyPage } from "@/routes/PrivacyPage";
import { SystemStatusPage } from "@/routes/SystemStatusPage";
import { DownloadCentrePage } from "@/routes/DownloadCentrePage";
import { ConnectLocalPage } from "@/routes/ConnectLocalPage";
import { usePreferencesStore } from "@/stores/preferencesStore";

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: 1,
      refetchOnWindowFocus: false,
    },
  },
});

const PreferencesSyncEffect: React.FC = () => {
  const reducedMotion = usePreferencesStore((s) => s.reducedMotion);
  const textScale = usePreferencesStore((s) => s.textScale);
  const highContrast = usePreferencesStore((s) => s.highContrast);

  useEffect(() => {
    const root = document.documentElement;
    root.style.setProperty("--text-scale", String(textScale));
    root.classList.toggle("reduced-motion", reducedMotion);
    root.classList.toggle("high-contrast", highContrast);
  }, [reducedMotion, textScale, highContrast]);

  return null;
};

export const App: React.FC = () => {
  return (
    <QueryClientProvider client={queryClient}>
      <PreferencesSyncEffect />
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<ReceptionPage />} />
          <Route path="/consultation" element={<ConsultationPage />} />
          <Route path="/consultation/:sessionId" element={<ConsultationPage />} />
          <Route path="/assessment/:sessionId" element={<AssessmentSummaryPage />} />
          <Route path="/body-map" element={<BodyMapPage />} />
          <Route path="/downloads" element={<DownloadCentrePage />} />
          <Route path="/connect" element={<ConnectLocalPage />} />
          <Route path="/settings" element={<SettingsPage />} />
          <Route path="/privacy" element={<PrivacyPage />} />
          <Route path="/system" element={<SystemStatusPage />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </QueryClientProvider>
  );
};

export default App;
