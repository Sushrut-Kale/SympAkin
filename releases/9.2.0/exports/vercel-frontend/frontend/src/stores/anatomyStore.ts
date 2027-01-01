import { create } from "zustand";
import { AnatomicalRegionSpec, AnatomyRegionsResponse, SpatialObservationRecord } from "@/schemas/api";
import { CameraPresetKey } from "@/features/anatomy/regionRegistry";

export type AnatomyLayerId = "surface" | "skeletal" | "muscular" | "organs";

export interface AnatomyClientState {
  catalog: AnatomyRegionsResponse | null;
  regionsById: Record<string, AnatomicalRegionSpec>;
  activeLayers: Record<AnatomyLayerId, boolean>;
  layerOpacity: Record<AnatomyLayerId, number>;
  cameraPreset: CameraPresetKey;
  cameraNonce: number;
  hoveredRegionId: string | null;
  activeRegionId: string | null;
  selectedRegionIds: string[];
  selectedStructureId: string | null;
  symptomType: string;
  presenceStatus: "PRESENT" | "ABSENT" | "UNCERTAIN";
  severity: number;
  duration: string;
  onset: string;
  radiationRegionId: string | null;
  fallback2DMode: boolean;
  spatialObservations: SpatialObservationRecord[];
  lastDoctorCue: string | null;

  setCatalog: (resp: AnatomyRegionsResponse) => void;
  toggleLayer: (layer: AnatomyLayerId) => void;
  setLayerOpacity: (layer: AnatomyLayerId, val: number) => void;
  setCameraPreset: (preset: CameraPresetKey) => void;
  setHoveredRegion: (rid: string | null) => void;
  selectRegion: (rid: string | null, multi?: boolean, structureId?: string | null) => void;
  clearSelectedRegions: () => void;
  setSymptomForm: (patch: Partial<Pick<AnatomyClientState, "symptomType" | "presenceStatus" | "severity" | "duration" | "onset" | "radiationRegionId">>) => void;
  setFallback2DMode: (enabled: boolean) => void;
  setSpatialObservations: (obs: SpatialObservationRecord[], doctorCue?: string | null) => void;
  resetAnatomySessionState: () => void;
}

export const useAnatomyStore = create<AnatomyClientState>((set) => ({
  catalog: null,
  regionsById: {},
  activeLayers: { surface: true, skeletal: false, muscular: false, organs: false },
  layerOpacity: { surface: 1.0, skeletal: 0.92, muscular: 0.85, organs: 0.92 },
  cameraPreset: "FRONT",
  cameraNonce: 0,
  hoveredRegionId: null,
  activeRegionId: null,
  selectedRegionIds: [],
  selectedStructureId: null,
  symptomType: "pain",
  presenceStatus: "PRESENT",
  severity: 5,
  duration: "1-3 days",
  onset: "gradual",
  radiationRegionId: null,
  fallback2DMode: false,
  spatialObservations: [],
  lastDoctorCue: null,

  setCatalog: (resp) =>
    set(() => {
      const map: Record<string, AnatomicalRegionSpec> = {};
      for (const r of resp.regions) map[r.region_id] = r;
      return { catalog: resp, regionsById: map };
    }),

  toggleLayer: (layer) =>
    set((s) => {
      const nextActive = !s.activeLayers[layer];
      // When enabling internal anatomical layers, automatically soften surface skin opacity for clear X-ray visualization
      const nextOpacity = { ...s.layerOpacity };
      if (layer !== "surface") {
        const anyInternal =
          (layer === "skeletal" ? nextActive : s.activeLayers.skeletal) ||
          (layer === "muscular" ? nextActive : s.activeLayers.muscular) ||
          (layer === "organs" ? nextActive : s.activeLayers.organs);
        if (anyInternal && s.layerOpacity.surface > 0.45) {
          nextOpacity.surface = 0.28;
        } else if (!anyInternal) {
          nextOpacity.surface = 1.0;
        }
      }
      return {
        activeLayers: { ...s.activeLayers, [layer]: nextActive },
        layerOpacity: nextOpacity,
      };
    }),

  setLayerOpacity: (layer, val) =>
    set((s) => ({
      layerOpacity: { ...s.layerOpacity, [layer]: Math.max(0.05, Math.min(1.0, val)) },
    })),

  setCameraPreset: (preset) =>
    set((s) => ({
      cameraPreset: preset,
      cameraNonce: s.cameraNonce + 1,
    })),

  setHoveredRegion: (rid) => set({ hoveredRegionId: rid }),

  selectRegion: (rid, multi = false, structureId = null) =>
    set((s) => {
      if (!rid || (s.catalog && !s.regionsById[rid])) {
        return { activeRegionId: null, selectedRegionIds: [], selectedStructureId: structureId };
      }
      let nextIds: string[];
      if (multi) {
        nextIds = s.selectedRegionIds.includes(rid) ? s.selectedRegionIds : [...s.selectedRegionIds, rid];
      } else {
        nextIds = [rid];
      }
      return {
        activeRegionId: rid,
        selectedRegionIds: nextIds,
        selectedStructureId: structureId,
      };
    }),

  clearSelectedRegions: () => set({ activeRegionId: null, selectedRegionIds: [], selectedStructureId: null }),

  setSymptomForm: (patch) => set((s) => ({ ...s, ...patch })),

  setFallback2DMode: (enabled) => set({ fallback2DMode: enabled }),

  setSpatialObservations: (obs, doctorCue) =>
    set((s) => ({
      spatialObservations: obs,
      lastDoctorCue: doctorCue !== undefined ? doctorCue : s.lastDoctorCue,
    })),

  resetAnatomySessionState: () =>
    set({
      activeRegionId: null,
      selectedRegionIds: [],
      selectedStructureId: null,
      spatialObservations: [],
      lastDoctorCue: null,
      radiationRegionId: null,
    }),
}));
