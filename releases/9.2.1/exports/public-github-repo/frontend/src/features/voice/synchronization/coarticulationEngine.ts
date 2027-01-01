import { SpeechAnimationTimeline } from "@/schemas/api";

export const ALL_ENGLISH_VISEMES = [
  "viseme_sil",
  "viseme_PP",
  "viseme_FF",
  "viseme_TH",
  "viseme_DD",
  "viseme_kk",
  "viseme_CH",
  "viseme_SS",
  "viseme_nn",
  "viseme_RR",
  "viseme_aa",
  "viseme_E",
  "viseme_I",
  "viseme_O",
  "viseme_U",
] as const;

export type EnglishVisemeId = (typeof ALL_ENGLISH_VISEMES)[number];

export interface CoarticulatedFrame {
  weights: Record<string, number>;
  jawWeight: number;
  dominantViseme: string;
  dominantWeight: number;
  isBilabialClosed: boolean;
  source: "MEASURED_EXACT" | "MODEL_DERIVED_DURATION" | "ALIGNED_APPROXIMATE" | "ENVELOPE_FALLBACK" | "SILENCE";
  audioTimeSec: number;
  invalidWeightCount: number;
}

function clamp01(v: number): number {
  if (!Number.isFinite(v)) return 0;
  return v < 0 ? 0 : v > 1 ? 1 : v;
}

function smoothstep(edge0: number, edge1: number, x: number): number {
  const denom = edge1 - edge0;
  if (Math.abs(denom) < 1e-6) return x >= edge1 ? 1 : 0;
  const t = clamp01((x - edge0) / denom);
  return t * t * (3 - 2 * t);
}

/**
 * Pure audio-clock-driven anticipatory coarticulation sampler (V7.0-B Section 22 & 23).
 * Never relies on wall-clock timers; strictly samples `audioTimeSec` from the playing HTMLAudioElement.
 */
