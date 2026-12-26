import React, { useMemo, useState } from "react";
import { AlertCircle, CheckCircle, ChevronDown, ChevronUp, MessageSquare, Stethoscope } from "lucide-react";
import { TimelineEntry } from "@/stores/sessionStore";

interface ConsultationTimelineProps {
  entries: TimelineEntry[];
}

type TimelineFilter = "ALL" | "DIALOGUE" | "NOTES" | "SAFETY";

export const ConsultationTimeline: React.FC<ConsultationTimelineProps> = ({ entries }) => {
  const [filter, setFilter] = useState<TimelineFilter>("ALL");
  const [collapsed, setCollapsed] = useState(false);

  const filtered = useMemo(() => {
    if (filter === "ALL") return entries;
    if (filter === "SAFETY") return entries.filter((e) => e.role === "safety");
    if (filter === "NOTES") return entries.filter((e) => e.role === "system");
    return entries.filter((e) => e.role === "patient" || e.role === "assistant");
  }, [entries, filter]);

  return (
    <section
      aria-label="Consultation interaction log"
      aria-live="polite"
      data-testid="consultation-timeline"
      className="hospital-card p-4 space-y-2.5"
    >
      <div className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <h3 className="text-sm font-bold text-[#183247]">Consultation Timeline</h3>
          <span className="text-[11px] text-[#516575]">({entries.length})</span>
        </div>
        <button
          type="button"
          onClick={() => setCollapsed((c) => !c)}
          aria-expanded={!collapsed}
          aria-label={collapsed ? "Expand consultation timeline" : "Collapse consultation timeline"}
          className="rounded-lg p-1 text-[#516575] hover:bg-[#F7FBFF]"
        >
          {collapsed ? <ChevronDown className="h-4 w-4" /> : <ChevronUp className="h-4 w-4" />}
        </button>
      </div>

      {!collapsed && (
        <>
          <div className="flex flex-wrap gap-1" role="tablist" aria-label="Timeline filter">
            {(
              [
                { id: "ALL", label: "All Events" },
                { id: "DIALOGUE", label: "Dialogue" },
                { id: "NOTES", label: "Confirmations" },
                { id: "SAFETY", label: "Safety" },
              ] as const
            ).map((tab) => (
              <button
                key={tab.id}
                type="button"
                role="tab"
                aria-selected={filter === tab.id}
                onClick={() => setFilter(tab.id)}
                className={`rounded-full px-2.5 py-0.5 text-[10px] font-semibold border transition ${
                  filter === tab.id
                    ? "border-[#398DC5] bg-[#E1EFF8] text-[#183247]"
                    : "border-[#DCE8F0] bg-white text-[#516575] hover:bg-[#F7FBFF]"
                }`}
              >
                {tab.label}
              </button>
            ))}
          </div>

          <div className="max-h-56 space-y-2 overflow-y-auto pr-1">
            {filtered.length === 0 ? (
              <p className="text-xs text-[#516575]">
                {entries.length === 0
                  ? "Begin a consultation to record your symptoms, confirmations, body-map selections, and adaptive questions."
                  : "No events in this timeline category yet."}
              </p>
            ) : (
              filtered.map((e) => {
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
                          ? "border-[#DCE8F0] bg-[#F7FBFF] text-[#183247]"
                          : isSys
                            ? "border-[#DCE8F0] bg-slate-50 text-[#516575]"
                            : "border-[#65B6DF]/50 bg-[#E1EFF8]/65 text-[#183247]"
                    }`}
                  >
                    <div className="mb-0.5 flex items-center justify-between gap-2 text-[10px] font-semibold uppercase tracking-wide">
                      <span className="inline-flex items-center gap-1">
                        {isSafety ? (
                          <AlertCircle className="h-3 w-3 text-[#B42318]" />
                        ) : isPatient ? (
                          <MessageSquare className="h-3 w-3 text-[#516575]" />
                        ) : isSys ? (
                          <CheckCircle className="h-3 w-3 text-[#1E6B52]" />
                        ) : (
                          <Stethoscope className="h-3 w-3 text-[#398DC5]" />
                        )}
                        {isSafety
                          ? "Urgent Safety Notice"
                          : isPatient
                            ? "Reported Input"
                            : isSys
                              ? "Observation & Session Event"
                              : "AI Research Assistant"}
                      </span>
                      <span className="font-normal text-[#516575]">{e.timestamp}</span>
                    </div>
                    <p>{e.text}</p>
                  </div>
                );
              })
            )}
          </div>
        </>
      )}
    </section>
  );
};
