import React, { useEffect, useMemo } from "react";
import { Canvas, useThree } from "@react-three/fiber";
import * as THREE from "three";
import { detectWebGLSupport } from "@/three/performance/PerformanceController";
import { usePreferencesStore } from "@/stores/preferencesStore";

const ReceptionBackdropGroup: React.FC = () => {
  const mats = useMemo(() => {
    return {
      floor: new THREE.MeshStandardMaterial({ color: "#DFEAEE", roughness: 0.5 }),
      wall: new THREE.MeshStandardMaterial({ color: "#F8FBFE", roughness: 0.85 }),
      accent: new THREE.MeshStandardMaterial({ color: "#D6ECF9", roughness: 0.75 }),
      desk: new THREE.MeshStandardMaterial({ color: "#FFFFFF", roughness: 0.3 }),
      navy: new THREE.MeshStandardMaterial({ color: "#173C55", roughness: 0.4 }),
      sky: new THREE.MeshStandardMaterial({ color: "#65B6DF", emissive: "#65B6DF", emissiveIntensity: 0.15 }),
    };
  }, []);

  return (
    <group>
      <mesh rotation={[-Math.PI / 2, 0, 0]} material={mats.floor} receiveShadow>
        <planeGeometry args={[10, 8]} />
      </mesh>
      <mesh position={[0, 1.8, -2.5]} material={mats.wall}>
        <boxGeometry args={[10, 3.6, 0.1]} />
      </mesh>
      <mesh position={[0, 1.6, -2.42]} material={mats.accent}>
        <boxGeometry args={[4.2, 2.2, 0.04]} />
      </mesh>
      <mesh position={[0, 2.25, -2.37]} material={mats.sky}>
        <boxGeometry args={[1.6, 0.08, 0.02]} />
      </mesh>
      {/* Clean Modern Hospital Reception Desk */}
      <mesh position={[0, 0.54, -0.7]} material={mats.desk} castShadow>
        <boxGeometry args={[2.6, 1.08, 0.65]} />
      </mesh>
      <mesh position={[0, 0.54, -0.36]} material={mats.navy}>
        <boxGeometry args={[2.4, 0.86, 0.03]} />
      </mesh>
      {/* Two Clean Architectural Sky Columns */}
      <mesh position={[-2.2, 1.7, -1.6]} material={mats.desk}>
        <cylinderGeometry args={[0.16, 0.16, 3.4, 20]} />
      </mesh>
      <mesh position={[2.2, 1.7, -1.6]} material={mats.desk}>
        <cylinderGeometry args={[0.16, 0.16, 3.4, 20]} />
      </mesh>
    </group>
  );
};

const ReceptionCameraLookAt: React.FC = () => {
  const { camera } = useThree();
  useEffect(() => {
    camera.lookAt(0, 0.92, -0.75);
  }, [camera]);
  return null;
};

export const ReceptionPreviewCanvas: React.FC = () => {
  const qualityMode = usePreferencesStore((s) => s.qualityMode);
  const canRender = detectWebGLSupport() && qualityMode !== "2D_FALLBACK";

  if (!canRender) {
    return (
      <div className="flex h-full min-h-[260px] items-center justify-center rounded-2xl border border-[#D9E7EF] bg-gradient-to-br from-[#E8F4FC] to-[#FFFFFF] p-6">
        <img
          src="/assets/fallback/doctor_fallback_portrait.svg"
          alt="SympAkin Virtual Hospital Reception"
          className="h-52 w-auto"
        />
      </div>
    );
  }

  return (
    <div className="h-[280px] w-full overflow-hidden rounded-2xl border border-[#D9E7EF] bg-[#EEF6FC] lg:h-[340px]">
      <Canvas camera={{ position: [0.35, 1.38, 1.85], fov: 40 }} dpr={[1, 1.5]}>
        <color attach="background" args={["#EEF6FC"]} />
        <ReceptionCameraLookAt />
        <hemisphereLight args={["#FFFFFF", "#DCE8F0", 0.9]} />
        <directionalLight position={[2.5, 3.5, 2.5]} intensity={1.3} color="#FFFDF9" />
        <ReceptionBackdropGroup />
      </Canvas>
    </div>
  );
};
