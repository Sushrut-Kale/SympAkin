import React, { Suspense, useEffect, useMemo, useRef, useState } from "react";
import { Canvas, useFrame, useThree } from "@react-three/fiber";
import { ContactShadows, Environment, OrbitControls } from "@react-three/drei";
import type { OrbitControls as OrbitControlsImpl } from "three-stdlib";
import * as THREE from "three";
import { PatientAnatomyModel } from "@/three/characters/PatientAnatomyModel";
import { ANATOMY_CAMERA_PRESETS } from "@/features/anatomy/regionRegistry";
import { useAnatomyStore } from "@/stores/anatomyStore";
import { usePreferencesStore } from "@/stores/preferencesStore";
import {
  AdaptiveQualityGovernor,
  QualityPresetSettings,
  getQualityPreset,
  resolveQualityTier,
} from "@/three/performance/PerformanceController";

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
      const look = new THREE.Vector3(f[0], f[1], f[2]);
      const dirZ = f[2] < -0.02 ? -0.95 : 0.95;
      const pos = new THREE.Vector3(f[0] * 1.4, Math.max(0.25, f[1] + 0.06), dirZ);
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
      target={[0, 0.92, 0]}
      minDistance={0.75}
      maxDistance={3.9}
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
      w.__SYMPAKIN_PERF__ = payload;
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
  const prefTier = usePreferencesStore((s) => s.graphicsQuality);
  const reducedMotion = usePreferencesStore((s) => s.reducedMotion);
  const activeTier = useMemo(() => resolveQualityTier(prefTier, reducedMotion), [prefTier, reducedMotion]);
  const [governedQuality, setGovernedQuality] = useState<QualityPresetSettings>(() => getQualityPreset(activeTier));
  const [contextLost, setContextLost] = useState(false);

  useEffect(() => {
    setGovernedQuality(getQualityPreset(activeTier));
  }, [activeTier]);

  const governorRef = useRef<AdaptiveQualityGovernor | null>(null);
  useEffect(() => {
    governorRef.current = new AdaptiveQualityGovernor(activeTier);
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
      className={`relative w-full overflow-hidden rounded-2xl border border-[#D9E7EF] bg-gradient-to-b from-[#F4FAFE] to-[#E6F2FA] ${
        compact ? "h-[360px]" : "h-[560px]"
      }`}
    >
      <Canvas
        shadows={governedQuality.shadows}
        dpr={governedQuality.dpr}
        camera={{ position: [0.0, 1.02, 2.35], fov: 38, near: 0.1, far: 25 }}
        gl={{ antialias: governedQuality.antialias, powerPreference: "high-performance", alpha: false }}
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
        <ambientLight intensity={0.72} color="#F7FBFF" />
        <directionalLight
          position={[2.2, 3.2, 2.4]}
          intensity={1.1}
          color="#FFFFFF"
          castShadow={governedQuality.shadows}
          shadow-mapSize={[governedQuality.shadowMapSize, governedQuality.shadowMapSize]}
        />
        <directionalLight position={[-2.2, 1.8, -1.6]} intensity={0.55} color="#CBE5F6" />

        <Environment preset="studio" frames={1} />
        <AnatomyLoadingFloor />

        <Suspense fallback={null}>
          <PatientAnatomyModel quality={governedQuality} />
          {governedQuality.contactShadows && (
            <ContactShadows position={[0, 0.001, 0]} opacity={0.28} scale={2.8} blur={2.1} far={1.8} />
          )}
        </Suspense>

        <CameraRigController />
        <AnatomyTelemetryProbe tier={activeTier} />
      </Canvas>
    </div>
  );
};
