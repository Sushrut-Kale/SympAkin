import React, { Suspense, useEffect, useMemo, useRef, useState } from "react";
import { Canvas, useFrame, useThree } from "@react-three/fiber";
import { ContactShadows, OrbitControls } from "@react-three/drei";
import type { OrbitControls as OrbitControlsImpl } from "three-stdlib";
import * as THREE from "three";
import { ErrorBoundary } from "@/components/ErrorBoundary";
import { PatientAnatomyModel } from "@/three/characters/PatientAnatomyModel";
import { ANATOMY_CAMERA_PRESETS, formatReadableStructure } from "@/features/anatomy/regionRegistry";
import { useAnatomyStore } from "@/stores/anatomyStore";
import { usePreferencesStore } from "@/stores/preferencesStore";
import { AdaptiveQualityGovernor, QUALITY_PRESETS } from "@/three/performance/PerformanceController";

interface BodyMapCanvasProps {
  compact?: boolean;
  onWebGLUnavailable?: () => void;
}

const CameraRigController: React.FC = () => {
  const controlsRef = useRef<OrbitControlsImpl | null>(null);
  const { camera } = useThree();
  const cameraPreset = useAnatomyStore((s) => s.cameraPreset);
  const cameraNonce = useAnatomyStore((s) => s.cameraNonce);
  const activeRegionId = useAnatomyStore((s) => s.activeRegionId);
  const regionsById = useAnatomyStore((s) => s.regionsById);
  const reducedMotion = usePreferencesStore((s) => s.reducedMotion);

  const animTargetPosRef = useRef<THREE.Vector3 | null>(null);
  const animLookAtRef = useRef<THREE.Vector3 | null>(null);

  useEffect(() => {
    if (cameraNonce === 0 && cameraPreset === "FRONT") return;
    if (cameraPreset === "FOCUS" && activeRegionId && regionsById[activeRegionId]) {
      const f = regionsById[activeRegionId].camera_focus ?? [0, 1.0, 0];
      const fx = f[0] ?? 0;
      const fy = f[1] ?? 1.0;
      const fz = f[2] ?? 0;
      const look = new THREE.Vector3(fx, fy, fz);
      const dirZ = fz < -0.02 ? -0.95 : 0.95;
      const pos = new THREE.Vector3(fx * 1.4, Math.max(0.25, fy + 0.06), dirZ);
      if (reducedMotion && controlsRef.current) {
        camera.position.copy(pos);
        controlsRef.current.target.copy(look);
        controlsRef.current.update();
        animTargetPosRef.current = null;
      } else {
        animLookAtRef.current = look;
        animTargetPosRef.current = pos;
      }
      return;
    }

    const cfg = ANATOMY_CAMERA_PRESETS[cameraPreset === "FOCUS" ? "FRONT" : cameraPreset];
    const pos = new THREE.Vector3(...cfg.position);
    const look = new THREE.Vector3(...cfg.target);
    if (reducedMotion && controlsRef.current) {
      camera.position.copy(pos);
      controlsRef.current.target.copy(look);
      controlsRef.current.update();
      animTargetPosRef.current = null;
    } else {
      animTargetPosRef.current = pos;
      animLookAtRef.current = look;
    }
  }, [cameraPreset, cameraNonce, activeRegionId, regionsById, reducedMotion, camera]);

  useFrame((_, delta) => {
    const controls = controlsRef.current;
    if (!controls || !animTargetPosRef.current || !animLookAtRef.current) return;
    const alpha = Math.min(1, delta * 7.5);
    camera.position.lerp(animTargetPosRef.current, alpha);
    controls.target.lerp(animLookAtRef.current, alpha);
    controls.update();
    if (camera.position.distanceTo(animTargetPosRef.current) < 0.015) {
      animTargetPosRef.current = null;
    }
  });

  return (
    <OrbitControls
      ref={controlsRef}
      makeDefault
      enableDamping
      dampingFactor={0.08}
      target={[0, 0.85, 0]}
      minDistance={0.75}
      maxDistance={4.2}
      minPolarAngle={0.22}
      maxPolarAngle={Math.PI * 0.82}
    />
  );
};

interface AnatomyTelemetryProps {
  tier: string;
}

