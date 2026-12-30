import { describe, expect, it } from "vitest";
import { analyzeTranscriptQuantities, hasAmbiguousQuantityRisk } from "@/features/voice/numericalSafety";
import { ALL_ENGLISH_VISEMES, sampleCoarticulatedVisemes } from "@/features/voice/synchronization/coarticulationEngine";
import { planDoctorBehavior } from "@/three/behavior/behaviorPlanner";
import { advanceNaturalBlink, createSeededBlinkState, mixFacialChannels } from "@/three/facial/facialMixer";
import type { SpeechAnimationTimeline } from "@/schemas/api";

const SAMPLE_TIMELINE: SpeechAnimationTimeline = {
  timeline_version: "1.0.0",
  utterance_id: "utt_unit_1",
  normalized_text: "map fever",
  voice_id: "am_michael",
  sample_rate: 24000,
  audio_duration_sec: 1.0,
  alignment_method: "model_emitted_duration",
  alignment_quality_status: "MEASURED_EXACT",
  phonemes: [],
  visemes: [
    { viseme_id: "viseme_sil", start_sec: 0.0, end_sec: 0.1, jaw_hint: 0.0, is_bilabial: false, phonemes: [" "] },
    { viseme_id: "viseme_PP", start_sec: 0.1, end_sec: 0.24, jaw_hint: 0.0, is_bilabial: true, phonemes: ["m"] },
    { viseme_id: "viseme_aa", start_sec: 0.24, end_sec: 0.44, jaw_hint: 0.72, is_bilabial: false, phonemes: ["æ"] },
    { viseme_id: "viseme_PP", start_sec: 0.44, end_sec: 0.56, jaw_hint: 0.0, is_bilabial: true, phonemes: ["p"] },
    { viseme_id: "viseme_sil", start_sec: 0.56, end_sec: 1.0, jaw_hint: 0.0, is_bilabial: false, phonemes: [" "] },
  ],
  valid: true,
};

describe("V7.0-B numericalSafety (Stage-A conservative review)", () => {
  it("flags bare temperature without explicit F/C unit as uncertain", () => {
    const items = analyzeTranscriptQuantities("I have had a temperature of 102 since yesterday.");
    expect(items.some((q) => q.category === "TEMPERATURE" && Boolean(q.missingUnitHint))).toBe(true);
    expect(hasAmbiguousQuantityRisk(items)).toBe(true);
  });

  it("extracts durations, pain scales, dosages, vitals, and number words cleanly", () => {
    const txt = "Pain is 8 out of 10 for four days, took 400 mg ibuprofen, BP 140/90, SpO2 97%.";
    const items = analyzeTranscriptQuantities(txt);
    expect(items.some((q) => q.category === "PAIN_SEVERITY")).toBe(true);
    expect(items.some((q) => q.category === "DURATION")).toBe(true);
    expect(items.some((q) => q.category === "MEDICATION_DOSE")).toBe(true);
    expect(items.some((q) => q.category === "VITAL_MEASUREMENT")).toBe(true);
  });

  it("marks negated quantities explicitly without dropping negation cue", () => {
    const items = analyzeTranscriptQuantities("No fever of 101 F today, no vomiting.");
    const temp = items.find((q) => q.category === "TEMPERATURE");
    expect(temp?.negated).toBe(true);
  });
});

describe("V7.0-B coarticulationEngine", () => {
  it("returns 15 distinct English viseme channels and preserves bilabial closure", () => {
    expect(ALL_ENGLISH_VISEMES).toHaveLength(15);
    const framePP = sampleCoarticulatedVisemes(SAMPLE_TIMELINE, 0.17, 1.0, [], false);
    expect(framePP.source).toBe("MEASURED_EXACT");
    expect(framePP.dominantViseme).toBe("viseme_PP");
    expect(framePP.isBilabialClosed).toBe(true);
    expect(framePP.jawWeight).toBeLessThan(0.15);

    const frameAA = sampleCoarticulatedVisemes(SAMPLE_TIMELINE, 0.34, 1.0, [], false);
    expect(frameAA.dominantViseme).toBe("viseme_aa");
    expect(frameAA.jawWeight).toBeGreaterThan(0.05);

    const frameSil = sampleCoarticulatedVisemes(SAMPLE_TIMELINE, 0.85, 1.0, [], false);
    expect(frameSil.source).toBe("SILENCE");
    expect(frameSil.jawWeight).toBe(0);
  });

  it("falls back explicitly to ENVELOPE_FALLBACK when timeline missing or invalid", () => {
    const invalid: SpeechAnimationTimeline = { ...SAMPLE_TIMELINE, valid: false };
    const env = [0, 0.5, 0.8, 0.1];
    const fb = sampleCoarticulatedVisemes(invalid, 0.12, 1.0, env, false);
    expect(fb.source).toBe("ENVELOPE_FALLBACK");
    expect(fb.jawWeight).toBeGreaterThan(0.1);
  });

  it("handles speed scaling and NaN audio clock safely without NaN morphs", () => {
    const f = sampleCoarticulatedVisemes(SAMPLE_TIMELINE, Number.NaN, 1.25, [], false);
    expect(Number.isFinite(f.jawWeight)).toBe(true);
    for (const v of Object.values(f.weights)) {
      expect(Number.isFinite(v)).toBe(true);
      expect(v).toBeGreaterThanOrEqual(0);
      expect(v).toBeLessThanOrEqual(1);
    }
  });
});

