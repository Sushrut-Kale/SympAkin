import React, { useState } from "react";
import { ArrowRight, Check, ChevronDown, ChevronUp, Edit3, Info, X } from "lucide-react";
import { EvidenceProposal, ProposalActionItem } from "@/schemas/api";
import { formatEvidenceLabel, formatValueMeaning } from "@/features/consultation/ddxplusLabels";

interface PendingProposalsPanelProps {
  proposals: EvidenceProposal[];
  busy?: boolean;
  onSubmitActions: (items: ProposalActionItem[]) => Promise<void> | void;
  onConfirmAll: () => Promise<void> | void;
  onRejectAll: () => Promise<void> | void;
}

/**
 * Immutable Server-Owned Proposal Confirmation & Two-Step Atomic Correction Cards.
 * - CONFIRM sends strictly { proposal_id, action: "CONFIRM" }
 * - REJECT sends { proposal_id, action: "REJECT" }
 * - CORRECT stages replacement without erasing prior confirmed observation until explicitly CONFIRMED.
 */
export const PendingProposalsPanel: React.FC<PendingProposalsPanelProps> = ({
  proposals,
  busy = false,
  onSubmitActions,
  onConfirmAll,
  onRejectAll,
}) => {
  const [correctingId, setCorrectingId] = useState<string | null>(null);
  const [correctStatus, setCorrectStatus] = useState<"PRESENT" | "ABSENT" | "UNKNOWN" | "UNCERTAIN">("ABSENT");
  const [collapsed, setCollapsed] = useState(false);

  if (!proposals.length) return null;

  const hasStagedCorrection = proposals.some((p) => p.is_correction_proposal);

  return (
    <section
      aria-label="Pending evidence confirmations"
      data-testid="pending-proposals-panel"
      className="hospital-card border-[#65B6DF] bg-[#FFFFFF] p-4 space-y-3"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 className="text-sm font-bold text-[#183247]">
            {hasStagedCorrection ? "Confirm Staged Correction" : "Confirm Extracted Symptom Proposals"}
          </h3>
          <p className="text-xs text-[#516575]">
            Observations stay pending until you explicitly confirm, reject, or stage a correction.
          </p>
        </div>
        <div className="flex items-center gap-1.5">
          <span className="rounded-full bg-[#FDF7EC] px-2.5 py-0.5 text-xs font-semibold text-[#8A5E14] border border-[#F5D08A]">
            {proposals.length} Pending
          </span>
          <button
            type="button"
            onClick={() => setCollapsed((c) => !c)}
            aria-expanded={!collapsed}
            aria-label={collapsed ? "Expand pending proposals" : "Collapse pending proposals"}
            className="rounded-lg p-1 text-[#516575] hover:bg-[#F7FBFF]"
          >
            {collapsed ? <ChevronDown className="h-4 w-4" /> : <ChevronUp className="h-4 w-4" />}
          </button>
        </div>
      </div>

      {!collapsed && (
        <>
          <div className="space-y-2.5">
            {proposals.map((p) => {
              const spanText = formatEvidenceLabel(p.original_span?.text, p.evidence_id);
              const isCorrecting = correctingId === p.proposal_id;
              return (
                <div
                  key={p.proposal_id}
                  data-testid={`proposal-card-${p.evidence_id}`}
                  className="rounded-xl border border-[#DCE8F0] bg-[#F7FBFF] p-3 space-y-2"
                >
                  {p.is_correction_proposal && (
                    <div className="flex items-center gap-1.5 rounded-lg border border-[#65B6DF]/60 bg-[#E1EFF8] px-2.5 py-1.5 text-[11px] font-medium text-[#183247]">
                      <span>Prior confirmed observation remains active</span>
                      <ArrowRight className="h-3 w-3 text-[#398DC5] shrink-0" />
                      <span>
                        Replacement: <strong>{p.proposed_assertion}</strong> (confirm to swap atomically)
                      </span>
                    </div>
                  )}

                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div className="space-y-0.5 min-w-0">
                      <div className="flex flex-wrap items-center gap-1.5">
                        <span className="text-sm font-semibold text-[#183247]">{spanText}</span>
                        <span
                          className={`rounded-full px-2 py-0.5 text-[11px] font-semibold ${
                            p.proposed_assertion === "PRESENT"
                              ? "bg-[#ECF7F3] text-[#1E6B52] border border-[#B7DFCE]"
                              : p.proposed_assertion === "ABSENT"
                                ? "bg-slate-100 text-slate-700 border border-slate-300"
                                : "bg-[#FDF7EC] text-[#8A5E14] border border-[#F5D08A]"
                          }`}
                        >
                          Proposed: {p.proposed_assertion}
                        </span>
                      </div>
                      <div className="flex flex-wrap items-center gap-2 text-[11px] text-[#516575]">
                        <span>Ref: {p.evidence_id}</span>
                        {p.proposed_value != null && (
                          <span>· Attribute: {formatValueMeaning(p.proposed_value)}</span>
                        )}
                        {typeof p.mapping_confidence === "number" && (
                          <span className="inline-flex items-center gap-1">
                            <Info className="h-3 w-3" />
                            Link confidence {Math.round(p.mapping_confidence * 100)}%
                          </span>
                        )}
                      </div>
                    </div>

                    <div className="flex flex-wrap items-center gap-1.5">
                      <button
                        type="button"
                        disabled={busy}
                        data-testid={`confirm-btn-${p.evidence_id}`}
                        onClick={() => onSubmitActions([{ proposal_id: p.proposal_id, action: "CONFIRM" }])}
                        className="inline-flex items-center gap-1 rounded-lg bg-[#1E6B52] px-2.5 py-1.5 text-xs font-semibold text-white hover:bg-[#175440] disabled:opacity-50"
                      >
                        <Check className="h-3.5 w-3.5" />
                        <span>Confirm</span>
                      </button>
                      <button
                        type="button"
                        disabled={busy}
                        data-testid={`reject-btn-${p.evidence_id}`}
                        onClick={() =>
                          onSubmitActions([{ proposal_id: p.proposal_id, action: "REJECT", reason: "user_rejected" }])
                        }
                        className="inline-flex items-center gap-1 rounded-lg border border-[#DCE8F0] bg-white px-2.5 py-1.5 text-xs font-semibold text-[#183247] hover:bg-slate-50 disabled:opacity-50"
                      >
                        <X className="h-3.5 w-3.5 text-[#B42318]" />
                        <span>Reject</span>
                      </button>
                      <button
                        type="button"
                        disabled={busy}
                        data-testid={`correct-btn-${p.evidence_id}`}
                        onClick={() => {
                          setCorrectingId(isCorrecting ? null : p.proposal_id);
                          setCorrectStatus(p.proposed_assertion === "PRESENT" ? "ABSENT" : "PRESENT");
                        }}
                        className="inline-flex items-center gap-1 rounded-lg border border-[#65B6DF] bg-[#E1EFF8] px-2.5 py-1.5 text-xs font-semibold text-[#183247] hover:bg-[#D5ECFA] disabled:opacity-50"
                      >
                        <Edit3 className="h-3.5 w-3.5" />
                        <span>Correct</span>
                      </button>
                    </div>
                  </div>

                  {isCorrecting && (
                    <div className="mt-2 flex flex-wrap items-center gap-2 rounded-lg border border-[#65B6DF] bg-white p-2.5">
                      <label className="text-xs font-medium text-[#183247]" htmlFor={`corr-sel-${p.proposal_id}`}>
                        Stage replacement polarity:
                      </label>
                      <select
                        id={`corr-sel-${p.proposal_id}`}
                        value={correctStatus}
                        onChange={(e) => setCorrectStatus(e.target.value as typeof correctStatus)}
                        className="rounded-lg border border-[#DCE8F0] bg-[#F7FBFF] px-2 py-1 text-xs font-medium text-[#183247]"
                      >
                        <option value="PRESENT">PRESENT</option>
                        <option value="ABSENT">ABSENT</option>
                        <option value="UNCERTAIN">UNCERTAIN</option>
                        <option value="UNKNOWN">UNKNOWN</option>
                      </select>
                      <button
                        type="button"
                        disabled={busy}
                        data-testid={`stage-correction-submit-${p.evidence_id}`}
                        onClick={async () => {
                          await onSubmitActions([
                            {
                              proposal_id: p.proposal_id,
                              action: "CORRECT",
                              presence_status: correctStatus,
                              reason: "user_staged_correction",
                            },
                          ]);
                          setCorrectingId(null);
                        }}
                        className="rounded-lg bg-[#398DC5] px-3 py-1 text-xs font-semibold text-white hover:bg-[#2874A8] disabled:opacity-50"
                      >
                        Stage Replacement Proposal
                      </button>
                      <button
                        type="button"
                        onClick={() => setCorrectingId(null)}
                        className="text-xs text-[#516575] hover:underline"
                      >
                        Cancel
                      </button>
                    </div>
                  )}
                </div>
              );
            })}
          </div>

          {proposals.length > 1 && (
            <div className="flex flex-wrap items-center justify-end gap-2 pt-1 border-t border-[#DCE8F0]">
              <button
                type="button"
                disabled={busy}
                data-testid="reject-all-proposals-btn"
                onClick={onRejectAll}
                className="rounded-xl border border-[#DCE8F0] bg-white px-3 py-1.5 text-xs font-semibold text-[#183247] hover:bg-slate-50 disabled:opacity-50"
              >
                Reject All
              </button>
              <button
                type="button"
                disabled={busy}
                data-testid="confirm-all-proposals-btn"
                onClick={onConfirmAll}
                className="rounded-xl bg-[#398DC5] px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-[#2874A8] disabled:opacity-50"
              >
                Confirm All ({proposals.length})
              </button>
            </div>
          )}
        </>
      )}
    </section>
  );
};
