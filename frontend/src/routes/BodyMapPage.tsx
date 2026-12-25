import React from "react";
import { Info, UserCheck } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { BODY_MAP_ANATOMY_MANIFEST } from "@/features/anatomy/contracts";

/**
 * Sections 10 & 35: Body-Map Integration Foundation (Explicitly marked Under Development until V6.0-B).
 * Never treats the doctor's body as the patient's body map and never fabricates anatomy tokens.
 */
export const BodyMapPage: React.FC = () => {
  return (
    <AppShell>
      <div className="space-y-4">
        <section className="hospital-card p-6 space-y-4" data-testid="body-map-foundation-card">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-3">
              <div className="rounded-xl bg-[#E8F4FC] p-2.5 text-[#2384B8]">
                <UserCheck className="h-6 w-6" />
              </div>
              <div>
                <h1 className="text-xl font-bold text-[#173C55]">Interactive Patient Body Map (Scheduled V6.0-B)</h1>
                <p className="text-xs text-[#4D6879]">Integration Foundation &amp; Anatomy Contract Architecture</p>
              </div>
            </div>
            <span className="rounded-full border border-[#F5D08A] bg-[#FDF7EC] px-3 py-1 text-xs font-bold text-[#8F651C]">
              UNDER DEVELOPMENT · V6.0-B
            </span>
          </div>

          <div className="rounded-xl border border-[#D9E7EF] bg-[#F5FAFE] p-4 text-sm text-[#203B4C] flex items-start gap-2.5">
            <Info className="mt-0.5 h-4 w-4 text-[#2384B8] shrink-0" />
            <p>
              A separate interactive 3D patient human anatomy model will be introduced in <strong>V6.0-B</strong>.
              Symptom pain localization will map cleanly to DDXPlus location tokens (`E_55` / `E_57`) and stage
              confirmation-first proposals alongside confirmed parent pain (`E_53`).
            </p>
          </div>

          <div className="grid grid-cols-1 gap-4 md:grid-cols-3 text-xs">
            <div className="rounded-xl border border-[#D9E7EF] bg-white p-4 space-y-1">
              <div className="font-semibold text-[#173C55]">UBERON Anatomy Lexicon</div>
              <div className="text-lg font-bold text-[#2384B8]">
                {BODY_MAP_ANATOMY_MANIFEST.uberon_entry_count.toLocaleString()} concepts
              </div>
              <div className="text-[#4D6879]">{BODY_MAP_ANATOMY_MANIFEST.lexicon_source}</div>
            </div>
            <div className="rounded-xl border border-[#D9E7EF] bg-white p-4 space-y-1">
              <div className="font-semibold text-[#173C55]">DDXPlus Location Tokens (E_55 / E_57)</div>
              <div className="text-lg font-bold text-[#2384B8]">
                {BODY_MAP_ANATOMY_MANIFEST.ddxplus_pain_location_tokens} tokens
              </div>
              <div className="text-[#4D6879]">Anterior/posterior &amp; left/right laterality supported</div>
            </div>
            <div className="rounded-xl border border-[#D9E7EF] bg-white p-4 space-y-1">
              <div className="font-semibold text-[#173C55]">Safety &amp; Confirmation Contract</div>
              <div className="text-sm font-bold text-[#276E57]">Mandatory Two-Step Staging</div>
              <div className="text-[#4D6879]">{BODY_MAP_ANATOMY_MANIFEST.evidence_parent_requirement}</div>
            </div>
          </div>
        </section>
      </div>
    </AppShell>
  );
};
