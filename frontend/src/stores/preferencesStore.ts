import { create } from "zustand";

export type GraphicsQualityMode = "AUTO" | "HIGH" | "BALANCED" | "LOW" | "2D_FALLBACK";

export interface PreferencesState {
  qualityMode: GraphicsQualityMode;
  resolvedQualityTier: "HIGH" | "BALANCED" | "LOW" | "2D_FALLBACK";
  reducedMotion: boolean;
  textScale: 1 | 1.15 | 1.3;
  highContrast: boolean;
  language: "en";
  soundEffectsEnabled: boolean;
  setQualityMode: (mode: GraphicsQualityMode) => void;
  setResolvedQualityTier: (tier: "HIGH" | "BALANCED" | "LOW" | "2D_FALLBACK") => void;
  setReducedMotion: (v: boolean) => void;
  setTextScale: (v: 1 | 1.15 | 1.3) => void;
  setHighContrast: (v: boolean) => void;
}

const prefersReducedInitial =
  typeof window !== "undefined" &&
  typeof window.matchMedia === "function" &&
  window.matchMedia("(prefers-reduced-motion: reduce)").matches;

export const usePreferencesStore = create<PreferencesState>((set) => ({
  qualityMode: "AUTO",
  resolvedQualityTier: "BALANCED", // Section 32 provisional default before hardware governor promotes to HIGH
  reducedMotion: prefersReducedInitial,
  textScale: 1,
  highContrast: false,
  language: "en",
  soundEffectsEnabled: false,
  setQualityMode: (qualityMode) =>
    set(() => ({
      qualityMode,
      resolvedQualityTier: qualityMode === "AUTO" ? "BALANCED" : qualityMode,
    })),
  setResolvedQualityTier: (resolvedQualityTier) => set({ resolvedQualityTier }),
  setReducedMotion: (reducedMotion) => set({ reducedMotion }),
  setTextScale: (textScale) => set({ textScale }),
  setHighContrast: (highContrast) => set({ highContrast }),
}));
