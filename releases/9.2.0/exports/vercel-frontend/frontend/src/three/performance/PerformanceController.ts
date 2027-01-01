import { GraphicsQualityMode } from "@/stores/preferencesStore";

export interface QualityPresetSettings {
  tier: "HIGH" | "BALANCED" | "LOW" | "2D_FALLBACK";
  dpr: [number, number];
  shadows: boolean;
  shadowMapSize: 1024 | 512 | 256;
  targetFps: number;
  lodIndex: 0 | 1 | 2;
  animationHz: 60 | 30 | 20;
  envIntensity: number;
}

export const QUALITY_PRESETS: Record<QualityPresetSettings["tier"], QualityPresetSettings> = {
  HIGH: {
    tier: "HIGH",
    dpr: [1, 2],
    shadows: true,
    shadowMapSize: 1024,
    targetFps: 60,
    lodIndex: 0,
    animationHz: 60,
    envIntensity: 0.72,
  },
  BALANCED: {
    tier: "BALANCED",
    dpr: [1, 1.5],
    shadows: true,
    shadowMapSize: 512,
    targetFps: 45,
    lodIndex: 1,
    animationHz: 30,
    envIntensity: 0.65,
  },
  LOW: {
    tier: "LOW",
    dpr: [0.85, 1],
    shadows: false,
    shadowMapSize: 256,
    targetFps: 30,
    lodIndex: 2,
    animationHz: 20,
    envIntensity: 0.55,
  },
  "2D_FALLBACK": {
    tier: "2D_FALLBACK",
    dpr: [1, 1],
    shadows: false,
    shadowMapSize: 256,
    targetFps: 0,
    lodIndex: 2,
    animationHz: 20,
    envIntensity: 0.5,
  },
};

export interface RuntimePerfSample {
  fps: number;
  frameTimeMs: number;
  p95FrameTimeMs: number;
  drawCalls: number;
  triangles: number;
  textures: number;
  geometries: number;
}

/** Smoothly evaluates AUTO quality with hysteresis so quality never oscillates every second. */
export class AdaptiveQualityGovernor {
  private lastSwitchMs = 0;
  private readonly cooldownMs = 5000;
  private frameTimes: number[] = [];

  reset(): void {
    this.frameTimes = [];
  }

  recordFrameDelta(deltaMs: number): void {
    if (!Number.isFinite(deltaMs) || deltaMs <= 0 || deltaMs > 2000) return;
    this.frameTimes.push(deltaMs);
    if (this.frameTimes.length > 90) {
      this.frameTimes.shift();
    }
  }

  getMetrics(): { fps: number; meanMs: number; p95Ms: number } {
    if (this.frameTimes.length === 0) return { fps: 0, meanMs: 0, p95Ms: 0 };
    const sorted = [...this.frameTimes].sort((a, b) => a - b);
    const mean = sorted.reduce((acc, v) => acc + v, 0) / sorted.length;
    const p95 = sorted[Math.min(sorted.length - 1, Math.floor(sorted.length * 0.95))] ?? mean;
    return {
      fps: mean > 0 ? Math.round((1000 / mean) * 10) / 10 : 0,
      meanMs: Math.round(mean * 100) / 100,
      p95Ms: Math.round(p95 * 100) / 100,
    };
  }

  maybeAdjustQuality(
    configuredMode: GraphicsQualityMode,
    currentTier: QualityPresetSettings["tier"],
    nowMs: number,
  ): QualityPresetSettings["tier"] {
    if (configuredMode !== "AUTO") {
      return configuredMode;
    }
    if (this.frameTimes.length < 45 || nowMs - this.lastSwitchMs < this.cooldownMs) {
      return currentTier;
    }
    const { fps } = this.getMetrics();
    if (fps < 26 && currentTier === "HIGH") {
      this.lastSwitchMs = nowMs;
      return "BALANCED";
    }
    if (fps < 20 && currentTier === "BALANCED") {
      this.lastSwitchMs = nowMs;
      return "LOW";
    }
    if (fps > 52 && currentTier === "BALANCED") {
      this.lastSwitchMs = nowMs;
      return "HIGH";
    }
    return currentTier;
  }
}

let webglAvailable: boolean | undefined;

export function detectWebGLSupport(): boolean {
  if (typeof document === "undefined") return false;
  if (typeof navigator !== "undefined" && /jsdom/i.test(navigator.userAgent)) return false;
  try {
    if (webglAvailable !== undefined) return webglAvailable;
    const canvas = document.createElement("canvas");
    const gl = canvas.getContext("webgl2");
    webglAvailable = Boolean(gl);
    gl?.getExtension("WEBGL_lose_context")?.loseContext();
    return webglAvailable;
  } catch {
    return false;
  }
}
