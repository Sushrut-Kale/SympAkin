import React, { Suspense, useCallback, useEffect, useRef, useState } from "react";
import { Canvas, useFrame, useThree } from "@react-three/fiber";
import * as THREE from "three";
import { DoctorCharacter } from "@/three/characters/DoctorCharacter";
import { ConsultationRoom } from "@/three/environments/ConsultationRoom";
import { HospitalLighting } from "@/three/lighting/HospitalLighting";
import { ConsultationCameraRig } from "@/three/cameras/ConsultationCameraRig";
import {
  AdaptiveQualityGovernor,
  QUALITY_PRESETS,
  RuntimePerfSample,
  detectWebGLSupport,
} from "@/three/performance/PerformanceController";
import { DOCTOR_STATE_CLIP_MAP, DoctorAnimationState } from "@/three/animation/DoctorStateMachine";
import { usePreferencesStore } from "@/stores/preferencesStore";
import { useCameraStore, CAMERA_PRESETS, CameraPresetId } from "@/stores/cameraStore";
import { useDoctorAnimationStore } from "@/stores/doctorAnimationStore";
import { ErrorBoundary } from "@/components/ErrorBoundary";
import { Activity, Camera, Maximize2, Minimize2, RotateCcw, Sparkles } from "lucide-react";

interface TelemetryProbeProps {
  onTelemetry: (sample: RuntimePerfSample) => void;
}

const TelemetryProbe: React.FC<TelemetryProbeProps> = ({ onTelemetry }) => {
  const { gl } = useThree();
  const qualityMode = usePreferencesStore((s) => s.qualityMode);
  const resolvedTier = usePreferencesStore((s) => s.resolvedQualityTier);
  const setResolvedTier = usePreferencesStore((s) => s.setResolvedQualityTier);
  const [governor] = useState(() => new AdaptiveQualityGovernor());
  const lastEmitRef = useRef(0);

  useEffect(() => {
    governor.reset();
    if (typeof window !== "undefined") {
      (window as unknown as Record<string, unknown>).__SYMPAKIN_PERF__ = null;
    }
  }, [governor, resolvedTier]);

  useFrame((_, delta) => {
    governor.recordFrameDelta(delta * 1000);
    const now = performance.now();
    if (now - lastEmitRef.current >= 550) {
      lastEmitRef.current = now;
      const metrics = governor.getMetrics();
      const info = gl.info;
      const sample: RuntimePerfSample = {
        fps: metrics.fps,
        frameTimeMs: metrics.meanMs,
        p95FrameTimeMs: metrics.p95Ms,
        drawCalls: info.render.calls,
        triangles: info.render.triangles,
        textures: info.memory.textures,
        geometries: info.memory.geometries,
      };
      onTelemetry(sample);
      const nextTier = governor.maybeAdjustQuality(qualityMode, resolvedTier, now);
      if (nextTier !== resolvedTier) {
        setResolvedTier(nextTier);
      }
      if (typeof window !== "undefined") {
        (window as unknown as Record<string, unknown>).__SYMPAKIN_PERF__ = sample;
      }
    }
  });

  return null;
};

interface ConsultationCanvasProps {
  doctorState: DoctorAnimationState;
  confirmedCount: number;
  pendingCount: number;
  bodyMapOpen?: boolean;
  summaryViewOpen?: boolean;
  clarificationActive?: boolean;
  isSafetyAlert?: boolean;
  isPaused?: boolean;
  isSessionEnded?: boolean;
  onSelectTablet?: () => void;
}