const AnatomyTelemetryProbe: React.FC<AnatomyTelemetryProps> = ({ tier }) => {
  const { gl } = useThree();
  const accumRef = useRef(0);
  const framesRef = useRef(0);

  useFrame((_, delta) => {
    accumRef.current += delta;
    framesRef.current += 1;
    if (accumRef.current >= 0.4) {
      const fps = Math.round(framesRef.current / accumRef.current);
      const w = window as unknown as {
        __SYMPAKIN_ANATOMY_PERF__?: Record<string, unknown>;
        __SYMPAKIN_PERF__?: Record<string, unknown>;
      };
      const payload = {
        fps,
        tier,
        triangles: gl.info.render.triangles,
        calls: gl.info.render.calls,
        geometries: gl.info.memory.geometries,
        textures: gl.info.memory.textures,
        updatedAt: Date.now(),
      };
      w.__SYMPAKIN_ANATOMY_PERF__ = payload;
      accumRef.current = 0;
      framesRef.current = 0;
    }
  });
  return null;
};

const AnatomyLoadingFloor: React.FC = () => (
  <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, -0.002, 0]} receiveShadow>
    <circleGeometry args={[1.6, 48]} />
    <meshStandardMaterial color="#EAF3F9" roughness={0.85} />
  </mesh>
);

