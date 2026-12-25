import React, { useState } from "react";
import { Check, Edit3, Info, X } from "lucide-react";
import { EvidenceProposal, ProposalActionItem } from "@/schemas/api";

interface PendingProposalsPanelProps {
  proposals: EvidenceProposal[];
  busy?: boolean;
  onSubmitActions: (items: ProposalActionItem[]) => Promise<void> | void;
  onConfirmAll: () => Promise<void> | void;
  onRejectAll: () => Promise<void> | void;
}

/**
 * Section 29 Immutable Server-Owned Proposal Confirmation Cards:
 * - CONFIRM sends STRICTLY { proposal_id, action: "CONFIRM" }
 * - REJECT sends { proposal_id, action: "REJECT" }
 * - CORRECT stages { proposal_id, action: "CORRECT", presence_status } and requires subsequent CONFIRM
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
          <h3 className="text-sm font-bold text-[#173C55]">
            {hasStagedCorrection ? "Confirm Staged Correction" : "Confirm Extracted Symptom Proposals"}
          </h3>
          <p className="text-xs text-[#4D6879]">
            Symptoms remain unconfirmed until you explicitly confirm, reject, or correct each server proposal.
          </p>
        </div>
        <span className="rounded-full bg-[#FDF7EC] px-2.5 py-0.5 text-xs font-semibold text-[#8F651C] border border-[#F5D08A]">
          {proposals.length} Pending
        </span>
      </div>

      <div className="space-y-2.5">
        {proposals.map((p) => {
          const spanText = p.original_span?.text || p.evidence_id;
          const isCorrecting = correctingId === p.proposal_id;
          return (
            <div
              key={p.proposal_id}
              data-testid={`proposal-card-${p.evidence_id}`}
              className="rounded-xl border border-[#D9E7EF] bg-[#F5FAFE] p-3 space-y-2"
            >
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div className="space-y-0.5">
                  <div className="flex flex-wrap items-center gap-1.5">
                    <span className="text-sm font-semibold text-[#173C55]">{spanText}</span>
                    <span
                      className={`rounded-full px-2 py-0.5 text-[11px] font-semibold ${
                        p.proposed_assertion === "PRESENT"
                          ? "bg-[#ECF7F3] text-[#276E57] border border-[#B7DFCE]"
                          : p.proposed_assertion === "ABSENT"
                            ? "bg-slate-100 text-slate-700 border border-slate-300"
                            : "bg-[#FDF7EC] text-[#8F651C] border border-[#F5D08A]"
                      }`}
                    >
                      Proposed: {p.proposed_assertion}
                    </span>
                    {p.is_correction_proposal && (
                      <span className="rounded-full bg-[#E8F4FC] px-2 py-0.5 text-[11px] font-semibold text-[#2384B8]">
                        Staged Correction · Awaiting Confirm
                      </span>
                    )}
                  </div>
                  <div className="flex flex-wrap items-center gap-2 text-[11px] text-[#4D6879]">
                    <span>Mapped code: {p.evidence_id}</span>
                    {p.proposed_value != null && <span>· Value: {String(p.proposed_value)}</span>}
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
                    className="inline-flex items-center gap-1 rounded-lg bg-[#276E57] px-2.5 py-1.5 text-xs font-semibold text-white hover:bg-[#1E5845] disabled:opacity-50"
                  >
                    <Check className="h-3.5 w-3.5" />
                    <span>Confirm</span>
                  </button>
                  <button
                    type="button"
                    disabled={busy}
                    data-testid={`reject-btn-${p.evidence_id}`}
                    onClick={() => onSubmitActions([{ proposal_id: p.proposal_id, action: "REJECT", reason: "user_rejected" }])}
                    className="inline-flex items-center gap-1 rounded-lg border border-[#D9E7EF] bg-white px-2.5 py-1.5 text-xs font-semibold text-[#203B4C] hover:bg-slate-50 disabled:opacity-50"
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
                    className="inline-flex items-center gap-1 rounded-lg border border-[#65B6DF] bg-[#E8F4FC] px-2.5 py-1.5 text-xs font-semibold text-[#173C55] hover:bg-[#D5ECFA] disabled:opacity-50"
                  >
                    <Edit3 className="h-3.5 w-3.5" />
                    <span>Correct</span>
                  </button>
                </div>
              </div>

              {isCorrecting && (
                <div className="mt-2 flex flex-wrap items-center gap-2 rounded-lg border border-[#65B6DF] bg-white p-2.5">
                  <label className="text-xs font-medium text-[#173C55]" htmlFor={`corr-sel-${p.proposal_id}`}>
                    Stage replacement polarity:
                  </label>
                  <select
                    id={`corr-sel-${p.proposal_id}`}
                    value={correctStatus}
                    onChange={(e) => setCorrectStatus(e.target.value as typeof correctStatus)}
                    className="rounded-lg border border-[#D9E7EF] bg-[#F5FAFE] px-2 py-1 text-xs font-medium text-[#173C55]"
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
                    className="rounded-lg bg-[#2384B8] px-3 py-1 text-xs font-semibold text-white hover:bg-[#1B6E9B] disabled:opacity-50"
                  >
                    Stage Replacement Proposal
                  </button>
                  <button
                    type="button"
                    onClick={() => setCorrectingId(null)}
                    className="text-xs text-[#4D6879] hover:underline"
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
        <div className="flex flex-wrap items-center justify-end gap-2 pt-1 border-t border-[#D9E7EF]">
          <button
            type="button"
            disabled={busy}
            data-testid="reject-all-proposals-btn"
            onClick={onRejectAll}
            className="rounded-xl border border-[#D9E7EF] bg-white px-3 py-1.5 text-xs font-semibold text-[#203B4C] hover:bg-slate-50 disabled:opacity-50"
          >
            Reject All
          </button>
          <button
            type="button"
            disabled={busy}
            data-testid="confirm-all-proposals-btn"
            onClick={onConfirmAll}
            className="rounded-xl bg-[#2384B8] px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-[#1B6E9B] disabled:opacity-50"
          >
            Confirm All ({proposals.length})
          </button>
        </div>
      )}
    </section>
  );
};
