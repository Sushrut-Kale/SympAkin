import React from "react";
import { AlertCircle, CheckCircle, MessageSquare, Stethoscope } from "lucide-react";
import { TimelineEntry } from "@/stores/sessionStore";

interface ConsultationTimelineProps {
  entries: TimelineEntry[];
}

export const ConsultationTimeline: React.FC<ConsultationTimelineProps> = ({ entries }) => {
  return (
    <section
      aria-label="Consultation interaction log"
      aria-live="polite"
      data-testid="consultation-timeline"
      className="hospital-card p-4 space-y-2.5"
    >
      <div className="flex items-center justify-between">
        <h3 className="text-sm font-bold text-[#173C55]">Consultation Dialogue Record</h3>
        <span className="text-[11px] text-[#4D6879]">{entries.length} entries</span>
      </div>
      <div className="max-h-56 space-y-2 overflow-y-auto pr-1">
        {entries.length === 0 ? (
          <p className="text-xs text-[#4D6879]">
            Begin a consultation to record your initial symptoms, confirmations, and adaptive questions.
          </p>
        ) : (
          entries.map((e) => {
            const isPatient = e.role === "patient";
            const isSafety = e.role === "safety";
            const isSys = e.role === "system";
            return (
              <div
                key={e.id}
                className={`rounded-xl border px-3 py-2 text-xs leading-relaxed ${
                  isSafety
                    ? "border-[#B42318] bg-[#FEF3F2] text-[#7A271A]"
                    : isPatient
                      ? "border-[#D9E7EF] bg-[#F5FAFE] text-[#203B4C]"
                      : isSys
                        ? "border-[#D9E7EF] bg-slate-50 text-[#4D6879]"
                        : "border-[#65B6DF]/50 bg-[#E8F4FC]/60 text-[#173C55]"
                }`}
              >
                <div className="mb-0.5 flex items-center justify-between gap-2 text-[10px] font-semibold uppercase tracking-wide">
                  <span className="inline-flex items-center gap-1">
                    {isSafety ? (
                      <AlertCircle className="h-3 w-3 text-[#B42318]" />
                    ) : isPatient ? (
                      <MessageSquare className="h-3 w-3 text-[#4D6879]" />
                    ) : isSys ? (
                      <CheckCircle className="h-3 w-3 text-[#276E57]" />
                    ) : (
                      <Stethoscope className="h-3 w-3 text-[#2384B8]" />
                    )}
                    {isSafety
                      ? "Urgent Safety Notice"
                      : isPatient
                        ? "Reported Input"
                        : isSys
                          ? "Session Event"
                          : "AI Research Assistant"}
                  </span>
                  <span className="font-normal text-[#4D6879]">{e.timestamp}</span>
                </div>
                <p>{e.text}</p>
              </div>
            );
          })
        )}
      </div>
    </section>
  );
};
