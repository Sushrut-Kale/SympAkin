import { CoarticulatedFrame, ALL_ENGLISH_VISEMES } from "@/features/voice/synchronization/coarticulationEngine";
import { ExpressionPreset, ExtendedGazeTarget } from "@/three/behavior/behaviorPlanner";

export interface BlinkState {
  timerSec: number;
  nextBlinkSec: number;
  blinkCount: number;
  doubleBlinkPending: boolean;
  seedState: number;
}

export function createSeededBlinkState(seed = 1337): BlinkState {
  return {
    timerSec: 0,
    nextBlinkSec: 2.9,
    blinkCount: 0,
    doubleBlinkPending: false,
    seedState: seed >>> 0,
  };
}

function nextRand01(state: BlinkState): number {
  // Deterministic Mulberry-style LCG for reproducible testing (Section 28)
  state.seedState = (Math.imul(state.seedState, 1664525) + 1013904223) >>> 0;
  return state.seedState / 4294967296;
}

export function advanceNaturalBlink(state: BlinkState, dt: number, enabled: boolean): number {
  if (!enabled) return 0;
  state.timerSec += dt;
  if (state.timerSec < state.nextBlinkSec) return 0;

  const elapsed = state.timerSec - state.nextBlinkSec;
  const dur = 0.165;
  if (elapsed < dur) {
    return Math.sin((elapsed / dur) * Math.PI);
  }

  state.blinkCount += 1;
  state.timerSec = 0;
  if (state.doubleBlinkPending) {
    state.doubleBlinkPending = false;
    state.nextBlinkSec = 2.6 + nextRand01(state) * 2.5;
  } else if (nextRand01(state) < 0.20) {
    state.doubleBlinkPending = true;
    state.nextBlinkSec = 0.14;
  } else {
    state.nextBlinkSec = 2.4 + nextRand01(state) * 2.8;
  }
  return 0;
}

export const GAZE_OFFSETS: Record<ExtendedGazeTarget, { yawRad: number; pitchRad: number; eyeLook: Record<string, number> }> = {
  PATIENT: { yawRad: 0.0, pitchRad: 0.0, eyeLook: {} },
  TABLET: { yawRad: -0.09, pitchRad: 0.11, eyeLook: { eyeLookDownLeft: 0.55, eyeLookDownRight: 0.55, eyeLookInLeft: 0.20, eyeLookOutRight: 0.20 } },
  DESK_SCREEN: { yawRad: 0.13, pitchRad: 0.05, eyeLook: { eyeLookOutLeft: 0.35, eyeLookInRight: 0.35, eyeLookDownLeft: 0.25, eyeLookDownRight: 0.25 } },
  BODY_MAP: { yawRad: -0.14, pitchRad: 0.04, eyeLook: { eyeLookInLeft: 0.38, eyeLookOutRight: 0.38 } },
  NEUTRAL: { yawRad: 0.0, pitchRad: 0.02, eyeLook: {} },
};

const EXPRESSION_TARGETS: Record<ExpressionPreset, Record<string, number>> = {
  neutral: {},
  warm_greeting: { mouthSmileLeft: 0.22, mouthSmileRight: 0.22, cheekSquintLeft: 0.16, cheekSquintRight: 0.16, browInnerUp: 0.08 },
  attentive: { mouthSmileLeft: 0.08, mouthSmileRight: 0.08, browInnerUp: 0.06, eyeWideLeft: 0.05, eyeWideRight: 0.05 },
  thoughtful: { browDownLeft: 0.18, browDownRight: 0.18, eyeSquintLeft: 0.12, eyeSquintRight: 0.12 },
  inquiring: { browInnerUp: 0.24, browOuterUpLeft: 0.14, browOuterUpRight: 0.14, mouthSmileLeft: 0.06, mouthSmileRight: 0.06 },
  concerned: { browInnerUp: 0.28, browDownLeft: 0.16, browDownRight: 0.16, mouthFrownLeft: 0.16, mouthFrownRight: 0.16, eyeSquintLeft: 0.08, eyeSquintRight: 0.08 },
  explaining: { mouthSmileLeft: 0.14, mouthSmileRight: 0.14, browInnerUp: 0.10, cheekSquintLeft: 0.08, cheekSquintRight: 0.08 },
};

export interface MixedFacialWeights {
  morphs: Record<string, number>;
  invalidCount: number;
}

/**
 * Independent multi-channel facial mixer (V7.0-B Section 24).
 * Ensures blinking & gaze stay alive during speech, while expressions NEVER override bilabial closures.
 */
export function mixFacialChannels(params: {
  speech: CoarticulatedFrame | null;
  isSpeaking: boolean;
  blinkWeight: number;
  expression: ExpressionPreset;
  gazeTarget: ExtendedGazeTarget;
}): MixedFacialWeights {
  const morphs: Record<string, number> = {};
  let invalidCount = 0;

  const setBounded = (k: string, raw: number) => {
    if (!Number.isFinite(raw)) {
      invalidCount += 1;
      morphs[k] = 0;
      return;
    }
    morphs[k] = raw < 0 ? 0 : raw > 1 ? 1 : raw;
  };

  // Channel 1: Expressions (mouth targets softened during speech & muted during bilabial closure)
  const exprMap = EXPRESSION_TARGETS[params.expression] ?? {};
  const mouthExprAtten = params.speech?.isBilabialClosed ? 0.0 : params.isSpeaking ? 0.35 : 1.0;
  for (const [k, v] of Object.entries(exprMap)) {
    const isMouth = k.startsWith("mouth");
    setBounded(k, isMouth ? v * mouthExprAtten : v);
  }

  // Channel 2: Gaze-coupled eyelid targets
  const gaze = GAZE_OFFSETS[params.gazeTarget] ?? GAZE_OFFSETS.PATIENT;
  for (const [k, v] of Object.entries(gaze.eyeLook)) {
    setBounded(k, v);
  }

  // Channel 3: Blinking (always highest eyelid priority so speech never freezes blinking)
  const bw = Number.isFinite(params.blinkWeight) ? Math.max(0, Math.min(1, params.blinkWeight)) : 0;
  setBounded("eyeBlinkLeft", bw);
  setBounded("eyeBlinkRight", bw);

  // Channel 4: Speech visemes & jaw articulation
  for (const vid of ALL_ENGLISH_VISEMES) {
    setBounded(vid, params.isSpeaking && params.speech ? (params.speech.weights[vid] ?? 0) : 0);
  }
  setBounded("jawOpen", params.isSpeaking && params.speech ? params.speech.jawWeight : 0);

  if (params.speech?.invalidWeightCount) {
    invalidCount += params.speech.invalidWeightCount;
  }
  return { morphs, invalidCount };
}
