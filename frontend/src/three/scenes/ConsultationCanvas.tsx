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
import { Camera, Maximize2, Minimize2, RotateCcw, Sparkles } from "lucide-react";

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

  useFrame((_, delta) => {
    governor.recordFrameDelta(delta * 1000);
    const now = performance.now();
    if (now - lastEmitRef.current >= 1200) {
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
  isSafetyAlert?: boolean;
  onSelectTablet?: () => void;
}

export const ConsultationCanvas: React.FC<ConsultationCanvasProps> = ({
  doctorState,
  confirmedCount,
  pendingCount,
  isSafetyAlert = false,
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

  const [webglOk, setWebglOk] = useState<boolean>(() => detectWebGLSupport());
  const [contextLost, setContextLost] = useState(false);
  const [perf, setPerf] = useState<RuntimePerfSample | null>(null);
  const activeTier = !webglOk || contextLost || qualityMode === "2D_FALLBACK" ? "2D_FALLBACK" : resolvedTier;
  const qualityPreset = QUALITY_PRESETS[activeTier];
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

  return (
    <div
      data-testid="consultation-viewport"
      className={`relative flex flex-col overflow-hidden rounded-2xl border border-[#D9E7EF] bg-[#EEF6FC] ${
        fullscreen ? "fixed inset-4 z-40 shadow-2xl" : "h-[360px] md:h-[430px] lg:h-full lg:min-h-[500px]"
      }`}
    >
      {/* Top Floating Viewport HUD: Doctor Activity + Camera & Motion Controls */}
      <div className="pointer-events-none absolute inset-x-3 top-3 z-10 flex flex-wrap items-center justify-between gap-2">
        <div
          data-testid="doctor-activity-badge"
          data-doctor-state={doctorState}
          className="pointer-events-auto inline-flex items-center gap-2 rounded-full border border-[#D9E7EF] bg-white/95 px-3 py-1.5 text-xs font-medium text-[#173C55] shadow-sm"
        >
          <span
            className={`h-2 w-2 rounded-full ${
              isSafetyAlert
                ? "bg-[#B42318]"
                : doctorState === "PROCESSING" || doctorState === "NOTE_TAKING"
                  ? "bg-[#2384B8]"
                  : "bg-[#276E57]"
            }`}
            aria-hidden="true"
          />
          <span className="font-semibold">AI Research Doctor:</span>
          <span>{activityLabel}</span>
          <span className="hidden sm:inline text-[#4D6879]">({doctorState})</span>
        </div>

        <div className="pointer-events-auto flex flex-wrap items-center gap-1.5 rounded-full border border-[#D9E7EF] bg-white/95 px-2 py-1 shadow-sm">
          {(Object.keys(CAMERA_PRESETS) as CameraPresetId[]).map((cid) => (
            <button
              key={cid}
              type="button"
              onClick={() => setPreset(cid)}
              disabled={activeTier === "2D_FALLBACK"}
              className={`rounded-full px-2.5 py-1 text-[11px] font-medium transition ${
                preset === cid
                  ? "bg-[#2384B8] text-white"
                  : "text-[#203B4C] hover:bg-[#E8F4FC] disabled:opacity-45"
              }`}
            >
              {CAMERA_PRESETS[cid].label}
            </button>
          ))}
          <button
            type="button"
            onClick={resetView}
            title="Reset camera view"
            aria-label="Reset camera view"
            className="rounded-full p-1 text-[#203B4C] hover:bg-[#E8F4FC]"
          >
            <RotateCcw className="h-3.5 w-3.5" />
          </button>
          <button
            type="button"
            onClick={() => setReducedMotion(!reducedMotion)}
            aria-pressed={reducedMotion}
            className={`inline-flex items-center gap-1 rounded-full px-2 py-1 text-[11px] font-medium ${
              reducedMotion ? "bg-[#173C55] text-white" : "text-[#4D6879] hover:bg-[#E8F4FC]"
            }`}
          >
            <Sparkles className="h-3 w-3" />
            <span>{reducedMotion ? "Reduced Motion On" : "Motion Standard"}</span>
          </button>
          <button
            type="button"
            onClick={() => setFullscreen(!fullscreen)}
            aria-label={fullscreen ? "Exit expanded viewport" : "Expand 3D viewport"}
            className="rounded-full p-1 text-[#203B4C] hover:bg-[#E8F4FC]"
          >
            {fullscreen ? <Minimize2 className="h-3.5 w-3.5" /> : <Maximize2 className="h-3.5 w-3.5" />}
          </button>
        </div>
      </div>

      {/* Main 3D WebGL Canvas OR Graceful Accessible 2D Fallback */}
      {activeTier === "2D_FALLBACK" ? (
        <div
          data-testid="fallback-2d-panel"
          className="flex h-full w-full flex-col items-center justify-center bg-gradient-to-b from-[#E8F4FC] to-[#F5FAFE] p-6 text-center"
        >
          <img
            src="/assets/fallback/doctor_fallback_portrait.svg"
            alt="SympAkin AI Research Assistant in clean 2D consultation view"
            className="h-56 w-auto rounded-xl border border-[#D9E7EF] bg-white p-2 shadow-sm"
          />
          <p className="mt-3 text-sm font-semibold text-[#173C55]">{activityLabel}</p>
          <p className="mt-1 max-w-md text-xs text-[#4D6879]">
            2D accessible consultation mode is active. All adaptive questioning, evidence confirmation, and safety alerts operate normally.
          </p>
          {detectWebGLSupport() && qualityMode === "2D_FALLBACK" && (
            <button
              type="button"
              onClick={() => setQualityMode("AUTO")}
              className="mt-3 inline-flex items-center gap-1.5 rounded-lg bg-[#2384B8] px-3 py-1.5 text-xs font-semibold text-white hover:bg-[#1B6E9B]"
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
                className="h-52 w-auto rounded-xl border border-[#D9E7EF] bg-white p-2"
              />
              <p className="mt-2 text-xs text-[#4D6879]">Recovered cleanly to 2D consultation view.</p>
            </div>
          }
        >
          <div className="h-full w-full">
          <Canvas
            shadows={qualityPreset.shadows}
            dpr={qualityPreset.dpr}
            camera={{ position: CAMERA_PRESETS.PATIENT_EYE.position, fov: CAMERA_PRESETS.PATIENT_EYE.fov }}
            gl={{
              antialias: true,
              powerPreference: "high-performance",
              toneMapping: THREE.ACESFilmicToneMapping,
              toneMappingExposure: 1.0,
            }}
            onCreated={({ gl }) => {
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
              <DoctorCharacter animationState={doctorState} quality={qualityPreset} />
            </Suspense>
            <ConsultationCameraRig />
            <TelemetryProbe onTelemetry={setPerf} />
          </Canvas>
          </div>
        </ErrorBoundary>
      )}

      {/* Subtle Bottom Viewport Footer: Quality Tier + Research Identity Note */}
      <div className="pointer-events-none absolute inset-x-3 bottom-3 z-10 flex flex-wrap items-center justify-between gap-2 text-[11px] text-[#4D6879]">
        <div className="pointer-events-auto rounded-lg border border-[#D9E7EF] bg-white/90 px-2.5 py-1 shadow-xs">
          AI Research Assistant · Visual note-taking represents automated symptom extraction, not human clinician review.
        </div>
        <div className="pointer-events-auto flex items-center gap-2 rounded-lg border border-[#D9E7EF] bg-white/90 px-2.5 py-1 shadow-xs">
          <span>Graphics: <strong className="text-[#173C55]">{activeTier}</strong></span>
          {perf && perf.fps > 0 && (
            <span data-testid="perf-hud-fps">
              · {perf.fps} FPS · {perf.triangles.toLocaleString()} tris
            </span>
          )}
        </div>
      </div>
    </div>
  );
};
