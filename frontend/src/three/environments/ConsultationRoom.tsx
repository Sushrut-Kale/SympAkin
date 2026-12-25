import React, { useMemo } from "react";
import { Html } from "@react-three/drei";
import * as THREE from "three";
import { DoctorAnimationState } from "@/three/animation/DoctorStateMachine";
import { useCameraStore } from "@/stores/cameraStore";

interface ConsultationRoomProps {
  doctorState: DoctorAnimationState;
  confirmedCount: number;
  pendingCount: number;
  onSelectTablet?: () => void;
  onSelectDoctor?: () => void;
}

/**
 * Section 21 Modern Hospital Consultation Room:
 * Bright hospital white walls, soft sky-blue accent paneling, clinical desk, monitor,
 * interactive medical tablet, storage cabinetry, window daylight frame, clean wood-grain flooring.
 */
export const ConsultationRoom: React.FC<ConsultationRoomProps> = ({
  doctorState,
  confirmedCount,
  pendingCount,
  onSelectTablet,
  onSelectDoctor,
}) => {
  const setPreset = useCameraStore((s) => s.setPreset);

  const materials = useMemo(() => {
    const wall = new THREE.MeshStandardMaterial({ color: "#F8FBFE", roughness: 0.88, metalness: 0.02 });
    const accentWall = new THREE.MeshStandardMaterial({ color: "#E1EFF8", roughness: 0.82, metalness: 0.04 });
    const floor = new THREE.MeshStandardMaterial({ color: "#DDE7EE", roughness: 0.65, metalness: 0.05 });
    const deskTop = new THREE.MeshStandardMaterial({ color: "#FFFFFF", roughness: 0.38, metalness: 0.08 });
    const deskWood = new THREE.MeshStandardMaterial({ color: "#D6DEE5", roughness: 0.52, metalness: 0.1 });
    const metal = new THREE.MeshStandardMaterial({ color: "#9BB0C1", roughness: 0.28, metalness: 0.72 });
    const darkSlate = new THREE.MeshStandardMaterial({ color: "#173C55", roughness: 0.35, metalness: 0.25 });
    const cabinetWhite = new THREE.MeshStandardMaterial({ color: "#F1F7FB", roughness: 0.45, metalness: 0.08 });
    const skyGlass = new THREE.MeshStandardMaterial({
      color: "#CFEBF9",
      emissive: "#E8F4FC",
      emissiveIntensity: 0.45,
      roughness: 0.15,
      metalness: 0.1,
    });
    const screenGlow = new THREE.MeshStandardMaterial({
      color: "#E8F4FC",
      emissive: doctorState === "SAFETY_ALERT" ? "#FEE4E2" : "#BFE3F7",
      emissiveIntensity: 0.42,
      roughness: 0.22,
    });
    return { wall, accentWall, floor, deskTop, deskWood, metal, darkSlate, cabinetWhite, skyGlass, screenGlow };
  }, [doctorState]);

  return (
    <group name="HospitalConsultationRoom">
      {/* Floor */}
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0, 0]} receiveShadow material={materials.floor}>
        <planeGeometry args={[8.5, 7.5]} />
      </mesh>

      {/* Back wall + Soft Sky Blue Architectural Feature Panel */}
      <mesh position={[0, 1.75, -2.1]} receiveShadow material={materials.wall}>
        <boxGeometry args={[8.5, 3.6, 0.12]} />
      </mesh>
      <mesh position={[0, 1.65, -2.03]} receiveShadow material={materials.accentWall}>
        <boxGeometry args={[2.9, 2.35, 0.04]} />
      </mesh>

      {/* Subtle SympAkin Medical Research Wall Plaque */}
      <mesh position={[0, 2.15, -1.99]} material={materials.cabinetWhite}>
        <boxGeometry args={[1.45, 0.34, 0.03]} />
      </mesh>
      <Html position={[0, 2.15, -1.96]} transform distanceFactor={2.6} zIndexRange={[1, 10]} center pointerEvents="none">
        <div className="rounded-lg border border-[#D9E7EF] bg-white/95 px-4 py-1.5 text-center shadow-sm">
          <div className="text-[11px] font-bold tracking-[0.14em] text-[#173C55] uppercase">SympAkin Clinical Research</div>
          <div className="text-[9px] font-medium text-[#4D6879]">Local Adaptive Consultation Unit</div>
        </div>
      </Html>

      {/* Left & Right Side Walls */}
      <mesh position={[-3.3, 1.75, 0.4]} rotation={[0, Math.PI / 2, 0]} receiveShadow material={materials.wall}>
        <boxGeometry args={[6.0, 3.6, 0.12]} />
      </mesh>
      <mesh position={[3.3, 1.75, 0.4]} rotation={[0, Math.PI / 2, 0]} receiveShadow material={materials.wall}>
        <boxGeometry args={[6.0, 3.6, 0.12]} />
      </mesh>

      {/* Natural Daylight Window on Left Wall */}
      <group position={[-3.22, 1.65, -0.35]} rotation={[0, Math.PI / 2, 0]}>
        <mesh material={materials.skyGlass}>
          <planeGeometry args={[2.1, 1.45]} />
        </mesh>
        <mesh position={[0, 0.75, 0.02]} material={materials.metal}>
          <boxGeometry args={[2.22, 0.06, 0.06]} />
        </mesh>
        <mesh position={[0, -0.75, 0.02]} material={materials.metal}>
          <boxGeometry args={[2.22, 0.06, 0.06]} />
        </mesh>
      </group>

      {/* Medical Storage Cabinets along Back-Right */}
      <group position={[1.95, 0, -1.65]}>
        <mesh position={[0, 0.48, 0]} castShadow receiveShadow material={materials.cabinetWhite}>
          <boxGeometry args={[1.15, 0.96, 0.48]} />
        </mesh>
        <mesh position={[0, 0.97, 0]} castShadow receiveShadow material={materials.deskTop}>
          <boxGeometry args={[1.2, 0.04, 0.52]} />
        </mesh>
        <mesh position={[0, 1.72, -0.08]} castShadow receiveShadow material={materials.cabinetWhite}>
          <boxGeometry args={[1.15, 0.85, 0.34]} />
        </mesh>
      </group>

      {/* Subtle Examination Display Unit / Wall Diagnostic Chart Frame on Left Back */}
      <group position={[-1.95, 1.48, -1.96]}>
        <mesh castShadow material={materials.darkSlate}>
          <boxGeometry args={[0.92, 0.62, 0.03]} />
        </mesh>
        <mesh position={[0, 0, 0.02]} material={materials.screenGlow}>
          <planeGeometry args={[0.84, 0.54]} />
        </mesh>
      </group>

      {/* Consultation Desk (Doctor sits cleanly at z=-0.48 behind desk centered at z=0.05) */}
      <group position={[0, 0, 0.06]}>
        {/* Desktop Surface at y = 0.74m */}
        <mesh position={[0, 0.73, 0]} castShadow receiveShadow material={materials.deskTop}>
          <boxGeometry args={[1.76, 0.045, 0.78]} />
        </mesh>
        {/* Front modesty panel */}
        <mesh position={[0, 0.38, 0.24]} castShadow receiveShadow material={materials.deskWood}>
          <boxGeometry args={[1.56, 0.66, 0.04]} />
        </mesh>
        {/* Side legs / pedestal */}
        <mesh position={[-0.78, 0.36, 0]} castShadow receiveShadow material={materials.metal}>
          <boxGeometry args={[0.06, 0.72, 0.68]} />
        </mesh>
        <mesh position={[0.78, 0.36, 0]} castShadow receiveShadow material={materials.deskWood}>
          <boxGeometry args={[0.16, 0.72, 0.70]} />
        </mesh>

        {/* Desktop Monitor to doctor's right (patient left) so doctor remains unobscured */}
        <group position={[-0.58, 0.755, -0.05]} rotation={[0, 0.38, 0]}>
          <mesh position={[0, 0.015, 0]} material={materials.metal}>
            <boxGeometry args={[0.18, 0.02, 0.14]} />
          </mesh>
          <mesh position={[0, 0.14, -0.04]} material={materials.metal}>
            <boxGeometry args={[0.035, 0.24, 0.03]} />
          </mesh>
          <mesh position={[0, 0.26, 0]} castShadow material={materials.darkSlate}>
            <boxGeometry args={[0.46, 0.28, 0.025]} />
          </mesh>
          <mesh position={[0, 0.26, 0.015]} material={materials.screenGlow}>
            <planeGeometry args={[0.42, 0.24]} />
          </mesh>
        </group>

        {/* Interactive Clinical Digital Tablet on desk in front of doctor (Section 25 & 26) */}
        <group
          position={[0.20, 0.77, -0.08]}
          rotation={[-0.36, -0.18, 0]}
          onClick={(e) => {
            e.stopPropagation();
            if (onSelectTablet) onSelectTablet();
            else setPreset("TABLET_FOCUS");
          }}
        >
          <mesh castShadow material={materials.darkSlate}>
            <boxGeometry args={[0.26, 0.014, 0.19]} />
          </mesh>
          <mesh position={[0, 0.008, 0]} rotation={[-Math.PI / 2, 0, 0]} material={materials.screenGlow}>
            <planeGeometry args={[0.23, 0.16]} />
          </mesh>
          <Html position={[0, 0.012, 0]} transform rotation={[-Math.PI / 2, 0, 0]} distanceFactor={1.15} zIndexRange={[1, 10]} center pointerEvents="none">
            <div className="w-[155px] rounded border border-[#65B6DF]/60 bg-white/95 p-1.5 text-[8px] leading-tight text-[#173C55] shadow-sm">
              <div className="font-bold text-[#2384B8]">Consultation Notes</div>
              <div className="mt-0.5 flex justify-between">
                <span>Confirmed:</span>
                <span className="font-semibold text-[#276E57]">{confirmedCount}</span>
              </div>
              <div className="flex justify-between">
                <span>Pending:</span>
                <span className="font-semibold text-[#8F651C]">{pendingCount}</span>
              </div>
            </div>
          </Html>
        </group>

        {/* Stylus pen beside tablet */}
        <mesh position={[0.37, 0.76, -0.06]} rotation={[0, 0.22, Math.PI / 2]} material={materials.metal}>
          <cylinderGeometry args={[0.005, 0.005, 0.14, 10]} />
        </mesh>
      </group>

      {/* Doctor Ergonomic Medical Chair at z = -0.58 */}
      <group
        position={[0, 0, -0.60]}
        onClick={(e) => {
          e.stopPropagation();
          if (onSelectDoctor) onSelectDoctor();
          else setPreset("DOCTOR_FOCUS");
        }}
      >
        <mesh position={[0, 0.44, 0]} castShadow receiveShadow material={materials.darkSlate}>
          <boxGeometry args={[0.50, 0.07, 0.48]} />
        </mesh>
        <mesh position={[0, 0.78, -0.22]} rotation={[-0.08, 0, 0]} castShadow receiveShadow material={materials.darkSlate}>
          <boxGeometry args={[0.46, 0.58, 0.06]} />
        </mesh>
        <mesh position={[0, 0.24, 0]} material={materials.metal}>
          <cylinderGeometry args={[0.03, 0.03, 0.40, 12]} />
        </mesh>
        <mesh position={[0, 0.04, 0]} material={materials.metal}>
          <cylinderGeometry args={[0.26, 0.28, 0.04, 16]} />
        </mesh>
      </group>
    </group>
  );
};
