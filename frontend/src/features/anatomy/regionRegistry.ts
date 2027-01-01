import { AnatomicalRegionSpec, AnatomyRegionsResponse } from "@/schemas/api";
import { sympakinApi } from "@/services/api/client";

export type CameraPresetKey = "FRONT" | "BACK" | "LEFT" | "RIGHT" | "RESET" | "FOCUS";

export interface CameraPresetConfig {
  label: string;
  position: [number, number, number];
  target: [number, number, number];
}

/** Canonical Three.js glTF patient coordinates (+Y Up, +Z Anterior, +X Anatomical Left). */
export const ANATOMY_CAMERA_PRESETS: Record<Exclude<CameraPresetKey, "FOCUS">, CameraPresetConfig> = {
  FRONT: { label: "Front (Anterior)", position: [0.0, 0.90, 2.78], target: [0.0, 0.85, 0.0] },
  BACK: { label: "Back (Posterior)", position: [0.0, 0.90, -2.78], target: [0.0, 0.85, 0.0] },
  LEFT: { label: "Patient Left", position: [2.70, 0.90, 0.15], target: [0.0, 0.85, 0.0] },
  RIGHT: { label: "Patient Right", position: [-2.70, 0.90, 0.15], target: [0.0, 0.85, 0.0] },
  RESET: { label: "Reset View", position: [0.22, 0.92, 2.78], target: [0.0, 0.85, 0.0] },
};

export const PATIENT_SURFACE_GLB_BY_LOD: Record<0 | 1 | 2, string> = {
  0: "/assets/anatomy/models/patient_surface.glb",
  1: "/assets/anatomy/models/patient_surface_lod1.glb",
  2: "/assets/anatomy/models/patient_surface_lod2.glb",
};

export const ANATOMY_LAYER_GLBS: Record<"skeletal" | "muscular" | "organs", string> = {
  skeletal: "/assets/anatomy/layers/skeletal.glb",
  muscular: "/assets/anatomy/layers/muscular.glb",
  organs: "/assets/anatomy/layers/organs.glb",
};

export const SYMPTOM_TYPE_OPTIONS: ReadonlyArray<{ value: string; label: string }> = [
  { value: "pain", label: "Pain / Ache" },
  { value: "discomfort", label: "Discomfort / Pressure" },
  { value: "tenderness", label: "Tenderness" },
  { value: "burning_sensation", label: "Burning Sensation" },
  { value: "swelling", label: "Swelling" },
  { value: "rash", label: "Rash / Skin Lesion" },
  { value: "itching", label: "Itching" },
  { value: "numbness", label: "Numbness" },
  { value: "tingling", label: "Tingling" },
  { value: "stiffness", label: "Stiffness" },
  { value: "weakness", label: "Weakness" },
  { value: "other", label: "Other (Note Only)" },
];

export const DURATION_OPTIONS: ReadonlyArray<string> = [
  "< 24 hours",
  "1-3 days",
  "4-7 days",
  "1-2 weeks",
  "2-4 weeks",
  "> 1 month",
];

export const ONSET_OPTIONS: ReadonlyArray<string> = [
  "sudden",
  "gradual",
  "intermittent",
  "constant",
  "worse with movement",
];

export function meshNameToRegionId(meshName: string): string | null {
  if (meshName.startsWith("region_")) {
    return meshName.slice("region_".length);
  }
  return null;
}

