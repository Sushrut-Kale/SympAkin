import React, { useEffect, useMemo, useRef } from "react";
import { Canvas, useFrame, useThree } from "@react-three/fiber";
import { Html } from "@react-three/drei";
import * as THREE from "three";
import { detectWebGLSupport } from "@/three/performance/PerformanceController";
import { usePreferencesStore } from "@/stores/preferencesStore";

/**
 * Architectural Private Virtual Hospital Reception Environment (V6.0-C Section 8).
 * Bright daylight clinic atrium with curved sky-blue & white reception desk, glazed suite door,
 * indoor botanical planter, architectural columns, and clinical check-in kiosk.
 */
const ReceptionAtriumGroup: React.FC = () => {
  const mats = useMemo(() => {
    return {
      floor: new THREE.MeshStandardMaterial({ color: "#E9F1F6", roughness: 0.35, metalness: 0.05 }),
      wall: new THREE.MeshStandardMaterial({ color: "#F7FBFF", roughness: 0.85 }),
      softBlue: new THREE.MeshStandardMaterial({ color: "#E1EFF8", roughness: 0.70 }),
      accentBlue: new THREE.MeshStandardMaterial({ color: "#398DC5", roughness: 0.40, metalness: 0.12 }),
      deskWhite: new THREE.MeshStandardMaterial({ color: "#FFFFFF", roughness: 0.28, metalness: 0.06 }),
      woodWarm: new THREE.MeshStandardMaterial({ color: "#CBB59D", roughness: 0.58 }),
      navyTrim: new THREE.MeshStandardMaterial({ color: "#183247", roughness: 0.40, metalness: 0.20 }),
      glass: new THREE.MeshPhysicalMaterial({
        color: "#CFEBF9",
        roughness: 0.12,
        transmission: 0.55,
        transparent: true,
        opacity: 0.65,
      }),
      foliage: new THREE.MeshStandardMaterial({ color: "#3B7A67", roughness: 0.65 }),
      screenGlow: new THREE.MeshStandardMaterial({
        color: "#E1EFF8",
        emissive: "#65B6DF",
        emissiveIntensity: 0.35,
        roughness: 0.25,
      }),
    };
  }, []);

  useEffect(() => {
    return () => {
      Object.values(mats).forEach((m) => m.dispose());
    };
  }, [mats]);

  return (
    <group>
      {/* Polished Clinical Terrazzo Floor */}
      <mesh rotation={[-Math.PI / 2, 0, 0]} material={mats.floor} receiveShadow>
        <planeGeometry args={[12, 9]} />
      </mesh>

      {/* Main Back Wall + Soft Sky Feature Panel */}
      <mesh position={[0, 1.85, -2.5]} material={mats.wall} receiveShadow>
        <boxGeometry args={[12, 3.7, 0.12]} />
      </mesh>
      <mesh position={[0, 1.72, -2.42]} material={mats.softBlue}>
        <boxGeometry args={[5.2, 2.35, 0.04]} />
      </mesh>
      {/* Hospital Header Strip */}
      <mesh position={[0, 2.42, -2.38]} material={mats.accentBlue}>
        <boxGeometry args={[2.6, 0.06, 0.03]} />
      </mesh>
      <Html position={[0, 2.15, -2.35]} transform distanceFactor={3.4} center pointerEvents="none">
        <div className="rounded-lg border border-[#DCE8F0] bg-white/95 px-5 py-2 text-center shadow-sm">
          <div className="text-[12px] font-bold tracking-[0.16em] text-[#183247] uppercase">
            SympAkin Medical Reception
          </div>
          <div className="text-[9px] font-medium text-[#516575]">Private Offline Research Consultation Suite</div>
        </div>
      </Html>

      {/* Consultation Room Frosted Glass Partition on Right */}
      <group position={[2.25, 0, -1.35]}>
        <mesh position={[0, 1.35, 0]} material={mats.glass}>
          <boxGeometry args={[1.6, 2.5, 0.04]} />
        </mesh>
        <mesh position={[-0.82, 1.35, 0]} material={mats.navyTrim}>
          <boxGeometry args={[0.05, 2.54, 0.06]} />
        </mesh>
        <mesh position={[0.82, 1.35, 0]} material={mats.navyTrim}>
          <boxGeometry args={[0.05, 2.54, 0.06]} />
        </mesh>
      </group>

      {/* Modern Sculpted Reception Desk */}
      <group position={[-0.15, 0, -0.55]}>
        <mesh position={[0, 0.50, 0]} material={mats.deskWhite} castShadow receiveShadow>
          <boxGeometry args={[2.55, 1.00, 0.68]} />
        </mesh>
        <mesh position={[0, 0.99, 0.02]} material={mats.woodWarm} castShadow>
          <boxGeometry args={[2.62, 0.05, 0.74]} />
        </mesh>
        {/* Crisp front acoustic slat panel */}
        <mesh position={[0, 0.44, 0.35]} material={mats.softBlue}>
          <boxGeometry args={[2.32, 0.76, 0.03]} />
        </mesh>
        <mesh position={[0, 0.44, 0.37]} material={mats.accentBlue}>
          <boxGeometry args={[0.48, 0.04, 0.02]} />
        </mesh>

        {/* Check-in Monitor & Tablet on Reception Counter */}
        <group position={[0.55, 1.02, -0.05]} rotation={[0, -0.22, 0]}>
          <mesh position={[0, 0.17, 0]} material={mats.navyTrim}>
            <boxGeometry args={[0.48, 0.30, 0.025]} />
          </mesh>
          <mesh position={[0, 0.17, 0.015]} material={mats.screenGlow}>
            <planeGeometry args={[0.44, 0.26]} />
          </mesh>
          <mesh position={[0, 0.02, 0]} material={mats.navyTrim}>
            <boxGeometry args={[0.16, 0.02, 0.12]} />
          </mesh>
        </group>
      </group>

      {/* Architectural Columns */}
      <mesh position={[-2.5, 1.8, -1.7]} material={mats.deskWhite} castShadow>
        <cylinderGeometry args={[0.15, 0.15, 3.6, 24]} />
      </mesh>
      <mesh position={[3.15, 1.8, -1.7]} material={mats.deskWhite} castShadow>
        <cylinderGeometry args={[0.15, 0.15, 3.6, 24]} />
      </mesh>

      {/* Indoor Hospital Waiting Planter */}
      <group position={[-1.95, 0, -0.85]}>
        <mesh position={[0, 0.22, 0]} material={mats.deskWhite} castShadow>
          <cylinderGeometry args={[0.20, 0.16, 0.44, 18]} />
        </mesh>
        <mesh position={[0, 0.56, 0]} material={mats.foliage} castShadow>
          <dodecahedronGeometry args={[0.26, 1]} />
        </mesh>
        <mesh position={[0.12, 0.68, 0.05]} material={mats.foliage} castShadow>
          <dodecahedronGeometry args={[0.16, 1]} />
        </mesh>
      </group>
    </group>
  );
};

