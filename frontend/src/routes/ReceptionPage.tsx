import React, { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link, useNavigate } from "react-router-dom";
import { AlertTriangle, ArrowRight, CheckCircle2, Lock, Server, ShieldAlert, Stethoscope } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { ReceptionPreviewCanvas } from "@/three/scenes/ReceptionPreviewCanvas";
import { sympakinApi } from "@/services/api/client";
import { useConsultationController } from "@/hooks/useConsultationController";
import { useSessionStore } from "@/stores/sessionStore";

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
    const parsedAge = age.trim() ? Number(age) : null;
    await startConsultation({
      age: parsedAge !== null && Number.isFinite(parsedAge) ? parsedAge : null,
      sex,
      initialMessage: initialMessage.trim() || null,
    });
  };

  return (
    <AppShell>
      <div className="space-y-5">
        {/* Hero Card: Modern Private Virtual Hospital Reception */}
        <section className="hospital-card overflow-hidden p-5 md:p-7">
          <div className="grid grid-cols-1 items-center gap-6 lg:grid-cols-12">
            <div className="space-y-4 lg:col-span-7">
              <div className="inline-flex items-center gap-2 rounded-full border border-[#D9E7EF] bg-[#E8F4FC] px-3 py-1 text-xs font-semibold text-[#173C55]">
                <Stethoscope className="h-3.5 w-3.5 text-[#2384B8]" />
                <span>Virtual Hospital Consultation Reception</span>
              </div>

              <h1 className="text-2xl font-bold tracking-tight text-[#173C55] md:text-3xl">
                Welcome to SympAkin Adaptive Medical Research Consultation
              </h1>

              <p className="text-sm leading-relaxed text-[#203B4C]">
                Step into a private local research consultation room. Our interactive AI research assistant guides you
                through structured symptom description, explicit evidence confirmation, and adaptive follow-up questioning
                running 100% locally on this workstation.
              </p>

              {/* Mandatory AI Research & Emergency Disclosure */}
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <div className="rounded-xl border border-[#D9E7EF] bg-[#F5FAFE] p-3 text-xs text-[#203B4C]">
                  <div className="flex items-center gap-1.5 font-semibold text-[#173C55]">
                    <Lock className="h-3.5 w-3.5 text-[#2384B8]" />
                    <span>100% Local &amp; Offline Processing</span>
                  </div>
                  <p className="mt-1 text-[#4D6879]">
                    No cloud LLM APIs, no external transmission of symptoms, and zero remote patient telemetry.
                  </p>
                </div>
                <div className="rounded-xl border border-[#FECDCA] bg-[#FEF3F2] p-3 text-xs text-[#7A271A]">
                  <div className="flex items-center gap-1.5 font-semibold text-[#912018]">
                    <ShieldAlert className="h-3.5 w-3.5 text-[#B42318]" />
                    <span>Not for Emergencies or Clinical Care</span>
                  </div>
                  <p className="mt-1">
                    AI research prototype only — not a licensed physician or clinically validated diagnosis tool.
                  </p>
                </div>
              </div>

              {/* Direct Consultation Start Form */}
              <form onSubmit={handleStart} className="space-y-3 rounded-2xl border border-[#D9E7EF] bg-[#F5FAFE] p-4">
                <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
                  <div>
                    <label htmlFor="rec-age" className="block text-xs font-semibold text-[#173C55]">
                      Age (optional, years)
                    </label>
                    <input
                      id="rec-age"
                      type="number"
                      min={0}
                      max={120}
                      value={age}
                      onChange={(e) => setAge(e.target.value)}
                      className="mt-1 w-full rounded-xl border border-[#D9E7EF] bg-white px-3 py-2 text-sm text-[#173C55]"
                    />
                  </div>
                  <div>
                    <label htmlFor="rec-sex" className="block text-xs font-semibold text-[#173C55]">
                      Biological Sex
                    </label>
                    <select
                      id="rec-sex"
                      value={sex}
                      onChange={(e) => setSex(e.target.value as typeof sex)}
                      className="mt-1 w-full rounded-xl border border-[#D9E7EF] bg-white px-3 py-2 text-sm text-[#173C55]"
                    >
                      <option value="F">Female (F)</option>
                      <option value="M">Male (M)</option>
                      <option value="OTHER">Other</option>
                      <option value="UNKNOWN">Prefer not to specify</option>
                    </select>
                  </div>
                  <div className="flex items-end">
                    <div className="w-full rounded-xl border border-[#D9E7EF] bg-white px-3 py-2 text-xs">
                      <span className="text-[#4D6879]">Local Backend: </span>
                      {healthQuery.isLoading ? (
                        <span className="font-semibold text-[#8F651C]">Checking...</span>
                      ) : healthQuery.data?.status === "ready" ? (
                        <span data-testid="reception-backend-ready" className="inline-flex items-center gap-1 font-semibold text-[#276E57]">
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
                  <label htmlFor="rec-complaint" className="block text-xs font-semibold text-[#173C55]">
                    Optional Starting Complaint (or enter inside consultation room)
                  </label>
                  <input
                    id="rec-complaint"
                    type="text"
                    maxLength={500}
                    placeholder="e.g., I have a persistent cough and mild fever since yesterday"
                    value={initialMessage}
                    onChange={(e) => setInitialMessage(e.target.value)}
                    className="mt-1 w-full rounded-xl border border-[#D9E7EF] bg-white px-3 py-2 text-sm text-[#173C55] placeholder:text-[#617B8C]"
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
                    className="inline-flex items-center gap-2 rounded-xl bg-[#2384B8] px-5 py-2.5 text-sm font-semibold text-white shadow-xs hover:bg-[#1B6E9B] disabled:opacity-50"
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
                        className="rounded-xl border border-[#2384B8] bg-white px-4 py-2.5 text-sm font-semibold text-[#173C55] hover:bg-[#E8F4FC]"
                      >
                        Resume Active Session
                      </button>
                      <button
                        type="button"
                        onClick={clearSession}
                        className="text-xs font-medium text-[#4D6879] hover:underline"
                      >
                        Clear Current View
                      </button>
                    </>
                  )}
                </div>
              </form>
            </div>

            <div className="lg:col-span-5 space-y-3">
              <ReceptionPreviewCanvas />
              <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-[#4D6879]">
                <Link to="/settings" className="hover:text-[#2384B8] hover:underline">
                  Accessibility &amp; Graphics Preferences
                </Link>
                <Link to="/privacy" className="hover:text-[#2384B8] hover:underline">
                  Local Data &amp; Privacy Notice
                </Link>
                <Link to="/system" className="inline-flex items-center gap-1 hover:text-[#2384B8] hover:underline">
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
