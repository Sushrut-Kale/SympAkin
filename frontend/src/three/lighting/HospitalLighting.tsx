import React from "react";
import { QualityPresetSettings } from "@/three/performance/PerformanceController";

interface HospitalLightingProps {
  quality: QualityPresetSettings;
  isSafetyAlert?: boolean;
}

/**
 * V6.0-C Calibrated Clinical Daylight + Soft Fill:
 * Prevents washed-out pale faces and harsh dark under-chin/eye shadows while maintaining clean white hospital atmosphere.
 */
export const HospitalLighting: React.FC<HospitalLightingProps> = ({ quality, isSafetyAlert = false }) => {
  return (
    <>
      <color attach="background" args={["#F1F7FC"]} />
      <fog attach="fog" args={["#F1F7FC", 6.0, 12]} />

      {/* Balanced hemisphere bounce light (keeps eye sockets & under-chin clean) */}
      <hemisphereLight args={["#FCFDFF", "#DAE7F0", 0.90 * quality.envIntensity]} />

      {/* Soft natural window daylight key from patient-right / upper-front */}
      <directionalLight
        position={[2.1, 3.0, 2.4]}
        intensity={1.36}
        color="#FFF9F2"
        castShadow={quality.shadows}
        shadow-mapSize={[quality.shadowMapSize, quality.shadowMapSize]}
        shadow-camera-near={0.5}
        shadow-camera-far={9}
        shadow-camera-left={-2.5}
        shadow-camera-right={2.5}
        shadow-camera-top={2.5}
        shadow-camera-bottom={-1.5}
        shadow-bias={-0.0003}
      />

      {/* Soft sky-blue clinical fill from opposite wall */}
      <directionalLight position={[-2.2, 1.9, 2.0]} intensity={0.58} color="#DCEEF9" />

      {/* Subtle warm catchlight toward doctor face for natural cornea reflections */}
      <pointLight position={[0.0, 1.48, 0.95]} intensity={0.34} distance={3.2} color="#FFFDFB" />

      {/* Subtle back rim separating hair/shoulders cleanly against background wall */}
      <directionalLight position={[0.0, 2.5, -2.3]} intensity={0.42} color="#FFFFFF" />

      {/* Subtle desk reading glow */}
      <pointLight
        position={[-0.18, 1.12, -0.05]}
        intensity={isSafetyAlert ? 0.45 : 0.25}
        distance={2.4}
        color={isSafetyAlert ? "#FDECEC" : "#FFF8EE"}
      />
    </>
  );
};
