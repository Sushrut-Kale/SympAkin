import React, { useEffect, useMemo } from "react";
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

function makeCanvasTexture(width: number, height: number, draw: (ctx: CanvasRenderingContext2D) => void): THREE.CanvasTexture {
  const canvas = document.createElement("canvas");
  canvas.width = width;
  canvas.height = height;
  const ctx = canvas.getContext("2d");
  if (ctx) draw(ctx);
  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.needsUpdate = true;
  return tex;
}

/**
 * V6.0-C Modern Private Hospital Consultation Room (Pure WebGL CanvasTextures — zero HTML portal races):
 * Bright clinic architecture, wall research signage, interactive digital tablet displaying live observation counts,
 * clinical workstation monitor, cabinetry, window daylight, and seated ergonomic chair.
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

  const plaqueTex = useMemo(
    () =>
      makeCanvasTexture(512, 128, (ctx) => {
        ctx.fillStyle = "#FFFFFF";
        ctx.fillRect(0, 0, 512, 128);
        ctx.strokeStyle = "#DCE8F0";
        ctx.lineWidth = 6;
        ctx.strokeRect(3, 3, 506, 122);
        ctx.fillStyle = "#183247";
        ctx.font = "bold 28px sans-serif";
        ctx.textAlign = "center";
        ctx.fillText("SYMPAKIN CLINICAL RESEARCH", 256, 56);
        ctx.fillStyle = "#516575";
        ctx.font = "19px sans-serif";
        ctx.fillText("Local Adaptive Consultation Unit", 256, 92);
      }),
    [],
  );

  const tabletTex = useMemo(
    () =>
      makeCanvasTexture(256, 180, (ctx) => {
        ctx.fillStyle = "#F7FBFF";
        ctx.fillRect(0, 0, 256, 180);
        ctx.fillStyle = "#398DC5";
        ctx.fillRect(0, 0, 256, 36);
        ctx.fillStyle = "#FFFFFF";
        ctx.font = "bold 16px sans-serif";
        ctx.fillText(isWriting ? "Updating Session Notes..." : "Consultation Notes", 14, 24);
        ctx.fillStyle = "#183247";
        ctx.font = "bold 17px sans-serif";
        ctx.fillText(`Confirmed: ${confirmedCount}`, 16, 82);
        ctx.fillStyle = "#8A5E14";
        ctx.font = "bold 17px sans-serif";
        ctx.fillText(`Pending: ${pendingCount}`, 16, 118);
        ctx.fillStyle = "#516575";
        ctx.font = "12px sans-serif";
        ctx.fillText("Confirmation-First Policy Active", 16, 156);
      }),
    [confirmedCount, pendingCount, isWriting],
  );

  const monitorTex = useMemo(
    () =>
      makeCanvasTexture(512, 300, (ctx) => {
        ctx.fillStyle = "#F7FBFF";
        ctx.fillRect(0, 0, 512, 300);
        ctx.fillStyle = doctorState === "SAFETY_ALERT" ? "#B42318" : "#183247";
        ctx.fillRect(0, 0, 512, 46);
        ctx.fillStyle = "#FFFFFF";
        ctx.font = "bold 18px sans-serif";
        ctx.fillText("SympAkin Local Evidence Engine", 20, 29);
        ctx.fillStyle = "#E1EFF8";
        ctx.fillRect(20, 66, 472, 92);
        ctx.fillStyle = "#183247";
        ctx.font = "16px sans-serif";
        ctx.fillText(`Doctor State: ${doctorState}`, 34, 98);
        ctx.fillText(`Confirmed Items: ${confirmedCount}   |   Pending: ${pendingCount}`, 34, 132);
        ctx.fillStyle = "#FFFFFF";
        ctx.strokeStyle = "#DCE8F0";
        ctx.lineWidth = 2;
        ctx.fillRect(20, 178, 472, 96);
        ctx.strokeRect(20, 178, 472, 96);
        ctx.fillStyle = "#516575";
        ctx.font = "14px sans-serif";
        ctx.fillText("Offline Bayesian + Hybrid Medical NLP", 34, 212);
        ctx.fillText("Zero external AI API calls", 34, 244);
      }),
    [doctorState, confirmedCount, pendingCount],
  );

  useEffect(() => {
    return () => {
      plaqueTex.dispose();
      tabletTex.dispose();
      monitorTex.dispose();
    };
  }, [plaqueTex, tabletTex, monitorTex]);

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
      emissiveIntensity: 0.35,
      roughness: 0.22,
    });
    const plantGreen = new THREE.MeshStandardMaterial({ color: "#3A7A67", roughness: 0.68 });
    const plaqueMat = new THREE.MeshStandardMaterial({ map: plaqueTex, roughness: 0.4 });
    const tabletMat = new THREE.MeshStandardMaterial({ map: tabletTex, emissive: "#FFFFFF", emissiveMap: tabletTex, emissiveIntensity: 0.28, roughness: 0.25 });
    const monitorMat = new THREE.MeshStandardMaterial({ map: monitorTex, emissive: "#FFFFFF", emissiveMap: monitorTex, emissiveIntensity: 0.25, roughness: 0.25 });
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
      plaqueMat,
      tabletMat,
      monitorMat,
    };
  }, [doctorState, plaqueTex, tabletTex, monitorTex]);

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
      {[-1.52, 1.52].map((x) => (
        <mesh key={x} position={[x, 1.65, -2.06]} material={materials.woodTrim}>
          <boxGeometry args={[0.10, 2.35, 0.05]} />
        </mesh>
      ))}

      {/* SympAkin Medical Research Wall Plaque (pure WebGL CanvasTexture) */}
      <mesh position={[0, 2.15, -2.03]} material={materials.cabinetWhite}>
        <boxGeometry args={[1.56, 0.36, 0.03]} />
      </mesh>
      <mesh position={[0, 2.15, -2.01]} material={materials.plaqueMat}>
        <planeGeometry args={[1.48, 0.32]} />
      </mesh>

      {/* Side Walls */}
      <mesh position={[-3.4, 1.75, 0.4]} rotation={[0, Math.PI / 2, 0]} receiveShadow material={materials.wall}>
        <boxGeometry args={[6.4, 3.6, 0.12]} />
      </mesh>
      <mesh position={[3.4, 1.75, 0.4]} rotation={[0, Math.PI / 2, 0]} receiveShadow material={materials.wall}>
        <boxGeometry args={[6.4, 3.6, 0.12]} />
      </mesh>

      {/* Daylight Hospital Window on Left Wall */}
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
        <mesh position={[0, 1.74, 0.10]} material={materials.skyGlass}>
          <boxGeometry args={[1.05, 0.76, 0.02]} />
        </mesh>
      </group>

      {/* Wall Display Frame Back-Left */}
      <group position={[-2.10, 1.48, -2.02]}>
        <mesh castShadow material={materials.darkSlate}>
          <boxGeometry args={[0.88, 0.58, 0.03]} />
        </mesh>
        <mesh position={[0, 0, 0.02]} material={materials.screenGlow}>
          <planeGeometry args={[0.80, 0.50]} />
        </mesh>
      </group>

      {/* Corner Planter */}
      <group position={[-2.65, 0, -1.65]}>
        <mesh position={[0, 0.22, 0]} material={materials.cabinetWhite} castShadow>
          <cylinderGeometry args={[0.17, 0.13, 0.44, 16]} />
        </mesh>
        <mesh position={[0, 0.54, 0]} material={materials.plantGreen} castShadow>
          <dodecahedronGeometry args={[0.21, 1]} />
        </mesh>
      </group>

      {/* Consultation Desk */}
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

        {/* Clinical Monitor with live pure-WebGL CanvasTexture */}
        <group position={[0.62, 0.755, -0.06]} rotation={[0, -0.42, 0]}>
          <mesh position={[0, 0.015, 0]} material={materials.metal}>
            <boxGeometry args={[0.18, 0.02, 0.14]} />
          </mesh>
          <mesh position={[0, 0.14, -0.04]} material={materials.metal}>
            <boxGeometry args={[0.032, 0.24, 0.03]} />
          </mesh>
          <mesh position={[0, 0.27, 0]} castShadow material={materials.darkSlate}>
            <boxGeometry args={[0.48, 0.29, 0.024]} />
          </mesh>
          <mesh position={[0, 0.27, 0.014]} material={materials.monitorMat}>
            <planeGeometry args={[0.44, 0.25]} />
          </mesh>
        </group>

        {/* Interactive Clinical Digital Tablet aligned beneath Doctor's Right Hand */}
        <group
          position={[-0.15, 0.766, -0.22]}
          rotation={[-0.20, 0.14, 0]}
          onClick={(e) => {
            e.stopPropagation();
            if (onSelectTablet) onSelectTablet();
            else setPreset("TABLET_FOCUS");
          }}
        >
          <mesh castShadow material={materials.darkSlate}>
            <boxGeometry args={[0.25, 0.012, 0.18]} />
          </mesh>
          <mesh position={[0, 0.007, 0]} rotation={[-Math.PI / 2, 0, 0]} material={materials.tabletMat}>
            <planeGeometry args={[0.225, 0.155]} />
          </mesh>
        </group>

        {/* Clinical Stylus aligned flush beside/over Tablet */}
        <mesh
          position={isWriting ? [-0.12, 0.785, -0.21] : [-0.31, 0.76, -0.20]}
          rotation={isWriting ? [0.22, -0.35, 0.42] : [0, 0.18, Math.PI / 2]}
          material={materials.metal}
        >
          <cylinderGeometry args={[0.0045, 0.0045, 0.135, 10]} />
        </mesh>
      </group>

      {/* Ergonomic Doctor Chair cleanly below shoulder height */}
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
        <mesh position={[0, 0.72, -0.24]} rotation={[-0.08, 0, 0]} castShadow receiveShadow material={materials.chairFabric}>
          <boxGeometry args={[0.42, 0.46, 0.05]} />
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
