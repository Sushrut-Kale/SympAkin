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
    position: [0.0, 1.32, 1.72],
    target: [0.0, 1.16, -0.45],
    fov: 38,
  },
  DOCTOR_FOCUS: {
    id: "DOCTOR_FOCUS",
    label: "Doctor Close View",
    position: [-0.14, 1.34, 1.04],
    target: [0.0, 1.28, -0.56],
    fov: 33,
  },
  ROOM_WIDE: {
    id: "ROOM_WIDE",
    label: "Consultation Room",
    position: [-1.05, 1.54, 2.48],
    target: [0.05, 1.06, -0.32],
    fov: 44,
  },
  TABLET_FOCUS: {
    id: "TABLET_FOCUS",
    label: "Consultation Tablet",
    position: [-0.36, 1.18, 0.56],
    target: [-0.16, 0.77, -0.22],
    fov: 34,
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