const ReceptionCameraRig: React.FC<{ reducedMotion: boolean }> = ({ reducedMotion }) => {
  const { camera } = useThree();
  const tRef = useRef(0);

  useEffect(() => {
    camera.position.set(0.85, 1.48, 2.75);
    camera.lookAt(0.0, 1.15, -1.0);
  }, [camera]);

  useFrame((_, delta) => {
    if (reducedMotion) return;
    tRef.current += delta;
    camera.position.x = 0.85 + Math.sin(tRef.current * 0.22) * 0.14;
    camera.position.y = 1.48 + Math.cos(tRef.current * 0.18) * 0.04;
    camera.lookAt(0.0, 1.15, -1.0);
  });

  return null;
};

export const ReceptionPreviewCanvas: React.FC = () => {
  const qualityMode = usePreferencesStore((s) => s.qualityMode);
  const reducedMotion = usePreferencesStore((s) => s.reducedMotion);
  const canRender = detectWebGLSupport() && qualityMode !== "2D_FALLBACK";

  if (!canRender) {
    return (
      <div
        data-testid="reception-fallback-preview"
        className="flex h-full min-h-[280px] items-center justify-center rounded-xl border border-[#DCE8F0] bg-gradient-to-br from-[#E1EFF8] to-[#FFFFFF] p-6"
      >
        <img
          src="/assets/fallback/doctor_fallback_portrait.svg"
          alt="SympAkin Virtual Hospital Reception"
          className="h-52 w-auto"
        />
      </div>
    );
  }

  return (
    <div
      data-testid="reception-3d-preview"
      className="h-[290px] w-full overflow-hidden rounded-xl border border-[#DCE8F0] bg-[#EEF6FC] lg:h-[360px]"
    >
      <Canvas shadows camera={{ position: [0.85, 1.48, 2.75], fov: 40 }} dpr={[1, 1.5]}>
        <color attach="background" args={["#EEF6FC"]} />
        <ReceptionCameraRig reducedMotion={reducedMotion} />
        <hemisphereLight args={["#FFFFFF", "#DCE8F0", 0.92]} />
        <directionalLight position={[2.8, 3.8, 2.6]} intensity={1.35} color="#FFFDF8" castShadow shadow-mapSize={[512, 512]} />
        <directionalLight position={[-2.2, 2.0, 1.8]} intensity={0.45} color="#CBE7F8" />
        <ReceptionAtriumGroup />
      </Canvas>
    </div>
  );
};
