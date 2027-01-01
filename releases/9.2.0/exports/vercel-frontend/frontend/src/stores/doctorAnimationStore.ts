import { create } from "zustand";
import {
  DOCTOR_STATE_CLIP_MAP,
  DoctorAnimationState,
  DoctorBackendEvent,
  resolveNextDoctorState,
} from "@/three/animation/DoctorStateMachine";

export interface DoctorAnimationStoreState {
  animationState: DoctorAnimationState;
  activeClip: string;
  activityLabel: string;
  gazeTarget: "PATIENT" | "TABLET" | "DESK_SCREEN" | "BODY_MAP" | "NEUTRAL";
  assetStatus: "LOADING" | "READY" | "FALLBACK_2D" | "ERROR";
  assetDetail: string | null;
  lastTransitionReason: string;
  dispatchEvent: (
    event: DoctorBackendEvent,
    options?: { isSafetyActive?: boolean; isPaused?: boolean; isCompleted?: boolean },
  ) => void;
  setAssetStatus: (status: DoctorAnimationStoreState["assetStatus"], detail?: string | null) => void;
  reset: () => void;
}

export const useDoctorAnimationStore = create<DoctorAnimationStoreState>((set) => ({
  animationState: "BOOTING",
  activeClip: DOCTOR_STATE_CLIP_MAP.BOOTING.primaryClip,
  activityLabel: DOCTOR_STATE_CLIP_MAP.BOOTING.activityLabel,
  gazeTarget: DOCTOR_STATE_CLIP_MAP.BOOTING.gazeTarget,
  assetStatus: "LOADING",
  assetDetail: null,
  lastTransitionReason: "BOOT",

  dispatchEvent: (event, options) =>
    set((s) => {
      const next = resolveNextDoctorState(s.animationState, event, options);
      const spec = DOCTOR_STATE_CLIP_MAP[next];
      if (next === s.animationState && s.lastTransitionReason === event.type) {
        return s;
      }
      return {
        animationState: next,
        activeClip: spec.primaryClip,
        activityLabel: spec.activityLabel,
        gazeTarget: spec.gazeTarget,
        lastTransitionReason: event.type,
      };
    }),

  setAssetStatus: (assetStatus, assetDetail = null) => set({ assetStatus, assetDetail }),

  reset: () =>
    set({
      animationState: "IDLE",
      activeClip: DOCTOR_STATE_CLIP_MAP.IDLE.primaryClip,
      activityLabel: DOCTOR_STATE_CLIP_MAP.IDLE.activityLabel,
      gazeTarget: DOCTOR_STATE_CLIP_MAP.IDLE.gazeTarget,
      lastTransitionReason: "RESET",
    }),
}));
