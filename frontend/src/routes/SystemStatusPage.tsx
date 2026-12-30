import React from "react";
import { useQuery } from "@tanstack/react-query";
import { Cpu, Server, ShieldAlert } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { sympakinApi } from "@/services/api/client";

/** Section 10 / 39: Technical health summary without exposing X-Admin-Key or admin-only endpoints. */
export const SystemStatusPage: React.FC = () => {
  const readyQ = useQuery({ queryKey: ["sys-ready"], queryFn: () => sympakinApi.healthReady() });
  const verQ = useQuery({ queryKey: ["sys-ver"], queryFn: () => sympakinApi.systemVersion() });
  const reasonQ = useQuery({ queryKey: ["sys-reason"], queryFn: () => sympakinApi.reasoningStatus() });
  const nlpQ = useQuery({ queryKey: ["sys-nlp"], queryFn: () => sympakinApi.nlpStatus() });
  const voiceQ = useQuery({ queryKey: ["sys-voice"], queryFn: () => sympakinApi.voiceStatus() });

  return (
    <AppShell>
      <div className="space-y-4">
        <section className="hospital-card p-6 space-y-4" data-testid="system-status-page">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-3">
              <div className="rounded-xl bg-[#E8F4FC] p-2.5 text-[#2384B8]">
                <Server className="h-5 w-5" />
              </div>
              <div>
                <h1 className="text-xl font-bold text-[#173C55]">Restricted Technical Backend Status</h1>
                <p className="text-xs text-[#4D6879]">Public read-only operational readiness (zero administrative credentials embedded).</p>
              </div>
            </div>
            <span className="rounded-full border border-[#D9E7EF] bg-[#F5FAFE] px-3 py-1 text-xs font-semibold text-[#173C55]">
              Offline Loopback Mode
            </span>
          </div>

          <div className="grid grid-cols-1 gap-4 md:grid-cols-2 text-xs">
            <div className="rounded-xl border border-[#D9E7EF] bg-[#F5FAFE] p-4 space-y-1.5">
              <div className="font-bold text-[#173C55] flex items-center gap-1.5">
                <Cpu className="h-4 w-4 text-[#2384B8]" /> Core Assessment &amp; Safety Readiness
              </div>
              <div>Health status: <strong>{readyQ.data?.status ?? (readyQ.isLoading ? "Checking..." : "Unavailable")}</strong></div>
              <div>SQLite WAL integrity: <strong>{String(readyQ.data?.sqlite_integrity_ok ?? "—")}</strong></div>
              <div>Safety subsystem: <strong>{readyQ.data?.safety_subsystem ?? "—"}</strong></div>
              <div>Association readiness: <strong>{readyQ.data?.association_readiness?.state ?? "COLD"}</strong></div>
              <div>Model loaded: <strong>{verQ.data?.model_version ?? "—"}</strong></div>
              <div>Snapshot: <strong>{verQ.data?.dataset_snapshot_version ?? "—"}</strong></div>
            </div>

            <div className="rounded-xl border border-[#D9E7EF] bg-[#F5FAFE] p-4 space-y-1.5">
              <div className="font-bold text-[#173C55] flex items-center gap-1.5">
                <ShieldAlert className="h-4 w-4 text-[#8F651C]" /> Multi-Engine &amp; NLP Status
              </div>
              <div>Default research mode: <strong>{reasonQ.data?.default_research_mode ?? "—"}</strong></div>
              <div>Activation policy: <strong>{reasonQ.data?.activation_policy ?? "—"}</strong></div>
              <div>Registered engines: <strong>{reasonQ.data?.registered_engines_count ?? "—"}</strong></div>
              <div>Offline only: <strong>{String(reasonQ.data?.offline_only ?? true)}</strong></div>
              <div>NLP license profile: <strong>{String(nlpQ.data?.license_profile ?? "—")}</strong></div>
              <div>Voice worker: <strong>{voiceQ.data?.status ?? "Checking..."}</strong> (ASR: {voiceQ.data?.asr_identity?.selected_model_id ?? voiceQ.data?.asr_model ?? "offline"})</div>
              <div>ASR precision / qual: <strong>{voiceQ.data?.asr_identity?.precision ?? "—"}</strong> · <strong>{voiceQ.data?.asr_identity?.qualification_status ?? "—"}</strong></div>
              <div>Marathi Bol TTS Q8: <strong>{String(voiceQ.data?.tts_marathi_quantized_q8 ?? true)}</strong> (threads: {voiceQ.data?.onnx_intra_threads ?? 6})</div>
            </div>
          </div>
        </section>
      </div>
    </AppShell>
  );
};
