import React from "react";
import { QualityPresetSettings } from "@/three/performance/PerformanceController";

interface HospitalLightingProps {
  quality: QualityPresetSettings;
  isSafetyAlert?: boolean;
}

/**
 * Section 23 Professional Daylight + Rim Lighting:
 * Soft medical daylight key, cool sky fill, subtle hair/coat rim, physically clamped white exposure.
 */
export const HospitalLighting: React.FC<HospitalLightingProps> = ({ quality, isSafetyAlert = false }) => {
  return (
    <>
      <color attach="background" args={["#EEF6FC"]} />
      <fog attach="fog" args={["#EEF6FC", 5.5, 11]} />

      <hemisphereLight args={["#F5FAFE", "#DCE7EF", 0.78 * quality.envIntensity]} />

      {/* Main soft window daylight key */}
      <directionalLight
        position={[2.4, 3.2, 2.2]}
        intensity={1.55}
        color="#FFFBF5"
        castShadow={quality.shadows}
        shadow-mapSize={[quality.shadowMapSize, quality.shadowMapSize]}
        shadow-camera-near={0.5}
        shadow-camera-far={9}
        shadow-camera-left={-2.5}
        shadow-camera-right={2.5}
        shadow-camera-top={2.5}
        shadow-camera-bottom={-1.5}
        shadow-bias={-0.0004}
      />

      {/* Cool hospital sky-blue fill from opposite wall */}
      <directionalLight position={[-2.2, 2.1, 1.8]} intensity={0.62} color="#CBE7F8" />

      {/* Subtle rim light separating shoulders/lab coat from background wall */}
      <directionalLight position={[0.0, 2.6, -2.4]} intensity={0.48} color="#FFFFFF" />

      {/* Subtle desk examination lamp glow */}
      <pointLight
        position={[-0.58, 1.18, 0.05]}
        intensity={isSafetyAlert ? 0.5 : 0.35}
        distance={2.6}
        color={isSafetyAlert ? "#FDECEC" : "#FFF8EE"}
      />
    </>
  );
};