/** Map a BodyParts3D FMA layer structure name onto the nearest clinically coherent surface region for API submission. */
export function inferRegionFromFmaStructure(structureName: string): string | null {
  const s = structureName.toLowerCase();
  if (s.includes("cranium") || s.includes("frontal") || s.includes("parietal") || s.includes("occipital") || s.includes("temporal")) return "head_scalp";
  if (s.includes("mandible") || s.includes("maxilla")) return "jaw";
  if (s.includes("cervical")) return "neck_posterior";
  if (s.includes("sternum") || s.includes("heart") || s.includes("trachea")) return "chest_upper";
  if (s.includes("left_lung") || s.includes("left_clavicle") || s.includes("left_") && s.includes("rib")) return "chest_left";
  if (s.includes("right_lung") || s.includes("right_clavicle") || s.includes("right_") && s.includes("rib")) return "chest_right";
  if (s.includes("thoracic_vertebra") || s.includes("trapezius") || s.includes("latissimus")) return "back_middle";
  if (s.includes("lumbar") || s.includes("sacrum")) return "back_lower";
  if (s.includes("liver") || s.includes("gallbladder")) return "abdomen_upper_right";
  if (s.includes("stomach")) return "abdomen_upper";
  if (s.includes("spleen")) return "abdomen_upper_left";
  if (s.includes("left_kidney")) return "flank_left";
  if (s.includes("right_kidney")) return "flank_right";
  if (s.includes("bladder")) return "abdomen_lower";
  if (s.includes("rectus_abdominis") || s.includes("external_oblique")) return "abdomen_central";
  if (s.includes("left_humerus") || s.includes("left_biceps")) return "upper_arm_left";
  if (s.includes("right_humerus") || s.includes("right_biceps")) return "upper_arm_right";
  if (s.includes("left_radius") || s.includes("left_ulna")) return "forearm_left";
  if (s.includes("right_radius") || s.includes("right_ulna")) return "forearm_right";
  if (s.includes("left_deltoid") || s.includes("left_scapula")) return "shoulder_left";
  if (s.includes("right_deltoid") || s.includes("right_scapula")) return "shoulder_right";
  if (s.includes("left_hip") || s.includes("left_gluteus")) return "hip_left";
  if (s.includes("right_hip") || s.includes("right_gluteus")) return "hip_right";
  if (s.includes("left_femur") || s.includes("left_rectus_femoris")) return "thigh_left";
  if (s.includes("right_femur") || s.includes("right_rectus_femoris")) return "thigh_right";
  if (s.includes("left_patella")) return "knee_left";
  if (s.includes("right_patella")) return "knee_right";
  if (s.includes("left_tibia") || s.includes("left_fibula") || s.includes("left_gastrocnemius")) return "lower_leg_left";
  if (s.includes("right_tibia") || s.includes("right_fibula") || s.includes("right_gastrocnemius")) return "lower_leg_right";
  if (s.includes("left_pectoralis_major")) return "chest_left";
  if (s.includes("right_pectoralis_major")) return "chest_right";
  return null;
}

export function formatReadableStructure(meshName: string): string {
  return meshName
    .replace(/^(bone|muscle|organ)_FMA\d+_/i, "")
    .replace(/_/g, " ")
    .replace(/\b\w/g, (m) => m.toUpperCase());
}

/** Deterministic anatomical viewer-perspective reminder (`screen left` === `patient right` in Anterior view). */
export function getViewerLateralityCaption(preset: CameraPresetKey): string {
  if (preset === "BACK") return "Posterior View: Left on screen = Patient Left · Right on screen = Patient Right";
  if (preset === "LEFT") return "Left Lateral View: Facing Patient's Anatomical Left";
  if (preset === "RIGHT") return "Right Lateral View: Facing Patient's Anatomical Right";
  if (preset === "FOCUS") return "Region focus · Use the patient’s left and right.";
  return "Anterior View: Viewer's Left = Patient Right · Viewer's Right = Patient Left";
}

let _cachedRegionsResp: AnatomyRegionsResponse | null = null;

export async function fetchCanonicalRegionsCatalog(): Promise<AnatomyRegionsResponse> {
  if (_cachedRegionsResp) return _cachedRegionsResp;
  const data = await sympakinApi.getAnatomyRegions();
  _cachedRegionsResp = data;
  return data;
}

export function buildRegionLookupMap(regions: AnatomicalRegionSpec[]): Record<string, AnatomicalRegionSpec> {
  const out: Record<string, AnatomicalRegionSpec> = {};
  for (const r of regions) out[r.region_id] = r;
  return out;
}
