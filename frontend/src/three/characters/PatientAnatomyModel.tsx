import React, { useEffect, useMemo, useRef } from "react";
import { Html, useGLTF } from "@react-three/drei";
import { ThreeEvent } from "@react-three/fiber";
import * as THREE from "three";
import {
  ANATOMY_LAYER_GLBS,
  PATIENT_SURFACE_GLB_BY_LOD,
  formatReadableStructure,
  inferRegionFromFmaStructure,
  meshNameToRegionId,
} from "@/features/anatomy/regionRegistry";
import { AnatomyLayerId, useAnatomyStore } from "@/stores/anatomyStore";
import { QualityPresetSettings } from "@/three/performance/PerformanceController";

interface LayerSceneProps {
  layer: Exclude<AnatomyLayerId, "surface">;
  glbUrl: string;
  opacity: number;
  selectedStructureId: string | null;
  onSelectInternalStructure: (meshName: string, inferredRegionId: string) => void;
}

const InternalAnatomyLayer: React.FC<LayerSceneProps> = ({
  layer,
  glbUrl,
  opacity,
  selectedStructureId,
  onSelectInternalStructure,
}) => {
  const gltf = useGLTF(glbUrl);
  const cloned = useMemo(() => gltf.scene.clone(true), [gltf.scene]);

  useEffect(() => {
    cloned.traverse((obj) => {
      if (obj instanceof THREE.Mesh) {
        const isSel = obj.name === selectedStructureId;
        const baseMat = obj.material instanceof THREE.MeshStandardMaterial ? obj.material : null;
        const mat = (baseMat ? baseMat.clone() : new THREE.MeshStandardMaterial()) as THREE.MeshStandardMaterial;
        mat.transparent = opacity < 0.99;
        mat.opacity = opacity;
        mat.depthWrite = opacity >= 0.85;
        if (isSel) {
          mat.emissive = new THREE.Color("#2384B8");
          mat.emissiveIntensity = 0.45;
        }
        obj.material = mat;
      }
    });
    return () => {
      cloned.traverse((obj) => {
        if (obj instanceof THREE.Mesh) {
          if (Array.isArray(obj.material)) obj.material.forEach((m) => m.dispose());
          else obj.material?.dispose();
        }
      });
    };
  }, [cloned, opacity, selectedStructureId]);

  useEffect(() => {
    return () => {
      useGLTF.clear(glbUrl);
    };
  }, [glbUrl]);

  const handleClick = (e: ThreeEvent<MouseEvent>) => {
    e.stopPropagation();
    const meshName = e.object?.name || "";
    if (!meshName) return;
    onSelectInternalStructure(meshName, inferRegionFromFmaStructure(meshName));
  };

  return (
    <primitive
      object={cloned}
      name={`anatomy-layer-${layer}`}
      onClick={handleClick}
    />
  );
};

interface PatientAnatomyModelProps {
  quality: QualityPresetSettings;
}

/**
 * Interactive 3D Patient Anatomy Renderer (V6.0-B Sections 13-17 & 35).
 * Strictly isolated from the 3D Doctor character mesh. Renders CC0 discrete surface sub-meshes
 * plus optional licensed BodyParts3D skeletal, muscular, and internal organ overlays.
 */