export function sampleCoarticulatedVisemes(
  timeline: SpeechAnimationTimeline | null,
  audioTimeSec: number,
  speechRate = 1.0,
  envelope50ms: number[] = [],
  reducedMotion = false,
): CoarticulatedFrame {
  const safeT = Number.isFinite(audioTimeSec) ? Math.max(0, audioTimeSec) : 0;
  const weights: Record<string, number> = {};
  for (const vid of ALL_ENGLISH_VISEMES) weights[vid] = 0;

  // Validate timeline usability; fall back cleanly to RMS envelope ONLY when timeline absent/invalid
  const hasValidTimeline = Boolean(
    timeline &&
      timeline.valid !== false &&
      Array.isArray(timeline.visemes) &&
      timeline.visemes.length > 0 &&
      Number.isFinite(timeline.audio_duration_sec) &&
      timeline.audio_duration_sec > 0,
  );

  if (!hasValidTimeline || !timeline) {
    if (envelope50ms.length > 0) {
      const idx = Math.min(envelope50ms.length - 1, Math.floor(safeT / 0.05));
      const amp = clamp01((envelope50ms[idx] ?? 0) * (reducedMotion ? 0.35 : 0.72));
      weights.viseme_aa = amp * 0.55;
      return {
        weights,
        jawWeight: amp * 0.65,
        dominantViseme: amp > 0.08 ? "viseme_aa" : "viseme_sil",
        dominantWeight: amp,
        isBilabialClosed: false,
        source: "ENVELOPE_FALLBACK",
        audioTimeSec: safeT,
        invalidWeightCount: 0,
      };
    }
    return {
      weights,
      jawWeight: 0,
      dominantViseme: "viseme_sil",
      dominantWeight: 0,
      isBilabialClosed: false,
      source: "SILENCE",
      audioTimeSec: safeT,
      invalidWeightCount: 0,
    };
  }

  // Note: HTMLAudioElement playbackRate already scales currentTime along waveform timeline duration.
  const rateScale = clamp01(1 / Math.max(0.75, Math.min(1.35, speechRate))) * 0.5 + 0.5;
  const leadSec = 0.040 * rateScale; // anticipatory lip shaping before phoneme onset
  const releaseSec = 0.062 * rateScale; // smooth decay into neighboring articulation

  let totalActive = 0;
  let jawAccum = 0;
  let bilabialPower = 0;
  let invalidCount = 0;

  for (const span of timeline.visemes) {
    if (!Number.isFinite(span.start_sec) || !Number.isFinite(span.end_sec) || span.end_sec < span.start_sec) {
      invalidCount += 1;
      continue;
    }
    const st = span.start_sec;
    const en = Math.max(st + 0.02, span.end_sec);
    const dur = en - st;
    const effLead = Math.min(leadSec, dur * 0.45);
    const effRel = Math.min(releaseSec, span.viseme_id === "viseme_PP" ? 0.032 : dur * 0.55);

    if (safeT < st - effLead || safeT > en + effRel) continue;

    let env = 0;
    if (safeT < st) {
      env = smoothstep(st - effLead, st, safeT);
    } else if (safeT <= en) {
      env = 1;
    } else {
      env = 1 - smoothstep(en, en + effRel, safeT);
    }

    if (env <= 0.001) continue;
    const vid = span.viseme_id;
    if (vid === "viseme_sil") continue;

    // Firm lip seal for bilabials (P/B/M) while keeping open-jaw vowels calm & conversational
    const isBilab = vid === "viseme_PP" || Boolean(span.is_bilabial);
    const perVisScale = reducedMotion ? (isBilab ? 0.45 : 0.24) : isBilab ? 0.80 : 0.42;
    const prev = weights[vid] ?? 0;
    const target = clamp01(Math.max(prev, env * perVisScale));
    weights[vid] = target;
    totalActive += target;
    const jHint = Number.isFinite(span.jaw_hint) ? Number(span.jaw_hint) : 0.25;
    jawAccum += target * jHint;
    if (isBilab) {
      bilabialPower = Math.max(bilabialPower, target);
    }
  }

  // Strictly preserve bilabial closure (P/B/M): attenuate competing open vowels/jaw during closure peak
  const isBilabialClosed = bilabialPower > 0.42;
  if (bilabialPower > 0.25) {
    const suppress = clamp01(1 - (bilabialPower - 0.22) * 1.85);
    jawAccum *= suppress;
    for (const vid of ALL_ENGLISH_VISEMES) {
      if (vid !== "viseme_PP" && vid !== "viseme_sil") {
        weights[vid] = clamp01((weights[vid] ?? 0) * suppress);
      }
    }
  }

  // Normalize excess overlap smoothly without erasing primary target
  const maxW = Math.max(...Object.values(weights));
  if (totalActive > 1.35 && maxW > 0.01) {
    const scale = 1.35 / totalActive;
    for (const vid of ALL_ENGLISH_VISEMES) {
      weights[vid] = clamp01((weights[vid] ?? 0) * Math.max(0.55, scale));
    }
  }

  let dominantViseme = "viseme_sil";
  let dominantWeight = 0;
  for (const vid of ALL_ENGLISH_VISEMES) {
    const w = weights[vid] ?? 0;
    if (w > dominantWeight) {
      dominantWeight = w;
      dominantViseme = vid;
    }
  }

  const jawWeight = clamp01(jawAccum * 0.22 * (reducedMotion ? 0.55 : 1.0));
  const src =
    timeline.alignment_quality_status === "MEASURED_EXACT"
      ? "MEASURED_EXACT"
      : timeline.alignment_quality_status === "MODEL_DERIVED_DURATION"
        ? "MODEL_DERIVED_DURATION"
        : "ALIGNED_APPROXIMATE";

  return {
    weights,
    jawWeight,
    dominantViseme,
    dominantWeight: clamp01(dominantWeight),
    isBilabialClosed,
    source: dominantWeight < 0.04 ? "SILENCE" : src,
    audioTimeSec: safeT,
    invalidWeightCount: invalidCount,
  };
}
