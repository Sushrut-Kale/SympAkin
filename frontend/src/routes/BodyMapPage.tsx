import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  ArrowLeft,
  Camera,
  Eye,
  Focus,
  Info,
  Layers,
  RotateCcw,
  ShieldCheck,
  UserCheck,
} from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { SafetyAlertBanner } from "@/components/SafetyAlertBanner";
import { PendingProposalsPanel } from "@/features/evidence/PendingProposalsPanel";
import { ConfirmedObservationsPanel } from "@/features/evidence/ConfirmedObservationsPanel";
import { AnatomyFallback2D } from "@/features/anatomy/AnatomyFallback2D";
import { SymptomLocalizationPanel } from "@/features/anatomy/SymptomLocalizationPanel";
import {
  CameraPresetKey,
  fetchCanonicalRegionsCatalog,
  getViewerLateralityCaption,
} from "@/features/anatomy/regionRegistry";
import { useConsultationController } from "@/hooks/useConsultationController";
import { AnatomyLayerId, useAnatomyStore } from "@/stores/anatomyStore";
import { useDoctorAnimationStore } from "@/stores/doctorAnimationStore";
import { usePreferencesStore } from "@/stores/preferencesStore";
import { BodyMapCanvas } from "@/three/scenes/BodyMapCanvas";

const LAYER_LABELS: ReadonlyArray<{ id: AnatomyLayerId; title: string; license: string }> = [
  { id: "surface", title: "Skin Surface", license: "CC0-1.0" },
  { id: "skeletal", title: "Skeletal Subset", license: "CC-BY-SA-2.1-JP" },
  { id: "muscular", title: "Muscular Subset", license: "CC-BY-SA-2.1-JP" },
  { id: "organs", title: "Major Organs", license: "CC-BY-SA-2.1-JP" },
];