describe("V7.0-B behaviorPlanner (9-level priority)", () => {
  const baseCtx = {
    doctorState: "IDLE" as const,
    isSafetyEscalated: false,
    isSessionEnded: false,
    isPaused: false,
    isSpeechPlaying: false,
    isMicrophoneRecording: false,
    isBackendProcessing: false,
    pendingProposalCount: 0,
    confirmedCount: 0,
    bodyMapOpen: false,
    summaryViewOpen: false,
    clarificationActive: false,
  };

  it("preempts active speech, listening, and body-map when safety is escalated", () => {
    const p = planDoctorBehavior({
      ...baseCtx,
      isSafetyEscalated: true,
      isSpeechPlaying: true,
      isMicrophoneRecording: true,
      bodyMapOpen: true,
    });
    expect(p.priorityLevel).toBe(1);
    expect(p.resolvedState).toBe("SAFETY_ALERT");
    expect(p.clipName).toBe("CONCERNED");
    expect(p.allowSubtleNod).toBe(false);
  });

  it("disables agreement nodding while patient microphone is recording", () => {
    const p = planDoctorBehavior({ ...baseCtx, isMicrophoneRecording: true });
    expect(p.priorityLevel).toBe(5);
    expect(p.clipName).toBe("LISTENING");
    expect(p.allowSubtleNod).toBe(false);
    expect(p.allowLipSync).toBe(false);
  });

  it("routes BODY_MAP_INDICATE and SUMMARY_EXPLAIN cleanly", () => {
    const bm = planDoctorBehavior({ ...baseCtx, bodyMapOpen: true });
    expect(bm.clipName).toBe("BODY_MAP_INDICATE");
    expect(bm.gazeTarget).toBe("BODY_MAP");

    const sum = planDoctorBehavior({ ...baseCtx, isSessionEnded: true, summaryViewOpen: true });
    expect(sum.clipName).toBe("SUMMARY_EXPLAIN");
  });
});

describe("V7.0-B facialMixer (seeded double-blink + channel bounds)", () => {
  it("produces deterministic bounded blinks with occasional double-blinks", () => {
    const b1 = createSeededBlinkState(1337);
    const b2 = createSeededBlinkState(1337);
    const seq1: number[] = [];
    const seq2: number[] = [];
    for (let i = 0; i < 600; i++) {
      seq1.push(advanceNaturalBlink(b1, 0.05, true));
      seq2.push(advanceNaturalBlink(b2, 0.05, true));
    }
    expect(seq1).toEqual(seq2);
    expect(b1.blinkCount).toBeGreaterThanOrEqual(5);
    expect(seq1.every((w) => w >= 0 && w <= 1)).toBe(true);
  });

  it("suppresses smiling mouth targets during bilabial closure while keeping blink alive", () => {
    const speech = sampleCoarticulatedVisemes(SAMPLE_TIMELINE, 0.17, 1.0, [], false);
    const mixed = mixFacialChannels({
      speech,
      isSpeaking: true,
      blinkWeight: 0.9,
      expression: "warm_greeting",
      gazeTarget: "PATIENT",
    });
    expect(mixed.invalidCount).toBe(0);
    expect(mixed.morphs.eyeBlinkLeft).toBe(0.9);
    expect(mixed.morphs.mouthSmileLeft).toBe(0);
    expect(mixed.morphs.viseme_PP).toBeGreaterThan(0.35);
  });
});
