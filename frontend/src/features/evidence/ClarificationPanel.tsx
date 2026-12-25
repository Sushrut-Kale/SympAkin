import React from "react";
import { HelpCircle } from "lucide-react";
import { ClarificationRequest } from "@/schemas/api";

interface ClarificationPanelProps {
  clarification: ClarificationRequest | null | undefined;
  busy?: boolean;
  onSelectChoice: (label: string, optionObj?: Record<string, unknown>) => Promise<void> | void;
}

export const ClarificationPanel: React.FC<ClarificationPanelProps> = ({
  clarification,
  busy = false,
  onSelectChoice,
}) => {
  if (!clarification) return null;

  return (
    <section
      aria-label="Symptom clarification needed"
      data-testid="clarification-panel"
      className="hospital-card border-[#65B6DF] bg-[#F5FAFE] p-4 space-y-3"
    >
      <div className="flex items-start gap-2.5">
        <HelpCircle className="mt-0.5 h-5 w-5 text-[#2384B8] shrink-0" aria-hidden="true" />
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <h3 className="text-sm font-bold text-[#173C55]">Clarification Needed</h3>
            {clarification.category && (
              <span className="rounded-full bg-[#E8F4FC] px-2 py-0.5 text-[11px] font-medium text-[#173C55]">
                {clarification.category.replace(/_/g, " ")}
              </span>
            )}
          </div>
          <p className="mt-1 text-sm text-[#203B4C]">{clarification.prompt}</p>
        </div>
      </div>

      {clarification.options.length > 0 && (
        <div className="flex flex-wrap gap-2">
          {clarification.options.map((opt, idx) => {
            const label = typeof opt === "string" ? opt : opt.label;
            const obj = typeof opt === "string" ? undefined : opt;
            return (
              <button
                key={`${idx}-${label}`}
                type="button"
                disabled={busy}
                onClick={() => onSelectChoice(label, obj)}
                className="rounded-xl border border-[#D9E7EF] bg-white px-3 py-1.5 text-xs font-semibold text-[#173C55] hover:border-[#2384B8] hover:bg-[#E8F4FC] disabled:opacity-50"
              >
                {label}
              </button>
            );
          })}
        </div>
      )}
    </section>
  );
};