export const BodyMapCanvas: React.FC<BodyMapCanvasProps> = ({ compact = false, onWebGLUnavailable }) => {
  const qualityMode = usePreferencesStore((s) => s.qualityMode);
  const resolvedTier = usePreferencesStore((s) => s.resolvedQualityTier);
  const hoveredRegionId = useAnatomyStore((s) => s.hoveredRegionId);
  const regionsById = useAnatomyStore((s) => s.regionsById);
  const selectedStructureId = useAnatomyStore((s) => s.selectedStructureId);
  const activeTier = qualityMode === "AUTO" ? resolvedTier : qualityMode;
  const governedQuality = useMemo(() => QUALITY_PRESETS[activeTier] ?? QUALITY_PRESETS.HIGH, [activeTier]);
  const [contextLost, setContextLost] = useState(false);

  const hoverLabel = useMemo(() => {
    if (hoveredRegionId && regionsById[hoveredRegionId]) {
      const sp = regionsById[hoveredRegionId];
      return `${sp.display_name} · ${sp.ontology_concept_id ?? ""}`;
    }
    if (hoveredRegionId) {
      return hoveredRegionId.replace(/_/g, " ");
    }
    return null;
  }, [hoveredRegionId, regionsById]);

  const governorRef = useRef<AdaptiveQualityGovernor | null>(null);
  useEffect(() => {
    governorRef.current = new AdaptiveQualityGovernor();
  }, [activeTier]);

  if (contextLost) {
    return (
      <div className="flex h-full min-h-[380px] flex-col items-center justify-center rounded-2xl border border-[#D9E7EF] bg-[#F5FAFE] p-6 text-center">
        <p className="text-sm font-semibold text-[#173C55]">3D Body Map WebGL Context Paused</p>
        <p className="mt-1 text-xs text-[#4D6879]">Use the 2D Interactive Anatomy Map or reset graphics context.</p>
      </div>
    );
  }

  return (
    <div
      data-testid="body-map-3d-canvas"
      className={`relative w-full overflow-hidden rounded-xl border border-[#DCE8F0] bg-gradient-to-b from-[#F7FBFF] to-[#E8F3FA] ${
        compact ? "h-[360px]" : "h-[560px]"
      }`}
    >
      {/* Clear Non-Diagnostic Color + Label Status Legend (Section 20) */}
      <div
        data-testid="anatomy-status-legend"
        className="pointer-events-none absolute inset-x-3 bottom-2.5 z-10 flex flex-wrap items-center justify-between gap-2 text-[10px]"
      >
        <div className="pointer-events-auto flex flex-wrap items-center gap-2 rounded-lg border border-[#DCE8F0] bg-white/95 px-2.5 py-1 shadow-xs text-[#183247]">
          <span className="inline-flex items-center gap-1">
            <span className="h-2 w-2 rounded-full bg-[#398DC5]" aria-hidden="true" /> Selected
          </span>
          <span className="inline-flex items-center gap-1">
            <span className="h-2 w-2 rounded-full bg-[#D97706]" aria-hidden="true" /> Pending
          </span>
          <span className="inline-flex items-center gap-1">
            <span className="h-2 w-2 rounded-full bg-[#1E6B52]" aria-hidden="true" /> Confirmed
          </span>
          <span className="inline-flex items-center gap-1">
            <span className="h-2 w-2 rounded-full bg-[#64748B]" aria-hidden="true" /> Unsupported
          </span>
        </div>
        {selectedStructureId && (
          <div className="rounded-lg border border-[#F5D08A] bg-[#FDF7EC]/95 px-2 py-0.5 font-medium text-[#8A5E14] shadow-xs">
            Internal overlay is spatial reference only
          </div>
        )}
      </div>

      {(hoverLabel || selectedStructureId) && (
        <div className="pointer-events-none absolute inset-x-3 top-3 z-10 flex flex-col items-center gap-1">
          {hoverLabel && (
            <div className="whitespace-nowrap rounded-lg border border-[#DCE8F0] bg-white/95 px-2.5 py-1 text-[11px] font-semibold text-[#183247] shadow-sm">
              {hoverLabel}
            </div>
          )}
          {selectedStructureId && (
            <div className="whitespace-nowrap rounded-lg border border-[#398DC5] bg-[#E1EFF8]/95 px-2.5 py-0.5 text-[10px] font-semibold text-[#183247] shadow-xs">
              Structure: {formatReadableStructure(selectedStructureId)}
            </div>
          )}
        </div>
      )}
      <ErrorBoundary
        onError={() => onWebGLUnavailable?.()}
        fallback={
          <div className="flex h-full min-h-[380px] flex-col items-center justify-center rounded-2xl border border-[#D9E7EF] bg-[#F5FAFE] p-6 text-center">
            <p className="text-sm font-semibold text-[#173C55]">3D Canvas Fallback Active</p>
            <p className="mt-1 text-xs text-[#4D6879]">Use the 2D Interactive Anatomy Map while 3D resets.</p>
          </div>
        }
      >
        <div className="h-full w-full">
        <Canvas
          shadows={governedQuality.shadows}
          dpr={governedQuality.dpr}
          camera={{ position: [0.0, 0.90, 2.78], fov: 38, near: 0.1, far: 25 }}
          gl={{
            antialias: governedQuality.tier !== "LOW",
            powerPreference: "high-performance",
            toneMapping: THREE.ACESFilmicToneMapping,
            toneMappingExposure: 1.0,
            alpha: false,
          }}
          onCreated={({ gl, scene }) => {
            gl.setClearColor("#EEF6FB");
            scene.background = new THREE.Color("#EEF6FB");
            gl.domElement.addEventListener("webglcontextlost", (ev) => {
              ev.preventDefault();
              setContextLost(true);
              onWebGLUnavailable?.();
            });
          }}
        >
          <hemisphereLight args={["#F8FCFF", "#D9E7EF", governedQuality.envIntensity + 0.15]} />
          <ambientLight intensity={0.45} color="#F7FBFF" />
          <directionalLight
            position={[2.2, 3.2, 2.4]}
            intensity={1.15}
            color="#FFFFFF"
            castShadow={governedQuality.shadows}
            shadow-mapSize={[governedQuality.shadowMapSize, governedQuality.shadowMapSize]}
            shadow-bias={-0.0004}
            shadow-normalBias={0.025}
          />
          <directionalLight position={[-2.2, 1.8, -1.6]} intensity={0.65} color="#CBE5F6" />

          <AnatomyLoadingFloor />

          <Suspense fallback={null}>
            <PatientAnatomyModel quality={governedQuality} />
            {governedQuality.shadows && (
              <ContactShadows frames={1} position={[0, 0.001, 0]} opacity={0.28} scale={2.8} blur={2.1} far={1.8} />
            )}
          </Suspense>

          <CameraRigController />
          <AnatomyTelemetryProbe tier={activeTier} />
        </Canvas>
        </div>
      </ErrorBoundary>
    </div>
  );
};
