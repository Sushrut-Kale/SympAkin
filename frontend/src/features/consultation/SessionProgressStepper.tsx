import React from "react";
import { Check } from "lucide-react";

interface SessionProgressStepperProps {
  dialogueState: string | undefined;
  questionsAsked: number;
  confirmedCount: number;
}

const STAGES = [
  { id: "STARTED", label: "Started" },
  { id: "COMPLAINT", label: "Complaint" },
  { id: "CONFIRMATION", label: "Confirmation" },
  { id: "QUESTIONING", label: "Questioning" },
  { id: "SUMMARY", label: "Summary Ready" },
];

function getStageIndex(dialogueState?: string, confirmedCount = 0, questionsAsked = 0): number {
  if (!dialogueState || dialogueState === "AWAITING_INITIAL_COMPLAINT") return 1;
  if (
    dialogueState === "AWAITING_EVIDENCE_CONFIRMATION" ||
    dialogueState === "AWAITING_CLARIFICATION" ||
    dialogueState === "RESOLVING_CONTRADICTION"
  ) {
    return 2;
  }
  if (
    dialogueState === "ASSESSMENT_COMPLETE" ||
    dialogueState === "SESSION_TERMINATED" ||
    dialogueState === "INSUFFICIENT_INFORMATION"
  ) {
    return 4;
  }
  if (questionsAsked > 0 || confirmedCount > 0 || dialogueState === "AWAITING_MEDICAL_ANSWER") {
    return 3;
  }
  return 0;
}

/** Qualitative Consultation Stage Stepper — zero fabricated completion percentages. */
export const SessionProgressStepper: React.FC<SessionProgressStepperProps> = ({
  dialogueState,
  questionsAsked,
  confirmedCount,
}) => {
  const activeIdx = getStageIndex(dialogueState, confirmedCount, questionsAsked);

  return (
    <div className="hospital-card px-4 py-3 space-y-2" aria-label="Consultation progress stages">
      <div className="flex items-center justify-between text-xs">
        <span className="font-semibold text-[#183247]">Consultation Stage</span>
        <span className="text-[#516575]">Questions answered: {questionsAsked}</span>
      </div>
      <ol className="flex flex-wrap items-center gap-1.5">
        {STAGES.map((st, idx) => {
          const done = idx < activeIdx;
          const active = idx === activeIdx;
          return (
            <li
              key={st.id}
              className={`inline-flex items-center gap-1 rounded-full px-2.5 py-1 text-[11px] font-medium whitespace-nowrap border ${
                done
                  ? "border-[#B7DFCE] bg-[#ECF7F3] text-[#1E6B52]"
                  : active
                    ? "border-[#398DC5] bg-[#E1EFF8] text-[#183247] font-semibold"
                    : "border-[#DCE8F0] bg-[#F7FBFF] text-[#516575]"
              }`}
            >
              {done && <Check className="h-3 w-3" aria-hidden="true" />}
              <span>{st.label}</span>
            </li>
          );
        })}
      </ol>
    </div>
  );
};
