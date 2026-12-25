import React from "react";
import { Database, Lock, ShieldCheck, Trash2 } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { useConsultationController } from "@/hooks/useConsultationController";

export const PrivacyPage: React.FC = () => {
  const { sessionId, deleteAndExit } = useConsultationController();

  return (
    <AppShell>
      <div className="space-y-4">
        <section className="hospital-card p-6 space-y-4" data-testid="privacy-page">
          <div className="flex items-center gap-3">
            <div className="rounded-xl bg-[#E8F4FC] p-2.5 text-[#2384B8]">
              <Lock className="h-5 w-5" />
            </div>
            <div>
              <h1 className="text-xl font-bold text-[#173C55]">Local Privacy &amp; Offline Architecture</h1>
              <p className="text-xs text-[#4D6879]">How SympAkin handles symptom data strictly on your local workstation.</p>
            </div>
          </div>

          <div className="grid grid-cols-1 gap-4 md:grid-cols-2 text-xs">
            <div className="rounded-xl border border-[#D9E7EF] bg-[#F5FAFE] p-4 space-y-1.5">
              <div className="flex items-center gap-1.5 font-bold text-[#173C55]">
                <ShieldCheck className="h-4 w-4 text-[#276E57]" />
                <span>Zero External AI APIs &amp; Telemetry</span>
              </div>
              <p className="text-[#203B4C] leading-relaxed">
                Natural-language understanding, local transformer inference, Bayesian reasoning, and adaptive question
                selection execute offline on loopback (`127.0.0.1`). No patient text or audio is uploaded externally.
              </p>
            </div>

            <div className="rounded-xl border border-[#D9E7EF] bg-[#F5FAFE] p-4 space-y-1.5">
              <div className="flex items-center gap-1.5 font-bold text-[#173C55]">
                <Database className="h-4 w-4 text-[#2384B8]" />
                <span>Browser &amp; SQLite Session Handling</span>
              </div>
              <p className="text-[#203B4C] leading-relaxed">
                Raw symptom text and session tokens are held strictly in browser memory (never persisted to `localStorage`).
                Active sessions live inside the local SQLite database on the backend until explicitly deleted or expired by TTL.
              </p>
            </div>
          </div>

          <div className="rounded-xl border border-[#D9E7EF] bg-white p-4 flex flex-wrap items-center justify-between gap-3">
            <div className="text-xs text-[#203B4C]">
              {sessionId
                ? `Active session (${sessionId}) can be purged from local SQLite storage right now.`
                : "No active session is currently held in memory."}
            </div>
            {sessionId && (
              <button
                type="button"
                onClick={deleteAndExit}
                className="inline-flex items-center gap-1.5 rounded-xl bg-[#B42318] px-4 py-2 text-xs font-semibold text-white hover:bg-[#912018]"
              >
                <Trash2 className="h-3.5 w-3.5" /> Delete Active Session Now
              </button>
            )}
          </div>
        </section>
      </div>
    </AppShell>
  );
};
