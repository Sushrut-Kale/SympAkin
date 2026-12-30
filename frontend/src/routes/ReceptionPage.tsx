import React, { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link, useNavigate } from "react-router-dom";
import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  ClipboardCheck,
  Lock,
  MessageSquare,
  Server,
  ShieldAlert,
  Stethoscope,
  UserCheck,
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

  const [age, setAge] = useState<string>("36");
  const [sex, setSex] = useState<"M" | "F" | "OTHER" | "UNKNOWN">("F");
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
              <div className="inline-flex items-center gap-2 rounded-full border border-[#DCE8F0] bg-[#E1EFF8] px-3 py-1 text-xs font-semibold text-[#183247]">
                <Stethoscope className="h-3.5 w-3.5 text-[#398DC5]" />
                <span>Private Virtual Hospital Reception</span>
              </div>

              <h1 className="text-2xl font-bold tracking-tight text-[#183247] md:text-[1.75rem]">
                Welcome to SympAkin Adaptive Medical Research Consultation
              </h1>

              <p className="text-sm leading-relaxed text-[#516575]">
                Enter a calm, private consultation suite. SympAkin pairs a rigged 3D digital research assistant,
                interactive patient anatomy mapping, and an offline Bayesian &amp; medical NLP reasoning backend
                operating 100% locally on this computer.
              </p>

              {/* Guided 4-Step Experience Overview */}
              <div className="grid grid-cols-2 gap-2 sm:grid-cols-4 text-[11px]">
                <div className="rounded-xl border border-[#DCE8F0] bg-[#F7FBFF] p-2.5">
                  <MessageSquare className="h-3.5 w-3.5 text-[#398DC5] mb-1" />
                  <div className="font-semibold text-[#183247]">1. Describe</div>
                  <div className="text-[#516575]">Share symptoms naturally</div>
                </div>
                <div className="rounded-xl border border-[#DCE8F0] bg-[#F7FBFF] p-2.5">
                  <ClipboardCheck className="h-3.5 w-3.5 text-[#1E6B52] mb-1" />
                  <div className="font-semibold text-[#183247]">2. Confirm</div>
                  <div className="text-[#516575]">Approve every observation</div>
                </div>
                <div className="rounded-xl border border-[#DCE8F0] bg-[#F7FBFF] p-2.5">
                  <UserCheck className="h-3.5 w-3.5 text-[#1D7874] mb-1" />
                  <div className="font-semibold text-[#183247]">3. Localize</div>
                  <div className="text-[#516575]">Inspect 3D body regions</div>
                </div>
                <div className="rounded-xl border border-[#DCE8F0] bg-[#F7FBFF] p-2.5">
                  <Stethoscope className="h-3.5 w-3.5 text-[#398DC5] mb-1" />
                  <div className="font-semibold text-[#183247]">4. Review</div>
                  <div className="text-[#516575]">Structured research summary</div>
                </div>
              </div>

              {/* Mandatory AI Research & Emergency Disclosure */}
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <div className="rounded-xl border border-[#DCE8F0] bg-[#F7FBFF] p-3 text-xs text-[#183247]">
                  <div className="flex items-center gap-1.5 font-semibold">
                    <Lock className="h-3.5 w-3.5 text-[#398DC5]" />
                    <span>100% Local &amp; Private Execution</span>
                  </div>
                  <p className="mt-1 text-[#516575]">
                    No cloud LLM APIs, no patient uploads, no registration, and no remote tracking.
                  </p>
                </div>
                <div className="rounded-xl border border-[#FECDCA] bg-[#FEF3F2] p-3 text-xs text-[#7A271A]">
                  <div className="flex items-center gap-1.5 font-semibold text-[#912018]">
                    <ShieldAlert className="h-3.5 w-3.5 text-[#B42318]" />
                    <span>Research Prototype Only</span>
                  </div>
                  <p className="mt-1">
                    Not a licensed clinician or diagnostic device. Seek urgent medical care for emergencies.
                  </p>
                </div>
              </div>

              {/* Direct Consultation Start Form (zero registration required) */}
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
                    Optional Starting Complaint (or enter directly into the consultation room)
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

                <div className="flex flex-wrap items-center gap-3 pt-1">
                  <button
                    type="submit"
                    disabled={requestPending}
                    data-testid="start-consultation-btn"
                    className="inline-flex items-center gap-2 rounded-xl bg-[#398DC5] px-5 py-2.5 text-sm font-semibold text-white shadow-xs hover:bg-[#2874A8] disabled:opacity-50"
                  >
                    <span>{requestPending ? "Entering Consultation Room..." : "Start Consultation"}</span>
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
                <Link to="/settings" className="hover:text-[#398DC5] hover:underline">
                  Accessibility &amp; Graphics
                </Link>
                <Link to="/privacy" className="hover:text-[#398DC5] hover:underline">
                  Local Data &amp; Privacy
                </Link>
                <Link to="/system" className="inline-flex items-center gap-1 hover:text-[#398DC5] hover:underline">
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
