import React, { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link, useNavigate } from "react-router-dom";
import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  Server,
  ShieldAlert,
} from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { ReceptionPreviewCanvas } from "@/three/scenes/ReceptionPreviewCanvas";
import { sympakinApi } from "@/services/api/client";
import { useConsultationController } from "@/hooks/useConsultationController";
import { useSessionStore } from "@/stores/sessionStore";
import { useVoiceStore } from "@/stores/voiceStore";

export const ReceptionPage: React.FC = () => {
  const { startConsultation, sessionId, requestPending, lastError } = useConsultationController();
  const clearSession = useSessionStore((s) => s.clearSession);
  const navigate = useNavigate();

  const [age, setAge] = useState<string>("");
  const [sex, setSex] = useState<"M" | "F" | "OTHER" | "UNKNOWN">("UNKNOWN");
  const [initialMessage, setInitialMessage] = useState<string>("");

  const healthQuery = useQuery({
    queryKey: ["health-ready"],
    queryFn: () => sympakinApi.healthReady(),
    retry: 1,
    refetchInterval: 15_000,
  });

  const handleStart = async (e: React.FormEvent) => {
    e.preventDefault();
    useVoiceStore.getState().setPreferences({ hasUserGestureConsent: true });
    const parsedAge = age.trim() ? Number(age) : null;
    await startConsultation({
      age: parsedAge !== null && Number.isFinite(parsedAge) ? parsedAge : null,
      sex,
      initialMessage: initialMessage.trim() || null,
    });
  };

  return (
    <AppShell>
      <div className="space-y-4">
        {/* Hero Card: Modern Private Virtual Hospital Reception */}
        <section className="hospital-card overflow-hidden p-5 md:p-7">
          <div className="grid grid-cols-1 items-center gap-6 lg:grid-cols-12">
            <div className="space-y-4 lg:col-span-7">
              <h1 className="reception-title">Consultation reception</h1>
              <p className="max-w-xl text-base leading-relaxed text-[#516575]">
                Describe a synthetic case in your own words. Review each observation with the virtual assistant before it enters your assessment.
              </p>
              <div className="research-notice">
                <ShieldAlert aria-hidden="true" className="mt-0.5 h-5 w-5 shrink-0" />
                <p><strong>For research and education.</strong> For a possible medical emergency, contact your local emergency service.</p>
              </div>
              <form onSubmit={handleStart} className="space-y-3 rounded-xl border border-[#DCE8F0] bg-[#F7FBFF] p-4">
                <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
                  <div>
                    <label htmlFor="rec-age" className="block text-xs font-semibold text-[#183247]">
                      Age (optional, years)
                    </label>
                    <input
                      id="rec-age"
                      type="number"
                      min={0}
                      max={120}
                      value={age}
                      onChange={(e) => setAge(e.target.value)}
                      className="mt-1 w-full rounded-xl border border-[#DCE8F0] bg-white px-3 py-2 text-sm text-[#183247]"
                    />
                  </div>
                  <div>
                    <label htmlFor="rec-sex" className="block text-xs font-semibold text-[#183247]">
                      Biological Sex
                    </label>
                    <select
                      id="rec-sex"
                      value={sex}
                      onChange={(e) => setSex(e.target.value as typeof sex)}
                      className="mt-1 w-full rounded-xl border border-[#DCE8F0] bg-white px-3 py-2 text-sm text-[#183247]"
                    >
                      <option value="F">Female (F)</option>
                      <option value="M">Male (M)</option>
                      <option value="OTHER">Other</option>
                      <option value="UNKNOWN">Prefer not to specify</option>
                    </select>
                  </div>
                  <div className="flex items-end">
                    <div className="w-full rounded-xl border border-[#DCE8F0] bg-white px-3 py-2 text-xs">
                      <span className="text-[#516575]">Local AI: </span>
                      {healthQuery.isLoading ? (
                        <span className="font-semibold text-[#8A5E14]">Starting...</span>
                      ) : healthQuery.data?.status === "ready" ? (
                        <span data-testid="reception-backend-ready" className="inline-flex items-center gap-1 font-semibold text-[#1E6B52]">
                          <CheckCircle2 className="h-3.5 w-3.5" /> Ready
                        </span>
                      ) : (
                        <span data-testid="reception-backend-unavailable" className="inline-flex items-center gap-1 font-semibold text-[#B42318]">
                          <AlertTriangle className="h-3.5 w-3.5" /> Unavailable
                        </span>
                      )}
                    </div>
                  </div>
                </div>

                <div>
                  <label htmlFor="rec-complaint" className="block text-xs font-semibold text-[#183247]">
                    Starting complaint (optional)
                  </label>
                  <input
                    id="rec-complaint"
                    type="text"
                    maxLength={500}
                    placeholder="e.g., I have a persistent cough and mild fever since yesterday"
                    value={initialMessage}
                    onChange={(e) => setInitialMessage(e.target.value)}
                    className="mt-1 w-full rounded-xl border border-[#DCE8F0] bg-white px-3 py-2 text-sm text-[#183247] placeholder:text-[#516575]/75"
                  />
                </div>

                {lastError && (
                  <div role="alert" className="rounded-xl border border-[#FECDCA] bg-[#FEF3F2] px-3 py-2 text-xs text-[#912018]">
                    <strong>{lastError.title}:</strong> {lastError.detail}
                  </div>
                )}

                <p id="research-acknowledgment" className="text-xs text-[#516575]">
                  By starting, you agree to use synthetic information for this research session.
                </p>
                <div className="flex flex-wrap items-center gap-3 pt-1">
                  <button
                    type="submit"
                    aria-describedby="research-acknowledgment"
                    disabled={requestPending}
                    data-testid="start-consultation-btn"
                    className="inline-flex items-center gap-2 rounded-xl bg-[#216690] px-5 py-2.5 text-sm font-semibold text-white shadow-xs hover:bg-[#2874A8] disabled:opacity-50"
                  >
                    <span>{requestPending ? "Starting consultation…" : "Agree and start consultation"}</span>
                    <ArrowRight className="h-4 w-4" />
                  </button>

                  {sessionId && (
                    <>
                      <button
                        type="button"
                        onClick={() => navigate(`/consultation/${encodeURIComponent(sessionId)}`)}
                        data-testid="resume-session-btn"
                        className="rounded-xl border border-[#398DC5] bg-white px-4 py-2.5 text-sm font-semibold text-[#183247] hover:bg-[#E1EFF8]"
                      >
                        Resume Active Session
                      </button>
                      <button
                        type="button"
                        onClick={clearSession}
                        className="text-xs font-medium text-[#516575] hover:underline"
                      >
                        Clear View
                      </button>
                    </>
                  )}
                </div>
              </form>
            </div>

            <div className="lg:col-span-5 space-y-3">
              <ReceptionPreviewCanvas />
              <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-[#516575]">
                <Link to="/downloads" className="font-semibold text-[#176188] hover:underline">
                  Download Local Engine
                </Link>
                <Link to="/connect" className="font-semibold text-[#176188] hover:underline">
                  Mode &amp; Pairing
                </Link>
                <Link to="/settings" className="hover:text-[#226087] hover:underline">
                  Accessibility &amp; Graphics
                </Link>
                <Link to="/privacy" className="hover:text-[#226087] hover:underline">
                  Local Data &amp; Privacy
                </Link>
                <Link to="/system" className="inline-flex items-center gap-1 hover:text-[#226087] hover:underline">
                  <Server className="h-3 w-3" /> System Status
                </Link>
              </div>
            </div>
          </div>
        </section>
      </div>
    </AppShell>
  );
};
