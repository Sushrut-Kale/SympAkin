import React, { useEffect, useRef } from "react";
import { OrbitControls } from "@react-three/drei";
import { useFrame, useThree } from "@react-three/fiber";
import * as THREE from "three";
import { CAMERA_PRESETS, useCameraStore } from "@/stores/cameraStore";
import { usePreferencesStore } from "@/stores/preferencesStore";
import type { OrbitControls as OrbitControlsImpl } from "three-stdlib";

/**
 * Section 24 Bounded Interactive Camera Controller:
 * Smooth transitions across Patient Eye / Doctor Focus / Room Wide / Tablet Focus,
 * clamped inside consultation room walls so camera never clips through furniture or doctor.
 */
export const ConsultationCameraRig: React.FC = () => {
  const { camera } = useThree();
  const controlsRef = useRef<OrbitControlsImpl | null>(null);
  const preset = useCameraStore((s) => s.preset);
  const resetCounter = useCameraStore((s) => s.resetCounter);
  const reducedMotion = usePreferencesStore((s) => s.reducedMotion);

  const desiredPos = useRef(new THREE.Vector3(...CAMERA_PRESETS.PATIENT_EYE.position));
  const desiredTarget = useRef(new THREE.Vector3(...CAMERA_PRESETS.PATIENT_EYE.target));
  const transitioning = useRef(false);

  useEffect(() => {
    const cfg = CAMERA_PRESETS[preset];
    desiredPos.current.set(...cfg.position);
    desiredTarget.current.set(...cfg.target);
    if (camera instanceof THREE.PerspectiveCamera) {
      camera.fov = cfg.fov;
      camera.updateProjectionMatrix();
    }
    if (reducedMotion) {
      camera.position.copy(desiredPos.current);
      if (controlsRef.current) {
        controlsRef.current.target.copy(desiredTarget.current);
        controlsRef.current.update();
      }
      transitioning.current = false;
    } else {
      transitioning.current = true;
    }
  }, [preset, resetCounter, camera, reducedMotion]);

  useFrame((_, delta) => {
    if (!controlsRef.current) return;
    if (transitioning.current) {
      const alpha = Math.min(1, delta * 5.2);
      camera.position.lerp(desiredPos.current, alpha);
      controlsRef.current.target.lerp(desiredTarget.current, alpha);
      if (
        camera.position.distanceTo(desiredPos.current) < 0.015 &&
        controlsRef.current.target.distanceTo(desiredTarget.current) < 0.015
      ) {
        camera.position.copy(desiredPos.current);
        controlsRef.current.target.copy(desiredTarget.current);
        transitioning.current = false;
      }
    }
    // Clamp camera safely inside consultation room walls (prevents wall/desk penetration)
    camera.position.x = THREE.MathUtils.clamp(camera.position.x, -2.15, 2.15);
    camera.position.y = THREE.MathUtils.clamp(camera.position.y, 0.92, 2.25);
    camera.position.z = THREE.MathUtils.clamp(camera.position.z, 0.55, 2.85);
    controlsRef.current.update();
  });

  return (
    <OrbitControls
      ref={controlsRef}
      makeDefault
      enableDamping={!reducedMotion}
      dampingFactor={0.08}
      enablePan={false}
      minDistance={0.85}
      maxDistance={3.15}
      minPolarAngle={Math.PI * 0.25}
      maxPolarAngle={Math.PI * 0.54}
      minAzimuthAngle={-Math.PI * 0.32}
      maxAzimuthAngle={Math.PI * 0.32}
      onStart={() => {
        transitioning.current = false;
      }}
    />
  );
};
