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
  if (dialogueState === "AWAITING_EVIDENCE_CONFIRMATION" || dialogueState === "AWAITING_CLARIFICATION" || dialogueState === "RESOLVING_CONTRADICTION") {
    return 2;
  }
  if (dialogueState === "ASSESSMENT_COMPLETE" || dialogueState === "SESSION_TERMINATED" || dialogueState === "INSUFFICIENT_INFORMATION") {
    return 4;
  }
  if (questionsAsked > 0 || confirmedCount > 0 || dialogueState === "AWAITING_MEDICAL_ANSWER") {
    return 3;
  }
  return 0;
}

/** Section 32 Qualitative Stage Stepper — zero fabricated diagnostic completion percentages. */
export const SessionProgressStepper: React.FC<SessionProgressStepperProps> = ({
  dialogueState,
  questionsAsked,
  confirmedCount,
}) => {
  const activeIdx = getStageIndex(dialogueState, confirmedCount, questionsAsked);

  return (
    <div className="hospital-card px-4 py-3 space-y-2" aria-label="Consultation progress stages">
      <div className="flex items-center justify-between text-xs">
        <span className="font-semibold text-[#173C55]">Consultation Stage</span>
        <span className="text-[#4D6879]">Questions answered: {questionsAsked}</span>
      </div>
      <ol className="flex items-center gap-1.5 overflow-x-auto pb-1">
        {STAGES.map((st, idx) => {
          const done = idx < activeIdx;
          const active = idx === activeIdx;
          return (
            <li
              key={st.id}
              className={`flex items-center gap-1 rounded-full px-2.5 py-1 text-[11px] font-medium whitespace-nowrap border ${
                done
                  ? "border-[#B7DFCE] bg-[#ECF7F3] text-[#276E57]"
                  : active
                    ? "border-[#2384B8] bg-[#E8F4FC] text-[#173C55] font-semibold"
                    : "border-[#D9E7EF] bg-[#F5FAFE] text-[#4D6879]"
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
