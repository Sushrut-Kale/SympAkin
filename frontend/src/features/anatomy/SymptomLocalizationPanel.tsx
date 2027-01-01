import React, { useMemo } from "react";
import { AlertCircle, CheckCircle2, Layers, MapPin, ShieldAlert, X } from "lucide-react";
import {
  DURATION_OPTIONS,
  ONSET_OPTIONS,
  SYMPTOM_TYPE_OPTIONS,
  formatReadableStructure,
} from "@/features/anatomy/regionRegistry";
import { useAnatomyStore } from "@/stores/anatomyStore";
import { AnatomicalRegionSpec } from "@/schemas/api";

interface SymptomLocalizationPanelProps {
  sessionActive: boolean;
  busy?: boolean;
  validationMessage?: string | null;
  onSubmitObservation: () => Promise<void> | void;
}

export const SymptomLocalizationPanel: React.FC<SymptomLocalizationPanelProps> = ({
  sessionActive,
  busy = false,
  validationMessage,
  onSubmitObservation,
}) => {
  const activeRegionId = useAnatomyStore((s) => s.activeRegionId);
  const selectedRegionIds = useAnatomyStore((s) => s.selectedRegionIds);
  const selectedStructureId = useAnatomyStore((s) => s.selectedStructureId);
  const regionsById = useAnatomyStore((s) => s.regionsById);
  const catalog = useAnatomyStore((s) => s.catalog);
  const symptomType = useAnatomyStore((s) => s.symptomType);
  const presenceStatus = useAnatomyStore((s) => s.presenceStatus);
  const severity = useAnatomyStore((s) => s.severity);
  const duration = useAnatomyStore((s) => s.duration);
  const onset = useAnatomyStore((s) => s.onset);
  const radiationRegionId = useAnatomyStore((s) => s.radiationRegionId);
  const lastDoctorCue = useAnatomyStore((s) => s.lastDoctorCue);
  const setSymptomForm = useAnatomyStore((s) => s.setSymptomForm);
  const selectRegion = useAnatomyStore((s) => s.selectRegion);
  const clearSelectedRegions = useAnatomyStore((s) => s.clearSelectedRegions);

  const activeSpec: AnatomicalRegionSpec | null = activeRegionId ? regionsById[activeRegionId] ?? null : null;
  const radiationOptions = useMemo(() => {
    const list = catalog?.regions.filter((r) => r.backend_mapping_status !== "UNSUPPORTED") ?? [];
    return list;
  }, [catalog]);

  const isUnsupported = activeSpec?.backend_mapping_status === "UNSUPPORTED" || symptomType === "other";

  return (
    <section
      aria-label="Anatomical symptom localization form"
      data-testid="symptom-localization-panel"
      className="hospital-card p-4 space-y-3"
    >
      <div className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <MapPin className="h-4 w-4 text-[#2384B8]" />
          <h2 className="text-sm font-bold text-[#173C55]">Spatial Symptom Localization</h2>
        </div>
        {selectedRegionIds.length > 0 && (
          <button
            type="button"
            onClick={clearSelectedRegions}
            className="text-[11px] font-semibold text-[#4D6879] hover:text-[#173C55] inline-flex items-center gap-1"
          >
            <X className="h-3 w-3" /> Clear
          </button>
        )}
      </div>

      {lastDoctorCue && (
        <div
          data-testid="anatomy-doctor-cue"
          className="rounded-xl border border-[#BFE0F3] bg-[#F5FAFE] px-3 py-2 text-xs text-[#173C55]"
        >
          <span className="font-semibold">AI Research Doctor Note:</span> {lastDoctorCue}
        </div>
      )}

      {!activeRegionId ? (
        <div className="rounded-xl border border-dashed border-[#BFE0F3] bg-[#F9FCFF] p-4 text-xs text-[#4D6879]">
          {selectedStructureId && <p role="status" className="mb-2 font-semibold">{formatReadableStructure(selectedStructureId)} has no mapped surface region. Choose the location yourself.</p>}
          Click any region on the 3D Patient Model or select a region from the 2D / keyboard directory to begin
          localizing pain, swelling, rash, numbness, stiffness, or discomfort. Hold <kbd className="rounded border px-1">Shift</kbd>{" "}
          while clicking to select multiple regions.
        </div>
      ) : (
        <div className="space-y-3">
          {/* Selected Region Metadata Card */}
          <div className="rounded-xl border border-[#D9E7EF] bg-[#F5FAFE] p-3 text-xs space-y-1.5">
            <div className="flex flex-wrap items-center justify-between gap-1">
              <span className="font-bold text-[#173C55]" data-testid="selected-region-name">
                {activeSpec?.display_name ?? activeRegionId}
              </span>
              <span
                data-testid="selected-region-status"
                className={`rounded-full px-2 py-0.5 text-[10px] font-bold ${
                  activeSpec?.backend_mapping_status === "SUPPORTED"
                    ? "bg-[#ECF7F3] text-[#276E57]"
                    : activeSpec?.backend_mapping_status === "PARTIAL_BROADER"
                      ? "bg-[#E8F4FC] text-[#176188]"
                      : "bg-slate-200 text-slate-700"
                }`}
              >
                {activeSpec?.backend_mapping_status ?? "SELECTED"}
              </span>
            </div>

            <div className="flex flex-wrap gap-2 text-[11px] text-[#4D6879]">
              <span>
                Laterality: <strong className="text-[#173C55]">{activeSpec?.laterality ?? "UNSPECIFIED"}</strong>
              </span>
              <span>
                View: <strong className="text-[#173C55]">{activeSpec?.surface_orientation ?? "MIXED"}</strong>
              </span>
              {activeSpec?.ontology_concept_id && (
                <span>
                  Ontology: <code className="font-mono text-[10px]">{activeSpec.ontology_concept_id}</code>
                </span>
              )}
            </div>

            {selectedStructureId && (
              <div className="flex items-center gap-1.5 text-[11px] text-[#176188]">
                <Layers className="h-3.5 w-3.5" />
                <span>Underlying Structure: {formatReadableStructure(selectedStructureId)}</span>
              </div>
            )}

            {selectedRegionIds.length > 1 && (
              <div className="pt-1 flex flex-wrap gap-1">
                {selectedRegionIds.map((rid) => (
                  <button
                    key={rid}
                    type="button"
                    onClick={() => selectRegion(rid, true, null)}
                    className={`rounded-md px-2 py-0.5 text-[10px] font-semibold border ${
                      rid === activeRegionId
                        ? "border-[#2384B8] bg-[#176188] text-white"
                        : "border-[#D9E7EF] bg-white text-[#173C55]"
                    }`}
                  >
                    {regionsById[rid]?.display_name ?? rid}
                  </button>
                ))}
              </div>
            )}
          </div>

          {isUnsupported && (
            <div className="rounded-xl border border-[#F5D08A] bg-[#FDF7EC] p-2.5 text-[11px] text-[#8F651C] flex items-start gap-2">
              <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0" />
              <span>
                This granular selection does not map to a validated DDXPlus diagnostic variable. Submitting it preserves
                your anatomical clinical note without fabricating probabilities.
              </span>
            </div>
          )}

          {/* Localization Controls */}
          <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2 text-xs">
            <label className="space-y-1">
              <span className="font-semibold text-[#173C55]">Symptom Category</span>
              <select
                data-testid="anatomy-symptom-select"
                value={symptomType}
                onChange={(e) => setSymptomForm({ symptomType: e.target.value })}
                className="w-full rounded-xl border border-[#D9E7EF] bg-white px-2.5 py-2 text-xs text-[#173C55]"
              >
                {SYMPTOM_TYPE_OPTIONS.map((opt) => (
                  <option key={opt.value} value={opt.value}>
                    {opt.label}
                  </option>
                ))}
              </select>
            </label>

            <label className="space-y-1">
              <span className="font-semibold text-[#173C55]">Observation Presence</span>
              <select
                data-testid="anatomy-presence-select"
                value={presenceStatus}
                onChange={(e) =>
                  setSymptomForm({ presenceStatus: e.target.value as "PRESENT" | "ABSENT" | "UNCERTAIN" })
                }
                className="w-full rounded-xl border border-[#D9E7EF] bg-white px-2.5 py-2 text-xs text-[#173C55]"
              >
                <option value="PRESENT">Present (Symptom felt here)</option>
                <option value="ABSENT">Absent (Explicitly normal here)</option>
                <option value="UNCERTAIN">Uncertain / Mild doubt</option>
              </select>
            </label>

            <label className="space-y-1">
              <span className="font-semibold text-[#173C55]">Severity Scale ({severity}/10)</span>
              <input
                type="range"
                min={0}
                max={10}
                step={1}
                data-testid="anatomy-severity-slider"
                value={severity}
                onChange={(e) => setSymptomForm({ severity: Number(e.target.value) })}
                className="w-full accent-[#2384B8]"
              />
            </label>

            <label className="space-y-1">
              <span className="font-semibold text-[#173C55]">Duration</span>
              <select
                data-testid="anatomy-duration-select"
                value={duration}
                onChange={(e) => setSymptomForm({ duration: e.target.value })}
                className="w-full rounded-xl border border-[#D9E7EF] bg-white px-2.5 py-2 text-xs text-[#173C55]"
              >
                {DURATION_OPTIONS.map((d) => (
                  <option key={d} value={d}>
                    {d}
                  </option>
                ))}
              </select>
            </label>

            <label className="space-y-1">
              <span className="font-semibold text-[#173C55]">Onset &amp; Course</span>
              <select
                data-testid="anatomy-onset-select"
                value={onset}
                onChange={(e) => setSymptomForm({ onset: e.target.value })}
                className="w-full rounded-xl border border-[#D9E7EF] bg-white px-2.5 py-2 text-xs text-[#173C55]"
              >
                {ONSET_OPTIONS.map((o) => (
                  <option key={o} value={o}>
                    {o}
                  </option>
                ))}
              </select>
            </label>

            {symptomType === "pain" && (
              <label className="space-y-1">
                <span className="font-semibold text-[#173C55]">Spreads / Radiates To (Optional)</span>
                <select
                  data-testid="anatomy-radiation-select"
                  value={radiationRegionId ?? ""}
                  onChange={(e) => setSymptomForm({ radiationRegionId: e.target.value || null })}
                  className="w-full rounded-xl border border-[#D9E7EF] bg-white px-2.5 py-2 text-xs text-[#173C55]"
                >
                  <option value="">No radiation reported</option>
                  {radiationOptions.map((r) => (
                    <option key={r.region_id} value={r.region_id}>
                      {r.display_name}
                    </option>
                  ))}
                </select>
              </label>
            )}
          </div>

          {validationMessage && (
            <p className="text-xs font-medium text-[#B42318] flex items-center gap-1.5">
              <ShieldAlert className="h-3.5 w-3.5" />
              <span>{validationMessage}</span>
            </p>
          )}

          <div className="rounded-xl border border-[#D9E7EF] bg-[#F5FAFE] px-3 py-2 text-[11px] text-[#4D6879]">
            <CheckCircle2 className="mr-1 inline h-3.5 w-3.5 text-[#276E57]" />
            Confirmation-First Policy: Submitting stages a server-verified proposal requiring your explicit confirmation
            before reasoning updates.
          </div>

          <button
            type="button"
            disabled={busy || !sessionActive}
            data-testid="submit-anatomy-observation-btn"
            onClick={() => void onSubmitObservation()}
            className="w-full rounded-xl bg-[#176188] px-4 py-2.5 text-xs font-semibold text-white hover:bg-[#1B6E9B] disabled:opacity-50"
          >
            {!sessionActive
              ? "Start or Resume Consultation to Stage Observation"
              : busy
                ? "Staging Spatial Evidence..."
                : `Stage ${selectedRegionIds.length > 1 ? `${selectedRegionIds.length} Regions` : activeSpec?.display_name ?? activeRegionId} Observation`}
          </button>
        </div>
      )}
    </section>
  );
};
