import { create } from "zustand";

export type CameraPresetId = "PATIENT_EYE" | "DOCTOR_FOCUS" | "ROOM_WIDE" | "TABLET_FOCUS";

export interface CameraPresetConfig {
  id: CameraPresetId;
  label: string;
  position: [number, number, number];
  target: [number, number, number];
  fov: number;
}

export const CAMERA_PRESETS: Record<CameraPresetId, CameraPresetConfig> = {
  PATIENT_EYE: {
    id: "PATIENT_EYE",
    label: "Patient Eye View",
    position: [0.0, 1.32, 1.85],
    target: [0.0, 1.24, -0.45],
    fov: 38,
  },
  DOCTOR_FOCUS: {
    id: "DOCTOR_FOCUS",
    label: "Doctor Close View",
    position: [0.16, 1.35, 1.18],
    target: [0.0, 1.28, -0.52],
    fov: 34,
  },
  ROOM_WIDE: {
    id: "ROOM_WIDE",
    label: "Consultation Room",
    position: [-0.95, 1.56, 2.55],
    target: [0.0, 1.08, -0.25],
    fov: 45,
  },
  TABLET_FOCUS: {
    id: "TABLET_FOCUS",
    label: "Consultation Tablet",
    position: [0.42, 1.22, 0.72],
    target: [0.18, 0.80, -0.05],
    fov: 36,
  },
};

export interface CameraStoreState {
  preset: CameraPresetId;
  fullscreenViewport: boolean;
  resetCounter: number;
  setPreset: (preset: CameraPresetId) => void;
  setFullscreenViewport: (v: boolean) => void;
  resetView: () => void;
}

export const useCameraStore = create<CameraStoreState>((set) => ({
  preset: "PATIENT_EYE",
  fullscreenViewport: false,
  resetCounter: 0,
  setPreset: (preset) => set({ preset }),
  setFullscreenViewport: (fullscreenViewport) => set({ fullscreenViewport }),
  resetView: () => set((s) => ({ preset: "PATIENT_EYE", resetCounter: s.resetCounter + 1 })),
}));
