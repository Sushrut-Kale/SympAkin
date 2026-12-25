import React from "react";
import { AlertTriangle, PhoneCall } from "lucide-react";
import { SafetyScreen } from "@/schemas/api";

interface SafetyAlertBannerProps {
  safety: SafetyScreen;
  researchDisclaimer?: string;
}

/**
 * Section 34: Absolute visual priority emergency escalation alert.
 * Cannot be auto-dismissed and persists even if 3D WebGL fails.
 */
export const SafetyAlertBanner: React.FC<SafetyAlertBannerProps> = ({ safety }) => {
  if (!safety.escalation_required) return null;

  return (
    <section
      role="alert"
      aria-live="assertive"
      aria-label="Urgent Medical Safety Guidance"
      data-testid="safety-escalation-banner"
      className="z-50 border-2 border-[#B42318] bg-[#FEF3F2] px-5 py-4 text-[#7A271A] shadow-md rounded-xl"
    >
      <div className="flex flex-col gap-3 md:flex-row md:items-start md:justify-between">
        <div className="flex items-start gap-3">
          <div className="mt-0.5 rounded-lg bg-[#B42318] p-2 text-white shrink-0">
            <AlertTriangle className="h-5 w-5" aria-hidden="true" />
          </div>
          <div className="space-y-1.5">
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="text-base font-bold text-[#912018]">
                Urgent Symptom Warning — Seek Immediate In-Person Medical Evaluation
              </h2>
              <span className="inline-flex items-center rounded-full bg-[#B42318] px-2.5 py-0.5 text-xs font-semibold text-white">
                SAFETY ESCALATION ACTIVE
              </span>
            </div>
            <p className="text-sm leading-relaxed text-[#7A271A]">
              Automated symptom questioning has paused because urgent warning indicators were detected in your session.
              SympAkin is an AI research prototype and cannot evaluate or manage medical emergencies.
            </p>
            {safety.warnings.length > 0 && (
              <ul className="list-disc pl-5 text-sm font-medium text-[#912018]">
                {safety.warnings.map((w, idx) => (
                  <li key={`${idx}-${w.slice(0, 20)}`}>{w}</li>
                ))}
              </ul>
            )}
            <div className="pt-1 text-xs font-medium text-[#7A271A]">
              {safety.triggered_rules.map((r, i) => (
                <span key={i} className="mr-3 inline-block rounded bg-white/80 px-2 py-0.5 border border-[#FECDCA]">
                  Rule {String(r.rule_id ?? i + 1)}: {String(r.description ?? "Safety guidance")} ({String(r.review_status ?? "REQUIRES_CLINICIAN_REVIEW")})
                </span>
              ))}
            </div>
          </div>
        </div>
        <div className="shrink-0 rounded-lg border border-[#FECDCA] bg-white px-4 py-3 text-sm text-[#912018]">
          <div className="flex items-center gap-2 font-bold">
            <PhoneCall className="h-4 w-4" aria-hidden="true" />
            <span>Emergency Care Action</span>
          </div>
          <p className="mt-1 text-xs text-[#7A271A] max-w-[230px]">
            Contact your local emergency number (e.g. 911 / 112) or visit the nearest emergency department immediately.
          </p>
        </div>
      </div>
    </section>
  );
};
