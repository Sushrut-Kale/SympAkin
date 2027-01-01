import React from "react";
import { ShieldCheck } from "lucide-react";

export const ResearchBadge: React.FC<{ compact?: boolean }> = ({ compact = false }) => (
  <div
    className="inline-flex items-center gap-1.5 rounded-full border border-[#D9E7EF] bg-[#E8F4FC] px-3 py-1 text-xs font-medium text-[#173C55]"
    title="AI Research Prototype — Not a licensed medical professional or clinical diagnostic tool"
  >
    <ShieldCheck className="h-3.5 w-3.5 text-[#2384B8] shrink-0" aria-hidden="true" />
    <span>{compact ? "AI Research Prototype · Offline Local" : "AI Medical Research Assistant · Offline Local · Not a Licensed Clinician"}</span>
  </div>
);
