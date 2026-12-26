import React from "react";
import { useQuery } from "@tanstack/react-query";
import { Link, useParams } from "react-router-dom";
import { ArrowLeft, AlertTriangle, CheckCircle2, Info, Trash2 } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { SafetyAlertBanner } from "@/components/SafetyAlertBanner";
import { sympakinApi } from "@/services/api/client";
import { useConsultationController } from "@/hooks/useConsultationController";
import { useAnatomyStore } from "@/stores/anatomyStore";
import { useSessionStore } from "@/stores/sessionStore";

export const AssessmentSummaryPage: React.FC = () => {
  const { sessionId: paramId } = useParams();
  const { sessionId, sessionToken, latestTurn, ledger, deleteAndExit } = useConsultationController();
  const spatialObservations = useAnatomyStore((s) => s.spatialObservations);
  const researchMode = useSessionStore((s) => s.researchMode);
  const activeId = paramId || sessionId;

  const summaryQuery = useQuery({
    queryKey: ["conversation-summary", activeId],
    queryFn: () => sympakinApi.getConversationSummary(activeId!, sessionToken!),
    enabled: Boolean(activeId && sessionToken),
  });

  const diffQuery = useQuery({
    queryKey: ["assessment-differential", activeId],
    queryFn: () => sympakinApi.getDifferential(activeId!, sessionToken!, 5),
    enabled: Boolean(activeId && sessionToken && (latestTurn?.confirmed_evidence_count ?? 0) > 0),
  });

  if (!activeId || !sessionToken) {
    return (
      <AppShell>
        <div className="hospital-card p-6 space-y-3">
          <h1 className="text-xl font-bold text-[#173C55]">Research Assessment Summary Unavailable</h1>
          <p className="text-sm text-[#4D6879]">
            No active session token is present in memory (sessions are not persisted across full browser reloads for privacy).
          </p>
          <Link to="/" className="inline-flex items-center gap-1.5 text-sm font-semibold text-[#2384B8] hover:underline">
            <ArrowLeft className="h-4 w-4" /> Return to Reception
          </Link>
        </div>
      </AppShell>
    );
  }

  const summary = summaryQuery.data;
  const safety = summary?.safety_status ?? latestTurn?.safety_status;

  return (
    <AppShell onEndSession={deleteAndExit}>
      <div className="space-y-4">
        {safety && <SafetyAlertBanner safety={safety} />}

        <section className="hospital-card p-5 space-y-4" data-testid="research-summary-card">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <span className="text-xs font-semibold uppercase tracking-wide text-[#2384B8]">
                Research Prototype Assessment Summary · Mode {researchMode}
              </span>
              <h1 className="mt-1 text-2xl font-bold text-[#173C55]">Structured Consultation Summary</h1>
              <p className="mt-1 text-xs text-[#4D6879]">
                Reported initial context: <strong className="text-[#173C55]">{summary?.initial_complaint ?? "Recorded session"}</strong> · State:{" "}
                <strong className="text-[#173C55]">{summary?.assessment_completeness ?? latestTurn?.assessment_status}</strong>
              </p>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <Link
                to={`/consultation/${encodeURIComponent(activeId)}`}
                className="inline-flex items-center gap-1.5 rounded-xl border border-[#D9E7EF] bg-white px-3.5 py-2 text-xs font-semibold text-[#173C55] hover:bg-[#F5FAFE]"
              >
                <ArrowLeft className="h-3.5 w-3.5" /> Return to Room
              </Link>
              <button
                type="button"
                data-testid="delete-session-btn"
                onClick={deleteAndExit}
                className="inline-flex items-center gap-1.5 rounded-xl bg-[#B42318] px-3.5 py-2 text-xs font-semibold text-white hover:bg-[#912018]"
              >
                <Trash2 className="h-3.5 w-3.5" /> Delete Local Session
              </button>
            </div>
          </div>

          <div className="rounded-xl border border-[#D9E7EF] bg-[#E8F4FC]/70 p-3 text-xs text-[#173C55] flex items-start gap-2">
            <Info className="mt-0.5 h-4 w-4 text-[#2384B8] shrink-0" />
            <div>
              <strong>Research-Only Disclosure:</strong> Scores below reflect isolated synthetic benchmark priors (`LEGACY_BAYESIAN` on DDXPlus) and are{" "}
              <strong>NOT</strong> clinical diagnostic probabilities or personal medical risk estimates. Incompatible engine score types are never combined.
            </div>
          </div>

          {/* Evidence Overview */}
          <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
            <div className="rounded-xl border border-[#B7DFCE] bg-[#ECF7F3]/50 p-3.5">
              <h2 className="text-xs font-bold uppercase text-[#276E57] flex items-center gap-1.5">
                <CheckCircle2 className="h-4 w-4" /> Confirmed Present ({summary?.confirmed_present_symptoms.length ?? 0})
              </h2>
              <ul className="mt-2 space-y-1 text-xs text-[#203B4C]">
                {(summary?.confirmed_present_symptoms ?? []).map((x) => (
                  <li key={x.evidence_id}>• {x.question_en}</li>
                ))}
                {(summary?.confirmed_present_symptoms.length ?? 0) === 0 && <li className="text-[#4D6879]">None confirmed</li>}
              </ul>
            </div>

            <div className="rounded-xl border border-[#D9E7EF] bg-[#F5FAFE] p-3.5">
              <h2 className="text-xs font-bold uppercase text-[#173C55]">
                Confirmed Absent ({summary?.confirmed_absent_symptoms.length ?? 0})
              </h2>
              <ul className="mt-2 space-y-1 text-xs text-[#203B4C]">
                {(summary?.confirmed_absent_symptoms ?? []).map((x) => (
                  <li key={x.evidence_id}>• {x.question_en}</li>
                ))}
                {(summary?.confirmed_absent_symptoms.length ?? 0) === 0 && <li className="text-[#4D6879]">None recorded</li>}
              </ul>
            </div>

            <div className="rounded-xl border border-[#F5D08A] bg-[#FDF7EC]/60 p-3.5">
              <h2 className="text-xs font-bold uppercase text-[#8F651C] flex items-center gap-1.5">
                <AlertTriangle className="h-4 w-4" /> Uncertain &amp; Unsupported
              </h2>
              <ul className="mt-2 space-y-1 text-xs text-[#8F651C]">
                {(summary?.uncertain_observations ?? []).map((x) => (
                  <li key={x.evidence_id}>• [{x.presence_status}] {x.question_en}</li>
                ))}
                {(summary?.unsupported_observations ?? []).map((u, i) => (
                  <li key={`u_${i}`}>• [UNSUPPORTED] {String(u.mention_text ?? u.term ?? "unmapped term")}</li>
                ))}
                {spatialObservations
                  .filter((s) => s.confirmation_status === "UNSUPPORTED")
                  .map((s) => (
                    <li key={s.spatial_observation_id}>
                      • [UNSUPPORTED BODY MAP] {s.display_name} ({s.symptom_type})
                    </li>
                  ))}
                {(summary?.uncertain_observations.length ?? 0) === 0 &&
                  (summary?.unsupported_observations.length ?? 0) === 0 &&
                  spatialObservations.filter((s) => s.confirmation_status === "UNSUPPORTED").length === 0 && (
                    <li>None recorded</li>
                  )}
              </ul>
            </div>
          </div>

          {/* Spatial Body Map Findings Attribution */}
          {(spatialObservations.length > 0 || (ledger?.entries ?? []).some((e) => e.provenance === "body_map")) && (
            <div
              data-testid="summary-body-map-section"
              className="rounded-xl border border-[#BFE0F3] bg-[#F5FAFE] p-3.5 text-xs space-y-2"
            >
              <div className="font-bold text-[#173C55]">Spatial Body Map Observations (Confirmed &amp; Attribution)</div>
              <ul className="space-y-1 text-[#203B4C]">
                {(ledger?.entries ?? [])
                  .filter((e) => e.provenance === "body_map" && e.confirmation_status === "CONFIRMED")
                  .map((e) => (
                    <li key={e.observation_id}>
                      • <strong>{e.original_text_span ?? e.original_source_concept}</strong> [{e.evidence_state}] · Region:{" "}
                      {e.anatomical_location ?? "localized"}
                      {typeof (e as Record<string, unknown>).laterality === "string"
                        ? ` · Laterality: ${String((e as Record<string, unknown>).laterality)}`
                        : ""}
                      {" · Source: Body Map"}
                    </li>
                  ))}
              </ul>
            </div>
          )}

          {/* Research Model Differential Output */}
          {diffQuery.data && (
            <div className="rounded-2xl border border-[#D9E7EF] bg-white p-4 space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h2 className="text-sm font-bold text-[#173C55]">Research Model Candidate Reference (Non-Clinical)</h2>
                <span className="text-xs text-[#4D6879]">
                  Shannon entropy: {diffQuery.data.shannon_entropy_bits.toFixed(3)} bits · Abstained: {String(diffQuery.data.abstained)}
                </span>
              </div>
              <div className="space-y-2">
                {diffQuery.data.candidates.map((c) => (
                  <div
                    key={c.disease_id}
                    className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[#D9E7EF] bg-[#F5FAFE] px-3 py-2 text-xs"
                  >
                    <div>
                      <span className="font-bold text-[#173C55]">#{c.rank} {c.canonical_name}</span>
                      <span className="ml-2 text-[#4D6879]">({c.disease_id})</span>
                    </div>
                    <div className="text-right">
                      <span className="font-mono font-semibold text-[#2384B8]">
                        Score: {c.calibrated_benchmark_score.toFixed(4)}
                      </span>
                      <span className="ml-2 text-[10px] text-[#4D6879]">[{c.score_semantics}]</span>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </section>
      </div>
    </AppShell>
  );
};
