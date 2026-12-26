import React, { useState } from "react";
import { CheckCircle2, Edit2, HelpCircle, MinusCircle, XCircle } from "lucide-react";
import { EvidenceLedgerResponse } from "@/schemas/api";

interface ConfirmedObservationsPanelProps {
  ledger: EvidenceLedgerResponse | null | undefined;
  unsupportedObservations?: Array<Record<string, unknown>>;
  rejectedObservations?: Array<Record<string, unknown>>;
  busy?: boolean;
  onStageCorrection?: (evidenceId: string, newStatus: "PRESENT" | "ABSENT" | "UNCERTAIN" | "UNKNOWN") => Promise<void> | void;
}

/**
 * Section 30 Consultation Notes Panel:
 * Distinguishes Confirmed Present, Confirmed Absent, Uncertain, Unknown, Rejected, Unsupported
 * with color AND explicit text badges (never color alone).
 */
export const ConfirmedObservationsPanel: React.FC<ConfirmedObservationsPanelProps> = ({
  ledger,
  unsupportedObservations = [],
  rejectedObservations = [],
  busy = false,
  onStageCorrection,
}) => {
  const [editingEid, setEditingEid] = useState<string | null>(null);
  const [nextState, setNextState] = useState<"PRESENT" | "ABSENT" | "UNCERTAIN" | "UNKNOWN">("ABSENT");

  const entries = ledger?.entries ?? [];
  const confirmed = entries.filter((e) => e.confirmation_status === "CONFIRMED" && e.supersession_status !== "SUPERSEDED");
  const pending = entries.filter((e) => e.confirmation_status !== "CONFIRMED");

  return (
    <section
      aria-label="Consultation notes and confirmed observations"
      data-testid="confirmed-observations-panel"
      className="hospital-card p-4 space-y-3"
    >
      <div className="flex items-center justify-between gap-2">
        <h3 className="text-sm font-bold text-[#173C55]">Medical Consultation Notes</h3>
        <span className="rounded-full bg-[#E8F4FC] px-2.5 py-0.5 text-xs font-semibold text-[#173C55]">
          {confirmed.length} Confirmed
        </span>
      </div>

      {confirmed.length === 0 && pending.length === 0 && unsupportedObservations.length === 0 ? (
        <p className="text-xs text-[#4D6879]">
          No confirmed observations recorded yet. Describe symptoms below and confirm extracted proposals.
        </p>
      ) : (
        <ul className="space-y-2 max-h-64 overflow-y-auto pr-1">
          {confirmed.map((item) => {
            const st = item.evidence_state.toUpperCase();
            const isPresent = st === "PRESENT";
            const isAbsent = st === "ABSENT";
            const eid = item.original_source_concept || item.canonical_concept_id;
            return (
              <li
                key={item.observation_id}
                data-testid={`confirmed-obs-${eid}`}
                className="rounded-xl border border-[#D9E7EF] bg-[#FFFFFF] p-2.5 text-xs"
              >
                <div className="flex items-start justify-between gap-2">
                  <div className="flex items-start gap-2">
                    {isPresent ? (
                      <CheckCircle2 className="mt-0.5 h-4 w-4 text-[#276E57] shrink-0" aria-hidden="true" />
                    ) : isAbsent ? (
                      <MinusCircle className="mt-0.5 h-4 w-4 text-[#4D6879] shrink-0" aria-hidden="true" />
                    ) : (
                      <HelpCircle className="mt-0.5 h-4 w-4 text-[#8F651C] shrink-0" aria-hidden="true" />
                    )}
                    <div>
                      <div className="font-semibold text-[#173C55]">
                        {item.original_text_span || eid}
                      </div>
                      <div className="mt-0.5 flex flex-wrap items-center gap-1.5">
                        <span
                          className={`rounded px-1.5 py-0.5 text-[10px] font-bold ${
                            isPresent
                              ? "bg-[#ECF7F3] text-[#276E57]"
                              : isAbsent
                                ? "bg-slate-100 text-slate-700"
                                : "bg-[#FDF7EC] text-[#8F651C]"
                          }`}
                        >
                          {st}
                        </span>
                        {item.anatomical_location && (
                          <span className="text-[11px] text-[#4D6879]">Region: {item.anatomical_location}</span>
                        )}
                        {typeof (item as Record<string, unknown>).laterality === "string" && (
                          <span className="rounded bg-[#F5FAFE] border border-[#D9E7EF] px-1.5 py-0.5 text-[10px] font-semibold text-[#173C55]">
                            {String((item as Record<string, unknown>).laterality)}
                          </span>
                        )}
                        {typeof (item as Record<string, unknown>).severity === "string" && (
                          <span className="rounded bg-[#FDF7EC] border border-[#F5D08A] px-1.5 py-0.5 text-[10px] font-semibold text-[#8F651C]">
                            Severity {String((item as Record<string, unknown>).severity)}/10
                          </span>
                        )}
                        <span
                          className={`rounded px-1.5 py-0.5 text-[10px] font-medium ${
                            item.provenance === "body_map"
                              ? "bg-[#E8F4FC] text-[#2384B8]"
                              : "bg-slate-50 text-slate-600 border border-slate-200"
                          }`}
                        >
                          {item.provenance === "body_map" ? "Body Map" : "Structured / NL"}
                        </span>
                      </div>
                    </div>
                  </div>
                  {onStageCorrection && (
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => {
                        setEditingEid(editingEid === eid ? null : eid);
                        setNextState(isPresent ? "ABSENT" : "PRESENT");
                      }}
                      className="inline-flex items-center gap-1 rounded-lg px-2 py-1 text-[11px] font-medium text-[#2384B8] hover:bg-[#E8F4FC]"
                    >
                      <Edit2 className="h-3 w-3" />
                      <span>Correct</span>
                    </button>
                  )}
                </div>

                {editingEid === eid && onStageCorrection && (
                  <div className="mt-2 flex flex-wrap items-center gap-2 border-t border-[#D9E7EF] pt-2">
                    <select
                      aria-label={`Correction polarity for ${eid}`}
                      value={nextState}
                      onChange={(e) => setNextState(e.target.value as typeof nextState)}
                      className="rounded border border-[#D9E7EF] bg-[#F5FAFE] px-2 py-1 text-xs"
                    >
                      <option value="PRESENT">PRESENT</option>
                      <option value="ABSENT">ABSENT</option>
                      <option value="UNCERTAIN">UNCERTAIN</option>
                      <option value="UNKNOWN">UNKNOWN</option>
                    </select>
                    <button
                      type="button"
                      disabled={busy}
                      onClick={async () => {
                        await onStageCorrection(eid, nextState);
                        setEditingEid(null);
                      }}
                      className="rounded bg-[#2384B8] px-2.5 py-1 text-[11px] font-semibold text-white hover:bg-[#1B6E9B]"
                    >
                      Stage Correction
                    </button>
                  </div>
                )}
              </li>
            );
          })}
        </ul>
      )}

      {unsupportedObservations.length > 0 && (
        <div className="rounded-xl border border-[#F5D08A] bg-[#FDF7EC] p-2.5 text-xs text-[#8F651C]">
          <div className="font-semibold">Unsupported Phrases Recorded Outside Model Scope ({unsupportedObservations.length})</div>
          <div className="mt-1 text-[11px]">
            {unsupportedObservations
              .map((u) =>
                u.display_name
                  ? `${String(u.display_name)} (${String(u.symptom_type ?? "note")})`
                  : String(u.mention_text ?? u.surface_text ?? "unmapped symptom"),
              )
              .join(", ")}
          </div>
        </div>
      )}

      {rejectedObservations.length > 0 && (
        <div className="flex items-center gap-1.5 text-[11px] text-[#4D6879]">
          <XCircle className="h-3.5 w-3.5" aria-hidden="true" />
          <span>{rejectedObservations.length} rejected or superseded proposal(s) excluded from reasoning.</span>
        </div>
      )}
    </section>
  );
};
