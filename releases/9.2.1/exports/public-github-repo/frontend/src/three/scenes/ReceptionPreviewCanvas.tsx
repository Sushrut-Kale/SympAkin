import React, { useEffect, useMemo, useRef } from "react";
import { Canvas, useFrame, useThree } from "@react-three/fiber";
import * as THREE from "three";
import { detectWebGLSupport } from "@/three/performance/PerformanceController";
import { usePreferencesStore } from "@/stores/preferencesStore";

function createReceptionSignTexture(): THREE.CanvasTexture {
  const canvas = document.createElement("canvas");
  canvas.width = 512;
  canvas.height = 128;
  const ctx = canvas.getContext("2d");
  if (ctx) {
    ctx.fillStyle = "#FFFFFF";
    ctx.fillRect(0, 0, 512, 128);
    ctx.strokeStyle = "#DCE8F0";
    ctx.lineWidth = 6;
    ctx.strokeRect(3, 3, 506, 122);
    ctx.fillStyle = "#183247";
    ctx.font = "bold 26px sans-serif";
    ctx.textAlign = "center";
    ctx.fillText("SYMPAKIN MEDICAL RECEPTION", 256, 56);
    ctx.fillStyle = "#516575";
    ctx.font = "18px sans-serif";
    ctx.fillText("Private Offline Research Consultation Suite", 256, 92);
  }
  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.needsUpdate = true;
  return tex;
}

/**
 * Architectural Private Virtual Hospital Reception Environment (V6.0-C Section 8).
 * Pure WebGL signage + daylight clinic atrium (zero HTML portal DOM issues).
 */
const ReceptionAtriumGroup: React.FC = () => {
  const signTex = useMemo(() => createReceptionSignTexture(), []);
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
      signMat: new THREE.MeshStandardMaterial({ map: signTex, roughness: 0.38 }),
    };
  }, [signTex]);

  useEffect(() => {
    return () => {
      signTex.dispose();
      Object.values(mats).forEach((m) => m.dispose());
    };
  }, [mats, signTex]);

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
      {/* Hospital Header Strip + WebGL Signage */}
      <mesh position={[0, 2.46, -2.38]} material={mats.accentBlue}>
        <boxGeometry args={[2.6, 0.06, 0.03]} />
      </mesh>
      <mesh position={[0, 2.15, -2.36]} material={mats.deskWhite}>
        <boxGeometry args={[1.95, 0.44, 0.03]} />
      </mesh>
      <mesh position={[0, 2.15, -2.33]} material={mats.signMat}>
        <planeGeometry args={[1.86, 0.40]} />
      </mesh>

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
    camera.position.set(0.68, 1.44, 3.38);
    camera.lookAt(0.0, 1.28, -1.15);
  }, [camera]);

  useFrame((_, delta) => {
    if (reducedMotion) return;
    tRef.current += delta;
    camera.position.x = 0.68 + Math.sin(tRef.current * 0.22) * 0.12;
    camera.position.y = 1.44 + Math.cos(tRef.current * 0.18) * 0.03;
    camera.lookAt(0.0, 1.28, -1.15);
  });

  return null;
};

export const ReceptionPreviewCanvas: React.FC = () => {
  const qualityMode = usePreferencesStore((s) => s.qualityMode);
  const reducedMotion = usePreferencesStore((s) => s.reducedMotion);
  const canRender = qualityMode !== "2D_FALLBACK" && detectWebGLSupport();
  const lowDetail = qualityMode === "LOW";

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
      <Canvas gl={{ antialias: !lowDetail }} shadows={!lowDetail} frameloop={reducedMotion ? "demand" : "always"} camera={{ position: [0.85, 1.48, 2.75], fov: 40 }} dpr={lowDetail ? 1 : [1, 1.5]}>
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