export const PatientAnatomyModel: React.FC<PatientAnatomyModelProps> = ({ quality }) => {
  const glbUrl = PATIENT_SURFACE_GLB_BY_LOD[quality.lodIndex] ?? PATIENT_SURFACE_GLB_BY_LOD[0];
  const prevUrlRef = useRef<string | null>(null);
  const gltf = useGLTF(glbUrl);

  const activeLayers = useAnatomyStore((s) => s.activeLayers);
  const layerOpacity = useAnatomyStore((s) => s.layerOpacity);
  const hoveredRegionId = useAnatomyStore((s) => s.hoveredRegionId);
  const activeRegionId = useAnatomyStore((s) => s.activeRegionId);
  const selectedRegionIds = useAnatomyStore((s) => s.selectedRegionIds);
  const selectedStructureId = useAnatomyStore((s) => s.selectedStructureId);
  const regionsById = useAnatomyStore((s) => s.regionsById);
  const spatialObservations = useAnatomyStore((s) => s.spatialObservations);
  const setHoveredRegion = useAnatomyStore((s) => s.setHoveredRegion);
  const selectRegion = useAnatomyStore((s) => s.selectRegion);

  // Evict superseded LOD GLB caches when graphics quality changes so triangle/geometry metrics drop deterministically
  useEffect(() => {
    if (prevUrlRef.current && prevUrlRef.current !== glbUrl) {
      useGLTF.clear(prevUrlRef.current);
    }
    prevUrlRef.current = glbUrl;
  }, [glbUrl]);

  const surfaceScene = useMemo(() => {
    const root = gltf.scene.clone(true);
    root.traverse((obj) => {
      if (obj instanceof THREE.Mesh) {
        obj.castShadow = quality.shadows;
        obj.receiveShadow = quality.shadows;
        // Clone unique standard material per region submesh for crisp per-region highlight without sharing state
        const orig = obj.material instanceof THREE.MeshStandardMaterial ? obj.material : null;
        const mat = orig ? orig.clone() : new THREE.MeshStandardMaterial({ color: "#DED4CB", roughness: 0.62 });
        mat.userData.baseColorHex = mat.color.getHex();
        obj.material = mat;
      }
    });
    return root;
  }, [gltf.scene, quality.shadows]);

  // Dispose cloned GPU materials cleanly on unmount/rebuild
  useEffect(() => {
    return () => {
      surfaceScene.traverse((obj) => {
        if (obj instanceof THREE.Mesh) {
          if (Array.isArray(obj.material)) obj.material.forEach((m) => m.dispose());
          else obj.material?.dispose();
        }
      });
    };
  }, [surfaceScene]);

  // Compute observation status coloring per anatomical region without alarmist/diagnostic cues
  const statusByRegion = useMemo(() => {
    const map: Record<string, "CONFIRMED" | "PENDING" | "UNSUPPORTED"> = {};
    for (const obs of spatialObservations) {
      if (obs.confirmation_status === "CONFIRMED") {
        map[obs.region_id] = "CONFIRMED";
      } else if (obs.confirmation_status === "PENDING_CONFIRMATION" && map[obs.region_id] !== "CONFIRMED") {
        map[obs.region_id] = "PENDING";
      } else if (obs.confirmation_status === "UNSUPPORTED" && !map[obs.region_id]) {
        map[obs.region_id] = "UNSUPPORTED";
      }
    }
    return map;
  }, [spatialObservations]);

  const surfaceOpacity = activeLayers.surface ? layerOpacity.surface : 0.0;
  const surfaceVisible = activeLayers.surface && surfaceOpacity > 0.02;

  useEffect(() => {
    surfaceScene.traverse((obj) => {
      if (!(obj instanceof THREE.Mesh) || !(obj.material instanceof THREE.MeshStandardMaterial)) return;
      const rid = meshNameToRegionId(obj.name);
      const mat = obj.material;
      const baseHex = typeof mat.userData.baseColorHex === "number" ? mat.userData.baseColorHex : 0xded4cb;
      mat.transparent = surfaceOpacity < 0.99;
      mat.opacity = surfaceOpacity;
      mat.depthWrite = surfaceOpacity >= 0.85;

      if (rid && (rid === activeRegionId || selectedRegionIds.includes(rid))) {
        mat.color.setHex(baseHex).lerp(new THREE.Color("#2384B8"), 0.52);
        mat.emissive.set("#2384B8");
        mat.emissiveIntensity = 0.28;
      } else if (rid && rid === hoveredRegionId) {
        mat.color.setHex(baseHex).lerp(new THREE.Color("#65B6DF"), 0.36);
        mat.emissive.set("#65B6DF");
        mat.emissiveIntensity = 0.16;
      } else if (rid && statusByRegion[rid] === "CONFIRMED") {
        mat.color.setHex(baseHex).lerp(new THREE.Color("#276E57"), 0.38);
        mat.emissive.set("#276E57");
        mat.emissiveIntensity = 0.12;
      } else if (rid && statusByRegion[rid] === "PENDING") {
        mat.color.setHex(baseHex).lerp(new THREE.Color("#D97706"), 0.36);
        mat.emissive.set("#D97706");
        mat.emissiveIntensity = 0.14;
      } else if (rid && statusByRegion[rid] === "UNSUPPORTED") {
        mat.color.setHex(baseHex).lerp(new THREE.Color("#64748B"), 0.34);
        mat.emissive.set("#475569");
        mat.emissiveIntensity = 0.08;
      } else {
        mat.color.setHex(baseHex);
        mat.emissive.set("#000000");
        mat.emissiveIntensity = 0.0;
      }
    });
  }, [surfaceScene, hoveredRegionId, activeRegionId, selectedRegionIds, statusByRegion, surfaceOpacity]);

  const hoverLabel = useMemo(() => {
    if (hoveredRegionId && regionsById[hoveredRegionId]) {
      const sp = regionsById[hoveredRegionId];
      return `${sp.display_name} · ${sp.ontology_concept_id ?? ""}`;
    }
    if (hoveredRegionId) {
      return hoveredRegionId.replace(/_/g, " ");
    }
    return null;
  }, [hoveredRegionId, regionsById]);

  const handleSurfacePointerOver = (e: ThreeEvent<PointerEvent>) => {
    e.stopPropagation();
    const rid = meshNameToRegionId(e.object?.name || "");
    if (rid) {
      setHoveredRegion(rid);
      document.body.style.cursor = "pointer";
    }
  };

  const handleSurfacePointerOut = (e: ThreeEvent<PointerEvent>) => {
    e.stopPropagation();
    setHoveredRegion(null);
    document.body.style.cursor = "auto";
  };

  const handleSurfaceClick = (e: ThreeEvent<MouseEvent>) => {
    e.stopPropagation();
    const rid = meshNameToRegionId(e.object?.name || "");
    if (rid) {
      selectRegion(rid, Boolean(e.shiftKey), null);
    }
  };

  return (
    <group name="patient-anatomy-root" position={[0, 0, 0]}>
      {surfaceVisible && (
        <primitive
          object={surfaceScene}
          onPointerOver={handleSurfacePointerOver}
          onPointerOut={handleSurfacePointerOut}
          onClick={handleSurfaceClick}
        />
      )}

      {activeLayers.skeletal && (
        <InternalAnatomyLayer
          layer="skeletal"
          glbUrl={ANATOMY_LAYER_GLBS.skeletal}
          opacity={layerOpacity.skeletal}
          selectedStructureId={selectedStructureId}
          onSelectInternalStructure={(meshName, rid) => selectRegion(rid, false, meshName)}
        />
      )}

      {activeLayers.muscular && (
        <InternalAnatomyLayer
          layer="muscular"
          glbUrl={ANATOMY_LAYER_GLBS.muscular}
          opacity={layerOpacity.muscular}
          selectedStructureId={selectedStructureId}
          onSelectInternalStructure={(meshName, rid) => selectRegion(rid, false, meshName)}
        />
      )}

      {activeLayers.organs && (
        <InternalAnatomyLayer
          layer="organs"
          glbUrl={ANATOMY_LAYER_GLBS.organs}
          opacity={layerOpacity.organs}
          selectedStructureId={selectedStructureId}
          onSelectInternalStructure={(meshName, rid) => selectRegion(rid, false, meshName)}
        />
      )}

      {/* Clear left/right anatomical markers + active region floating callout */}
      {hoverLabel && (
        <Html position={[0, 1.82, 0]} center style={{ pointerEvents: "none" }}>
          <div className="whitespace-nowrap rounded-lg border border-[#BFE0F3] bg-white/95 px-2.5 py-1 text-[11px] font-semibold text-[#173C55] shadow-md">
            {hoverLabel}
          </div>
        </Html>
      )}
      {selectedStructureId && (
        <Html position={[0, 1.73, 0]} center style={{ pointerEvents: "none" }}>
          <div className="whitespace-nowrap rounded-lg border border-[#2384B8] bg-[#E8F4FC] px-2.5 py-0.5 text-[10px] font-semibold text-[#173C55] shadow">
            Structure: {formatReadableStructure(selectedStructureId)}
          </div>
        </Html>
      )}
    </group>
  );
};
