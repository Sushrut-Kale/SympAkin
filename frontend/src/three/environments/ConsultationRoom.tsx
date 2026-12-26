import React, { useEffect, useMemo } from "react";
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
 * V6.0-C Modern Private Hospital Consultation Room:
 * Clean daylight clinic architecture, glass-door cabinetry, calm botanical accent,
 * clinical desk with monitor on viewer-right (+0.58m), interactive digital tablet
 * centered under the doctor's right hand (-0.15m, -0.22m), and synchronized note-taking stylus.
 */
export const ConsultationRoom: React.FC<ConsultationRoomProps> = ({
  doctorState,
  confirmedCount,
  pendingCount,
  onSelectTablet,
  onSelectDoctor,
}) => {
  const setPreset = useCameraStore((s) => s.setPreset);
  const isWriting = doctorState === "NOTE_TAKING" || doctorState === "PROCESSING" || doctorState === "AWAITING_CONFIRMATION";

  const materials = useMemo(() => {
    const wall = new THREE.MeshStandardMaterial({ color: "#F7FBFF", roughness: 0.88, metalness: 0.02 });
    const accentWall = new THREE.MeshStandardMaterial({ color: "#E1EFF8", roughness: 0.80, metalness: 0.04 });
    const woodTrim = new THREE.MeshStandardMaterial({ color: "#D4C2AD", roughness: 0.56, metalness: 0.04 });
    const floor = new THREE.MeshStandardMaterial({ color: "#E1EBF2", roughness: 0.52, metalness: 0.04 });
    const deskTop = new THREE.MeshStandardMaterial({ color: "#FFFFFF", roughness: 0.34, metalness: 0.06 });
    const deskWood = new THREE.MeshStandardMaterial({ color: "#DCE6EE", roughness: 0.50, metalness: 0.08 });
    const metal = new THREE.MeshStandardMaterial({ color: "#98AEBF", roughness: 0.26, metalness: 0.72 });
    const darkSlate = new THREE.MeshStandardMaterial({ color: "#183247", roughness: 0.34, metalness: 0.22 });
    const chairFabric = new THREE.MeshStandardMaterial({ color: "#1E3B52", roughness: 0.78, metalness: 0.05 });
    const cabinetWhite = new THREE.MeshStandardMaterial({ color: "#F3F8FC", roughness: 0.42, metalness: 0.08 });
    const skyGlass = new THREE.MeshStandardMaterial({
      color: "#D5EDF9",
      emissive: "#EAF5FC",
      emissiveIntensity: 0.42,
      roughness: 0.14,
      metalness: 0.08,
    });
    const screenGlow = new THREE.MeshStandardMaterial({
      color: "#E8F4FC",
      emissive: doctorState === "SAFETY_ALERT" ? "#FEE4E2" : "#BFE3F7",
      emissiveIntensity: 0.40,
      roughness: 0.22,
    });
    const plantGreen = new THREE.MeshStandardMaterial({ color: "#3A7A67", roughness: 0.68 });
    return {
      wall,
      accentWall,
      woodTrim,
      floor,
      deskTop,
      deskWood,
      metal,
      darkSlate,
      chairFabric,
      cabinetWhite,
      skyGlass,
      screenGlow,
      plantGreen,
    };
  }, [doctorState]);

  useEffect(() => {
    return () => {
      Object.values(materials).forEach((m) => m.dispose());
    };
  }, [materials]);

  return (
    <group name="HospitalConsultationRoom">
      {/* Floor */}
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0, 0]} receiveShadow material={materials.floor}>
        <planeGeometry args={[9.0, 8.0]} />
      </mesh>

      {/* Back Wall + Soft Sky-Blue Clinical Architectural Panel + Subtle Wood Acoustic Trim */}
      <mesh position={[0, 1.75, -2.15]} receiveShadow material={materials.wall}>
        <boxGeometry args={[9.0, 3.6, 0.12]} />
      </mesh>
      <mesh position={[0, 1.65, -2.07]} receiveShadow material={materials.accentWall}>
        <boxGeometry args={[2.8, 2.35, 0.04]} />
      </mesh>
      {/* Subtle architectural wood slat trim flanking center panel */}
      {[-1.52, 1.52].map((x) => (
        <mesh key={x} position={[x, 1.65, -2.06]} material={materials.woodTrim}>
          <boxGeometry args={[0.10, 2.35, 0.05]} />
        </mesh>
      ))}

      {/* Clean SympAkin Medical Research Wall Plaque */}
      <mesh position={[0, 2.18, -2.03]} material={materials.cabinetWhite}>
        <boxGeometry args={[1.52, 0.32, 0.03]} />
      </mesh>
      <Html position={[0, 2.18, -2.0]} transform distanceFactor={2.65} zIndexRange={[1, 10]} center pointerEvents="none">
        <div className="rounded-lg border border-[#DCE8F0] bg-white/95 px-4 py-1.5 text-center shadow-sm">
          <div className="text-[11px] font-bold tracking-[0.14em] text-[#183247] uppercase">
            SympAkin Clinical Research
          </div>
          <div className="text-[9px] font-medium text-[#516575]">Local Adaptive Consultation Unit</div>
        </div>
      </Html>

      {/* Left & Right Side Walls */}
      <mesh position={[-3.4, 1.75, 0.4]} rotation={[0, Math.PI / 2, 0]} receiveShadow material={materials.wall}>
        <boxGeometry args={[6.4, 3.6, 0.12]} />
      </mesh>
      <mesh position={[3.4, 1.75, 0.4]} rotation={[0, Math.PI / 2, 0]} receiveShadow material={materials.wall}>
        <boxGeometry args={[6.4, 3.6, 0.12]} />
      </mesh>

      {/* Natural Daylight Hospital Window with Mullions on Left Wall */}
      <group position={[-3.32, 1.65, -0.35]} rotation={[0, Math.PI / 2, 0]}>
        <mesh material={materials.skyGlass}>
          <planeGeometry args={[2.2, 1.5]} />
        </mesh>
        <mesh position={[0, 0.77, 0.02]} material={materials.metal}>
          <boxGeometry args={[2.32, 0.06, 0.06]} />
        </mesh>
        <mesh position={[0, -0.77, 0.02]} material={materials.metal}>
          <boxGeometry args={[2.32, 0.06, 0.06]} />
        </mesh>
        <mesh position={[0, 0, 0.02]} material={materials.metal}>
          <boxGeometry args={[0.04, 1.52, 0.04]} />
        </mesh>
      </group>

      {/* Medical Storage Cabinets along Back-Right */}
      <group position={[2.22, 0, -1.68]}>
        <mesh position={[0, 0.48, 0]} castShadow receiveShadow material={materials.cabinetWhite}>
          <boxGeometry args={[1.15, 0.96, 0.48]} />
        </mesh>
        <mesh position={[0, 0.98, 0]} castShadow receiveShadow material={materials.deskTop}>
          <boxGeometry args={[1.20, 0.04, 0.52]} />
        </mesh>
        <mesh position={[0, 1.74, -0.08]} castShadow receiveShadow material={materials.cabinetWhite}>
          <boxGeometry args={[1.15, 0.86, 0.34]} />
        </mesh>
        {/* Subtle Glass Cabinet Doors */}
        <mesh position={[0, 1.74, 0.10]} material={materials.skyGlass}>
          <boxGeometry args={[1.05, 0.76, 0.02]} />
        </mesh>
      </group>

      {/* Wall Anatomical Reference Plaque on Back-Left (non-diagnostic visual frame) */}
      <group position={[-2.10, 1.48, -2.02]}>
        <mesh castShadow material={materials.darkSlate}>
          <boxGeometry args={[0.88, 0.58, 0.03]} />
        </mesh>
        <mesh position={[0, 0, 0.02]} material={materials.screenGlow}>
          <planeGeometry args={[0.80, 0.50]} />
        </mesh>
      </group>

      {/* Subtle Corner Botanical Planter */}
      <group position={[-2.65, 0, -1.65]}>
        <mesh position={[0, 0.22, 0]} material={materials.cabinetWhite} castShadow>
          <cylinderGeometry args={[0.17, 0.13, 0.44, 16]} />
        </mesh>
        <mesh position={[0, 0.54, 0]} material={materials.plantGreen} castShadow>
          <dodecahedronGeometry args={[0.21, 1]} />
        </mesh>
      </group>

      {/* Clinical Consultation Desk (Desktop height y=0.75m, z centered near 0.0) */}
      <group position={[0, 0, 0.02]}>
        <mesh position={[0, 0.73, 0]} castShadow receiveShadow material={materials.deskTop}>
          <boxGeometry args={[1.82, 0.045, 0.82]} />
        </mesh>
        <mesh position={[0, 0.38, 0.26]} castShadow receiveShadow material={materials.deskWood}>
          <boxGeometry args={[1.60, 0.66, 0.04]} />
        </mesh>
        <mesh position={[-0.82, 0.36, 0]} castShadow receiveShadow material={materials.metal}>
          <boxGeometry args={[0.06, 0.72, 0.72]} />
        </mesh>
        <mesh position={[0.82, 0.36, 0]} castShadow receiveShadow material={materials.deskWood}>
          <boxGeometry args={[0.18, 0.72, 0.74]} />
        </mesh>

        {/* Workstation Monitor on viewer-right (+0.60m) keeping doctor & tablet centered cleanly */}
        <group position={[0.60, 0.755, -0.06]} rotation={[0, -0.42, 0]}>
          <mesh position={[0, 0.015, 0]} material={materials.metal}>
            <boxGeometry args={[0.18, 0.02, 0.14]} />
          </mesh>
          <mesh position={[0, 0.14, -0.04]} material={materials.metal}>
            <boxGeometry args={[0.032, 0.24, 0.03]} />
          </mesh>
          <mesh position={[0, 0.27, 0]} castShadow material={materials.darkSlate}>
            <boxGeometry args={[0.48, 0.29, 0.024]} />
          </mesh>
          <mesh position={[0, 0.27, 0.014]} material={materials.screenGlow}>
            <planeGeometry args={[0.44, 0.25]} />
          </mesh>
        </group>

        {/* Interactive Clinical Digital Tablet aligned beneath Doctor's Right Hand (-0.15m, -0.22m) */}
        <group
          position={[-0.15, 0.768, -0.22]}
          rotation={[-0.24, 0.14, 0]}
          onClick={(e) => {
            e.stopPropagation();
            if (onSelectTablet) onSelectTablet();
            else setPreset("TABLET_FOCUS");
          }}
        >
          <mesh castShadow material={materials.darkSlate}>
            <boxGeometry args={[0.25, 0.012, 0.18]} />
          </mesh>
          <mesh position={[0, 0.007, 0]} rotation={[-Math.PI / 2, 0, 0]} material={materials.screenGlow}>
            <planeGeometry args={[0.22, 0.15]} />
          </mesh>
          <Html position={[0, 0.012, 0]} transform rotation={[-Math.PI / 2, 0, 0]} distanceFactor={1.15} zIndexRange={[1, 10]} center pointerEvents="none">
            <div className="w-[152px] rounded border border-[#65B6DF]/60 bg-white/95 p-1.5 text-[8px] leading-tight text-[#183247] shadow-sm">
              <div className="font-bold text-[#398DC5]">
                {isWriting ? "Updating Session Notes..." : "Consultation Notes"}
              </div>
              <div className="mt-0.5 flex justify-between">
                <span>Confirmed:</span>
                <span className="font-semibold text-[#1E6B52]">{confirmedCount}</span>
              </div>
              <div className="flex justify-between">
                <span>Pending:</span>
                <span className="font-semibold text-[#8A5E14]">{pendingCount}</span>
              </div>
            </div>
          </Html>
        </group>

        {/* Clinical Stylus aligned flush beside/over Tablet without mesh penetration */}
        <mesh
          position={isWriting ? [-0.12, 0.785, -0.21] : [-0.31, 0.76, -0.20]}
          rotation={isWriting ? [0.22, -0.35, 0.42] : [0, 0.18, Math.PI / 2]}
          material={materials.metal}
        >
          <cylinderGeometry args={[0.0045, 0.0045, 0.135, 10]} />
        </mesh>
      </group>

      {/* Ergonomic Doctor Consultation Chair aligned with pelvis at z=-0.60, cushion top y=0.475m */}
      <group
        position={[0, 0, -0.60]}
        onClick={(e) => {
          e.stopPropagation();
          if (onSelectDoctor) onSelectDoctor();
          else setPreset("DOCTOR_FOCUS");
        }}
      >
        <mesh position={[0, 0.44, 0]} castShadow receiveShadow material={materials.chairFabric}>
          <boxGeometry args={[0.50, 0.07, 0.48]} />
        </mesh>
        <mesh position={[0, 0.80, -0.23]} rotation={[-0.08, 0, 0]} castShadow receiveShadow material={materials.chairFabric}>
          <boxGeometry args={[0.44, 0.56, 0.055]} />
        </mesh>
        <mesh position={[0, 0.24, 0]} material={materials.metal}>
          <cylinderGeometry args={[0.03, 0.03, 0.40, 12]} />
        </mesh>
        <mesh position={[0, 0.04, 0]} material={materials.metal}>
          <cylinderGeometry args={[0.25, 0.27, 0.04, 16]} />
        </mesh>
      </group>
    </group>
  );
};