export const BodyMapPage: React.FC = () => {
  const {
    sessionId,
    sessionToken,
    latestTurn,
    requestPending,
    lastError,
    ledger,
    dialogueState,
    startConsultation,
    confirmProposalsViaBackend,
    submitAnatomyObservations,
    deleteAndExit,
  } = useConsultationController();

  const doctorAnimState = useDoctorAnimationStore((s) => s.animationState);
  const qualityTier = usePreferencesStore((s) => s.resolvedQualityTier);
  const catalog = useAnatomyStore((s) => s.catalog);
  const setCatalog = useAnatomyStore((s) => s.setCatalog);
  const activeLayers = useAnatomyStore((s) => s.activeLayers);
  const layerOpacity = useAnatomyStore((s) => s.layerOpacity);
  const cameraPreset = useAnatomyStore((s) => s.cameraPreset);
  const activeRegionId = useAnatomyStore((s) => s.activeRegionId);
  const selectedRegionIds = useAnatomyStore((s) => s.selectedRegionIds);
  const selectedStructureId = useAnatomyStore((s) => s.selectedStructureId);
  const symptomType = useAnatomyStore((s) => s.symptomType);
  const presenceStatus = useAnatomyStore((s) => s.presenceStatus);
  const severity = useAnatomyStore((s) => s.severity);
  const duration = useAnatomyStore((s) => s.duration);
  const onset = useAnatomyStore((s) => s.onset);
  const radiationRegionId = useAnatomyStore((s) => s.radiationRegionId);
  const fallback2DMode = useAnatomyStore((s) => s.fallback2DMode);
  const spatialObservations = useAnatomyStore((s) => s.spatialObservations);
  const setCatalogObs = useAnatomyStore((s) => s.setSpatialObservations);
  const toggleLayer = useAnatomyStore((s) => s.toggleLayer);
  const setLayerOpacity = useAnatomyStore((s) => s.setLayerOpacity);
  const setCameraPreset = useAnatomyStore((s) => s.setCameraPreset);
  const setFallback2DMode = useAnatomyStore((s) => s.setFallback2DMode);

  const [validationMsg, setValidationMsg] = useState<string | null>(null);

  useEffect(() => {
    if (!catalog) {
      void fetchCanonicalRegionsCatalog()
        .then(setCatalog)
        .catch(() => {
          /* Handled gracefully by inline error/retry */
        });
    }
  }, [catalog, setCatalog]);

  useEffect(() => {
    const raw = (dialogueState as Record<string, unknown> | undefined)?.spatial_observations;
    if (Array.isArray(raw) && raw.length > 0 && spatialObservations.length === 0) {
      setCatalogObs(raw as typeof spatialObservations);
    }
  }, [dialogueState, spatialObservations.length, setCatalogObs]);

  const activeSafety = latestTurn?.safety_status ?? {
    status: "SAFE",
    escalation_required: false,
    triggered_rules: [],
    warnings: [],
    ood_detected: false,
    contradictory_evidence: false,
    requires_clinician_review: true,
  };

  const pendingProposals = latestTurn?.pending_proposals ?? [];

  const handleStageObservation = async () => {
    if (!selectedRegionIds.length && !activeRegionId) {
      setValidationMsg("Select at least one anatomical region before staging an observation.");
      return;
    }
    setValidationMsg(null);
    const targets = selectedRegionIds.length ? selectedRegionIds : [activeRegionId!];
    await submitAnatomyObservations({
      regionIds: targets,
      symptomType,
      presenceStatus,
      severity,
      duration,
      onset,
      radiationRegionId,
      layer: activeLayers.organs
        ? "organs"
        : activeLayers.muscular
          ? "muscular"
          : activeLayers.skeletal
            ? "skeletal"
            : "surface",
      selectedStructureId,
    });
  };

  const sessionActive = Boolean(sessionId && sessionToken);

  return (
    <AppShell onEndSession={sessionActive ? deleteAndExit : undefined}>
      <div className="space-y-3">
        {activeSafety.escalation_required && <SafetyAlertBanner safety={activeSafety} />}

        <section className="hospital-card p-3.5 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <div className="rounded-xl bg-[#E8F4FC] p-2.5 text-[#2384B8]">
              <UserCheck className="h-5 w-5" />
            </div>
            <div>
              <h1 className="text-lg font-bold text-[#173C55]">
                Interactive 3D Patient Anatomy &amp; Spatial Localization
              </h1>
              <p className="text-xs text-[#4D6879]">
                Separate Clinical Patient Model ({catalog?.region_count ?? 66} regions · AI Research Doctor:{" "}
                <strong className="text-[#173C55]">{doctorAnimState}</strong>)
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {!sessionActive && (
              <button
                type="button"
                data-testid="bodymap-start-session-btn"
                onClick={() => void startConsultation({ age: 36, sex: "F", initialMessage: null })}
                className="rounded-xl bg-[#276E57] px-3.5 py-2 text-xs font-semibold text-white hover:bg-[#1F5A47]"
              >
                Start Local Session
              </button>
            )}
            <Link
              to={sessionActive ? `/consultation/${encodeURIComponent(sessionId!)}` : "/consultation"}
              data-testid="return-consultation-link"
              className="inline-flex items-center gap-1.5 rounded-xl border border-[#D9E7EF] bg-white px-3.5 py-2 text-xs font-semibold text-[#173C55] hover:bg-[#F5FAFE]"
            >
              <ArrowLeft className="h-3.5 w-3.5" /> Return to Consultation Room
            </Link>
          </div>
        </section>

        {lastError && (
          <div role="alert" className="rounded-xl border border-[#F5B4AE] bg-[#FFF5F4] p-3 text-xs text-[#B42318]">
            <strong>{lastError.title}:</strong> {lastError.detail}
          </div>
        )}

        <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
          <div className="lg:col-span-7 space-y-3">
            <div className="hospital-card p-3 flex flex-wrap items-center justify-between gap-2 text-xs">
              <div className="flex flex-wrap items-center gap-1.5">
                <Camera className="h-3.5 w-3.5 text-[#2384B8]" />
                {(["FRONT", "BACK", "LEFT", "RIGHT"] as const).map((preset: CameraPresetKey) => (
                  <button
                    key={preset}
                    type="button"
                    data-testid={`cam-preset-${preset.toLowerCase()}`}
                    onClick={() => setCameraPreset(preset)}
                    className={`rounded-lg px-2.5 py-1 text-[11px] font-semibold border ${
                      cameraPreset === preset
                        ? "border-[#2384B8] bg-[#176188] text-white"
                        : "border-[#D9E7EF] bg-white text-[#173C55] hover:bg-[#F5FAFE]"
                    }`}
                  >
                    {preset === "LEFT" ? "Patient L" : preset === "RIGHT" ? "Patient R" : preset}
                  </button>
                ))}
                <button
                  type="button"
                  disabled={!activeRegionId}
                  onClick={() => setCameraPreset("FOCUS")}
                  className="inline-flex items-center gap-1 rounded-lg border border-[#D9E7EF] bg-white px-2.5 py-1 text-[11px] font-semibold text-[#173C55] hover:bg-[#F5FAFE] disabled:opacity-40"
                >
                  <Focus className="h-3 w-3" /> Focus
                </button>
                <button
                  type="button"
                  onClick={() => setCameraPreset("RESET")}
                  className="inline-flex items-center gap-1 rounded-lg border border-[#D9E7EF] bg-white px-2.5 py-1 text-[11px] font-semibold text-[#4D6879] hover:bg-[#F5FAFE]"
                >
                  <RotateCcw className="h-3 w-3" /> Reset
                </button>
              </div>

              <button
                type="button"
                data-testid="toggle-2d-fallback-btn"
                onClick={() => setFallback2DMode(!fallback2DMode)}
                className={`inline-flex items-center gap-1 rounded-lg border px-2.5 py-1 text-[11px] font-semibold ${
                  fallback2DMode
                    ? "border-[#2384B8] bg-[#E8F4FC] text-[#173C55]"
                    : "border-[#D9E7EF] bg-white text-[#4D6879]"
                }`}
              >
                <Eye className="h-3.5 w-3.5" />
                <span>{fallback2DMode ? "Switch to 3D View" : "2D Map & Region List"}</span>
              </button>
            </div>

            <div className="rounded-xl border border-[#D9E7EF] bg-[#F5FAFE] px-3 py-1.5 text-[11px] font-medium text-[#173C55] flex items-center justify-between gap-2">
              <span>{getViewerLateralityCaption(cameraPreset)}</span>
              <span className="text-[#4D6879]">Hover = Inspect · Click = Select · Shift+Click = Multi-Region</span>
            </div>

            {fallback2DMode || qualityTier === "2D_FALLBACK" ? (
              <AnatomyFallback2D />
            ) : (
              <BodyMapCanvas />
            )}

            <section className="hospital-card p-3.5 space-y-2.5" data-testid="anatomy-layer-controls">
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-1.5 text-xs font-bold text-[#173C55]">
                  <Layers className="h-4 w-4 text-[#2384B8]" /> Anatomical Layer Visualization
                </div>
                <span className="text-[10px] text-[#4D6879]">
                  BodyParts3D DBCLS (CC-BY-SA-2.1-JP) + MakeHuman Surface (CC0-1.0)
                </span>
              </div>

              <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                {LAYER_LABELS.map((layer) => {
                  const enabled = activeLayers[layer.id];
                  const opVal = Math.round(layerOpacity[layer.id] * 100);
                  return (
                    <div
                      key={layer.id}
                      className={`rounded-xl border p-2.5 text-xs ${
                        enabled ? "border-[#2384B8] bg-[#F5FAFE]" : "border-[#D9E7EF] bg-white"
                      }`}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <label className="flex items-center gap-2 font-semibold text-[#173C55] cursor-pointer">
                          <input
                            type="checkbox"
                            checked={enabled}
                            data-testid={`layer-toggle-${layer.id}`}
                            onChange={() => toggleLayer(layer.id)}
                            className="accent-[#2384B8]"
                          />
                          <span>{layer.title}</span>
                        </label>
                        <span className="rounded bg-white px-1.5 py-0.5 text-[10px] font-medium text-[#4D6879] border border-[#D9E7EF]">
                          {layer.license}
                        </span>
                      </div>
                      <div className="mt-1.5 flex items-center gap-2 text-[10px] text-[#4D6879]">
                        <span>Opacity</span>
                        <input
                          type="range"
                          min={10}
                          max={100}
                          step={5}
                          disabled={!enabled}
                          aria-label={`${layer.id} layer opacity`}
                          data-testid={`layer-opacity-${layer.id}`}
                          value={opVal}
                          onChange={(e) => setLayerOpacity(layer.id, Number(e.target.value) / 100)}
                          className="flex-1 accent-[#2384B8]"
                        />
                        <span className="w-8 text-right font-mono">{opVal}%</span>
                      </div>
                    </div>
                  );
                })}
              </div>

              <p className="text-[11px] text-[#4D6879] flex items-start gap-1.5">
                <Info className="mt-0.5 h-3.5 w-3.5 text-[#2384B8] shrink-0" />
                <span>
                  Internal skeletal, muscular, and organ subsets are spatial reference overlays only and do not imply
                  specific organ pathology without clinician evaluation.
                </span>
              </p>
            </section>

            {!(fallback2DMode || qualityTier === "2D_FALLBACK") && (
              <details className="hospital-card p-3 text-xs">
                <summary className="cursor-pointer font-semibold text-[#173C55]">
                  Keyboard-Accessible Region Directory &amp; Granular Limitations ({catalog?.region_count ?? 66} Regions)
                </summary>
                <div className="mt-3">
                  <AnatomyFallback2D />
                </div>
              </details>
            )}
          </div>

          <div className="lg:col-span-5 space-y-3">
            <SymptomLocalizationPanel
              sessionActive={sessionActive}
              busy={requestPending}
              validationMessage={validationMsg}
              onSubmitObservation={handleStageObservation}
            />

            {!activeSafety.escalation_required && (
              <PendingProposalsPanel
                proposals={pendingProposals}
                busy={requestPending}
                onSubmitActions={async (items) => {
                  await confirmProposalsViaBackend(items, "PROCESS_ITEMS");
                }}
                onConfirmAll={async () => {
                  await confirmProposalsViaBackend([], "CONFIRM_ALL");
                }}
                onRejectAll={async () => {
                  await confirmProposalsViaBackend([], "REJECT_ALL");
                }}
              />
            )}

            <ConfirmedObservationsPanel
              ledger={ledger}
              unsupportedObservations={spatialObservations.filter((s) => s.confirmation_status === "UNSUPPORTED")}
              rejectedObservations={dialogueState?.rejected_observations}
              busy={requestPending}
              onStageCorrection={async (eid, newStatus) => {
                await confirmProposalsViaBackend(
                  [{ action: "CORRECT", evidence_id: eid, presence_status: newStatus, reason: "body_map_notes_correction" }],
                  "PROCESS_ITEMS",
                );
              }}
            />

            <div className="rounded-xl border border-[#D9E7EF] bg-white p-3 text-[11px] text-[#4D6879] flex items-center gap-2">
              <ShieldCheck className="h-4 w-4 text-[#276E57] shrink-0" />
              <span>All anatomical localizations remain strictly local inside your offline SympAkin session.</span>
            </div>
          </div>
        </div>
      </div>
    </AppShell>
  );
};