export const ConsultationCanvas: React.FC<ConsultationCanvasProps> = ({
  doctorState,
  confirmedCount,
  pendingCount,
  bodyMapOpen = false,
  summaryViewOpen = false,
  clarificationActive = false,
  isSafetyAlert = false,
  isPaused = false,
  isSessionEnded = false,
  onSelectTablet,
}) => {
  const qualityMode = usePreferencesStore((s) => s.qualityMode);
  const resolvedTier = usePreferencesStore((s) => s.resolvedQualityTier);
  const setQualityMode = usePreferencesStore((s) => s.setQualityMode);
  const reducedMotion = usePreferencesStore((s) => s.reducedMotion);
  const setReducedMotion = usePreferencesStore((s) => s.setReducedMotion);
  const preset = useCameraStore((s) => s.preset);
  const setPreset = useCameraStore((s) => s.setPreset);
  const fullscreen = useCameraStore((s) => s.fullscreenViewport);
  const setFullscreen = useCameraStore((s) => s.setFullscreenViewport);
  const resetView = useCameraStore((s) => s.resetView);
  const setAssetStatus = useDoctorAnimationStore((s) => s.setAssetStatus);
  const assetStatus = useDoctorAnimationStore((s) => s.assetStatus);

  const [webglOk, setWebglOk] = useState<boolean>(() => detectWebGLSupport());
  const [contextLost, setContextLost] = useState(false);
  const [doctorMounted, setDoctorMounted] = useState(false);
  const [perf, setPerf] = useState<RuntimePerfSample | null>(null);
  const [showPerfHud, setShowPerfHud] = useState(false);
  const [glRendererLabel, setGlRendererLabel] = useState<string>("");
  const [pageHidden, setPageHidden] = useState<boolean>(
    typeof document !== "undefined" ? document.visibilityState === "hidden" : false,
  );
  useEffect(() => {
    const onVis = () => setPageHidden(document.visibilityState === "hidden");
    document.addEventListener("visibilitychange", onVis);
    return () => document.removeEventListener("visibilitychange", onVis);
  }, []);
  const isSoftwareGl = /swiftshader|llvmpipe|software/i.test(glRendererLabel);
  const activeTier = !webglOk || contextLost || qualityMode === "2D_FALLBACK" ? "2D_FALLBACK" : resolvedTier;
  const basePreset = QUALITY_PRESETS[activeTier];
  // V8.1 software rendering protection: bounded DPR, shadows disabled, reduced animation cadence
  const qualityPreset = isSoftwareGl
    ? { ...basePreset, dpr: [0.75, 0.85] as [number, number], shadows: false, animationHz: 20 as const }
    : basePreset;
  const activityLabel = DOCTOR_STATE_CLIP_MAP[doctorState]?.activityLabel ?? "Ready";

  const handleFallback = useCallback(
    (reason: string) => {
      setAssetStatus("FALLBACK_2D", reason);
      setWebglOk(false);
    },
    [setAssetStatus],
  );

  useEffect(() => {
    if (activeTier === "2D_FALLBACK") {
      setAssetStatus("FALLBACK_2D", qualityMode === "2D_FALLBACK" ? "User selected 2D Fallback" : "WebGL unavailable");
    }
  }, [activeTier, qualityMode, setAssetStatus]);

  useEffect(() => {
    return () => {
      setAssetStatus("LOADING", "Consultation viewport unmounted");
    };
  }, [setAssetStatus]);

  const cameraButtons = (
    <div className="flex flex-wrap items-center gap-1 rounded-xl border border-[#DCE8F0] bg-white/95 px-1.5 py-0.5 shadow-xs">
      {(Object.keys(CAMERA_PRESETS) as CameraPresetId[]).map((cid) => (
        <button
          key={cid}
          type="button"
          onClick={() => setPreset(cid)}
          disabled={activeTier === "2D_FALLBACK"}
          className={`whitespace-nowrap rounded-full px-2 py-0.5 text-[10.5px] font-medium transition ${
            preset === cid
              ? "bg-[#398DC5] text-white"
              : "text-[#183247] hover:bg-[#E1EFF8] disabled:opacity-45"
          }`}
        >
          {CAMERA_PRESETS[cid].label.replace("Consultation ", "").replace("Patient ", "")}
        </button>
      ))}
      <button
        type="button"
        onClick={resetView}
        title="Reset camera view"
        aria-label="Reset camera view"
        className="rounded-full p-1 text-[#183247] hover:bg-[#E1EFF8]"
      >
        <RotateCcw className="h-3.5 w-3.5" />
      </button>
      <button
        type="button"
        onClick={() => setReducedMotion(!reducedMotion)}
        aria-pressed={reducedMotion}
        className={`inline-flex whitespace-nowrap items-center gap-1 rounded-full px-2 py-0.5 text-[10.5px] font-medium ${
          reducedMotion ? "bg-[#183247] text-white" : "text-[#516575] hover:bg-[#E1EFF8]"
        }`}
      >
        <Sparkles className="h-3 w-3" />
        <span>{reducedMotion ? "Reduced" : "Motion"}</span>
      </button>
      <button
        type="button"
        onClick={() => setFullscreen(!fullscreen)}
        aria-label={fullscreen ? "Exit expanded viewport" : "Expand 3D viewport"}
        className="rounded-full p-1 text-[#183247] hover:bg-[#E1EFF8]"
      >
        {fullscreen ? <Minimize2 className="h-3.5 w-3.5" /> : <Maximize2 className="h-3.5 w-3.5" />}
      </button>
    </div>
  );

  return (
    <div className="space-y-1.5">
      {/* V7.1 VIS_05 fix: Keep desktop camera toolbar cleanly ABOVE the 3D viewport so it never overlaps the wall plaque */}
      <div className="hidden md:flex flex-wrap items-center justify-between gap-1.5 px-0.5">
        <div
          data-testid="doctor-activity-badge"
          data-doctor-state={doctorState}
          data-asset-status={activeTier === "2D_FALLBACK" ? "FALLBACK_2D" : doctorMounted ? "READY" : "LOADING"}
          className="inline-flex items-center gap-1.5 rounded-full border border-[#DCE8F0] bg-white px-2.5 py-1 text-[11px] font-medium text-[#183247] shadow-xs whitespace-nowrap"
        >
          <span
            className={`h-2 w-2 shrink-0 rounded-full ${
              isSafetyAlert
                ? "bg-[#B42318]"
                : doctorState === "PROCESSING" || doctorState === "NOTE_TAKING"
                  ? "bg-[#398DC5]"
                  : "bg-[#1E6B52]"
            }`}
            aria-hidden="true"
          />
          <span className="font-semibold">AI Doctor:</span>
          <span>{activityLabel}</span>
        </div>
        {cameraButtons}
      </div>
      <div
        data-testid="consultation-viewport"
        className={`relative flex flex-col overflow-hidden rounded-xl border border-[#DCE8F0] bg-[#F1F7FC] ${
          fullscreen ? "fixed inset-4 z-40 shadow-2xl" : "h-[360px] md:h-[440px] lg:h-[520px]"
        }`}
      >
        {/* Top Viewport HUD: compact state badge only (zero wall-plaque overlap at 1440px!) */}
        <div className="pointer-events-none absolute inset-x-3 top-2.5 z-10 flex items-start justify-between gap-2">
          <div
            data-testid="doctor-activity-badge-mobile"
            data-doctor-state={doctorState}
            data-asset-status={activeTier === "2D_FALLBACK" ? "FALLBACK_2D" : doctorMounted ? "READY" : "LOADING"}
            className="pointer-events-auto inline-flex md:hidden max-w-[280px] items-center gap-1.5 rounded-full border border-[#DCE8F0] bg-white/95 px-2.5 py-1 text-[11px] font-medium text-[#183247] shadow-xs whitespace-nowrap"
          >
            <span
              className={`h-2 w-2 shrink-0 rounded-full ${
                isSafetyAlert
                  ? "bg-[#B42318]"
                  : doctorState === "PROCESSING" || doctorState === "NOTE_TAKING"
                    ? "bg-[#398DC5]"
                    : "bg-[#1E6B52]"
              }`}
              aria-hidden="true"
            />
            <span className="shrink-0 font-semibold">AI Doctor:</span>
            <span className="truncate">{activityLabel}</span>
          </div>
        </div>

      {/* Actual Readiness Indicator while 3D Doctor Model streams (Section 25 — zero fake percentages) */}
      {activeTier !== "2D_FALLBACK" && assetStatus === "LOADING" && (
        <div
          data-testid="doctor-loading-indicator"
          className="pointer-events-none absolute inset-x-0 top-16 z-10 flex justify-center"
        >
          <div className="rounded-full border border-[#DCE8F0] bg-white/95 px-3 py-1 text-[11px] font-medium text-[#183247] shadow-xs">
            Loading local 3D doctor assets ({activeTier})...
          </div>
        </div>
      )}

      {/* Main 3D WebGL Canvas OR Graceful Accessible 2D Fallback */}
      {activeTier === "2D_FALLBACK" ? (
        <div
          data-testid="fallback-2d-panel"
          className="flex h-full w-full flex-col items-center justify-center bg-gradient-to-b from-[#E1EFF8] to-[#F7FBFF] p-6 text-center"
        >
          <img
            src="/assets/fallback/doctor_fallback_portrait.svg"
            alt="SympAkin AI Research Assistant in clean 2D consultation view"
            className="h-56 w-auto rounded-xl border border-[#DCE8F0] bg-white p-2 shadow-xs"
          />
          <p className="mt-3 text-sm font-semibold text-[#183247]">{activityLabel}</p>
          <p className="mt-1 max-w-md text-xs text-[#516575]">
            2D accessible consultation mode is active. All adaptive questioning, evidence confirmation, and safety alerts operate normally.
          </p>
          {detectWebGLSupport() && qualityMode === "2D_FALLBACK" && (
            <button
              type="button"
              onClick={() => setQualityMode("AUTO")}
              className="mt-3 inline-flex items-center gap-1.5 rounded-lg bg-[#398DC5] px-3 py-1.5 text-xs font-semibold text-white hover:bg-[#2874A8]"
            >
              <Camera className="h-3.5 w-3.5" />
              <span>Restore 3D Consultation Room</span>
            </button>
          )}
        </div>
      ) : (
        <ErrorBoundary
          onError={(err) => handleFallback(err.message)}
          fallback={
            <div data-testid="fallback-2d-panel" className="flex h-full w-full flex-col items-center justify-center p-6 text-center">
              <img
                src="/assets/fallback/doctor_fallback_portrait.svg"
                alt="SympAkin 2D Fallback Consultation View"
                className="h-52 w-auto rounded-xl border border-[#DCE8F0] bg-white p-2"
              />
              <p className="mt-2 text-xs text-[#516575]">Recovered cleanly to 2D consultation view.</p>
            </div>
          }
        >
          <div className="h-full w-full">
            <Canvas
              frameloop={pageHidden ? "demand" : "always"}
              shadows={qualityPreset.shadows}
              dpr={qualityPreset.dpr}
              camera={{ position: CAMERA_PRESETS.PATIENT_EYE.position, fov: CAMERA_PRESETS.PATIENT_EYE.fov }}
              gl={{
                antialias: true,
                powerPreference: "high-performance",
                toneMapping: THREE.ACESFilmicToneMapping,
                toneMappingExposure: 1.05,
              }}
              onCreated={({ gl }) => {
                try {
                  const ctx = gl.getContext();
                  const dbg = ctx.getExtension("WEBGL_debug_renderer_info");
                  const r = dbg ? String(ctx.getParameter(dbg.UNMASKED_RENDERER_WEBGL)) : String(ctx.getParameter(ctx.RENDERER));
                  setGlRendererLabel(r);
                  if (typeof window !== "undefined") {
                    (window as unknown as Record<string, unknown>).__SYMPAKIN_GL_RENDERER__ = r;
                  }
                } catch {
                  setGlRendererLabel("unknown");
                }
                const canvas = gl.domElement;
                canvas.addEventListener("webglcontextlost", (e) => {
                  e.preventDefault();
                  setContextLost(true);
                });
                canvas.addEventListener("webglcontextrestored", () => {
                  setContextLost(false);
                });
              }}
            >
              <HospitalLighting quality={qualityPreset} isSafetyAlert={isSafetyAlert} />
              <ConsultationRoom
                doctorState={doctorState}
                confirmedCount={confirmedCount}
                pendingCount={pendingCount}
                onSelectTablet={onSelectTablet}
              />
              <Suspense fallback={null}>
                <DoctorCharacter
                  animationState={doctorState}
                  quality={qualityPreset}
                  confirmedCount={confirmedCount}
                  pendingCount={pendingCount}
                  bodyMapOpen={bodyMapOpen}
                  summaryViewOpen={summaryViewOpen}
                  clarificationActive={clarificationActive}
                  isSafetyAlert={isSafetyAlert}
                  isPaused={isPaused}
                  isSessionEnded={isSessionEnded}
                  onReady={() => setDoctorMounted(true)}
                />
              </Suspense>
              <ConsultationCameraRig />
              <TelemetryProbe onTelemetry={setPerf} />
            </Canvas>
          </div>
        </ErrorBoundary>
      )}

      {/* Software WebGL Protection Banner (Section 7): warns user & offers instant 2D Accessible switch */}
      {activeTier !== "2D_FALLBACK" && isSoftwareGl && (
        <div
          data-testid="software-gl-banner"
          className="pointer-events-auto absolute inset-x-3 top-12 md:top-3 z-20 flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[#F5D08A] bg-[#FFF8EB]/95 px-3 py-1.5 text-[11px] text-[#8F5B00] shadow-xs"
        >
          <span>
            <strong>Software 3D Rendering Active:</strong> Reduced graphics detail applied to protect voice &amp; reasoning responsiveness.
          </span>
          <button
            type="button"
            data-testid="switch-2d-from-sw-btn"
            onClick={() => setQualityMode("2D_FALLBACK")}
            className="rounded-lg bg-[#183247] px-2.5 py-0.5 text-[10.5px] font-semibold text-white hover:bg-[#234866]"
          >
            Switch to 2D Accessible View
          </button>
        </div>
      )}

      {/* Uncluttered Bottom Viewport Footer: compact on 360px mobile to prevent 3-line wrap */}
      <div className="pointer-events-none absolute inset-x-3 bottom-3 z-10 flex flex-wrap items-center justify-between gap-1.5 text-[11px] text-[#516575]">
        <div className="pointer-events-auto max-w-full rounded-lg border border-[#DCE8F0] bg-white/90 px-2.5 py-1 shadow-xs">
          <span className="sm:hidden block truncate max-w-[205px]">AI Research Assistant · Not a clinician</span>
          <span className="hidden sm:inline">AI Research Assistant · Visual note-taking reflects confirmed &amp; proposed evidence, not human clinician review.</span>
        </div>
        <button
          type="button"
          onClick={() => setShowPerfHud((v) => !v)}
          data-testid="perf-hud-toggle"
          title="Toggle 3D render telemetry"
          className="pointer-events-auto flex items-center gap-1.5 rounded-lg border border-[#DCE8F0] bg-white/90 px-2.5 py-1 shadow-xs hover:bg-white"
        >
          <Activity className="h-3 w-3 text-[#398DC5]" aria-hidden="true" />
          <span>Render: <strong className="text-[#183247]">{activeTier}{isSoftwareGl ? " (Software)" : ""}</strong></span>
          {showPerfHud && perf && perf.fps > 0 && (
            <span data-testid="perf-hud-fps" className="font-mono text-[10px]">
              · {perf.fps} FPS · {perf.triangles.toLocaleString()} tris
            </span>
          )}
        </button>
      </div>
      </div>
      <div className="md:hidden">{cameraButtons}</div>
    </div>
  );
};
