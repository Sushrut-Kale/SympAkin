import { describe, it, expect } from "vitest";
import {
  DOCTOR_STATE_CLIP_MAP,
  DoctorAnimationState,
  resolveNextDoctorState,
} from "@/three/animation/DoctorStateMachine";
import { AdaptiveQualityGovernor } from "@/three/performance/PerformanceController";

describe("Doctor Animation State Machine & Priority Guards", () => {
  it("immediately preempts any lower state on SAFETY_ESCALATION", () => {
    const states: DoctorAnimationState[] = ["IDLE", "GREETING", "LISTENING", "NOTE_TAKING", "PROCESSING", "ASKING", "PAUSED"];
    for (const s of states) {
      expect(resolveNextDoctorState(s, { type: "SAFETY_ESCALATION" }, { isSafetyActive: true })).toBe("SAFETY_ALERT");
    }
  });

  it("recovers cleanly from REQUEST_FAILED without staying stuck in PROCESSING", () => {
    const err = resolveNextDoctorState("PROCESSING", { type: "REQUEST_FAILED" });
    expect(err).toBe("ERROR");
    expect(resolveNextDoctorState(err, { type: "ERROR_RECOVERED" })).toBe("IDLE");
    expect(resolveNextDoctorState(err, { type: "ERROR_RECOVERED" }, { isPaused: true })).toBe("PAUSED");
  });

  it("maps every animation state to a defined glTF clip name and gaze target", () => {
    for (const st of Object.keys(DOCTOR_STATE_CLIP_MAP) as DoctorAnimationState[]) {
      const spec = DOCTOR_STATE_CLIP_MAP[st];
      expect(spec.primaryClip.length).toBeGreaterThan(2);
      expect(["PATIENT", "TABLET", "DESK_SCREEN", "NEUTRAL"]).toContain(spec.gazeTarget);
    }
  });

  it("transitions smoothly across consultation lifecycle events", () => {
    let st: DoctorAnimationState = "BOOTING";
    st = resolveNextDoctorState(st, { type: "SCENE_READY" });
    expect(st).toBe("IDLE");
    st = resolveNextDoctorState(st, { type: "CONSULTATION_STARTED" });
    expect(st).toBe("GREETING");
    st = resolveNextDoctorState(st, { type: "INPUT_TYPING" });
    expect(st).toBe("LISTENING");
    st = resolveNextDoctorState(st, { type: "INPUT_SUBMITTED" });
    expect(st).toBe("NOTE_TAKING");
    st = resolveNextDoctorState(st, { type: "NLP_REQUEST_ACTIVE" });
    expect(st).toBe("PROCESSING");
    st = resolveNextDoctorState(st, { type: "PROPOSALS_RECEIVED" });
    expect(st).toBe("AWAITING_CONFIRMATION");
    st = resolveNextDoctorState(st, { type: "QUESTION_RECEIVED" });
    expect(st).toBe("ASKING");
    st = resolveNextDoctorState(st, { type: "SUMMARY_RECEIVED" });
    expect(st).toBe("EXPLAINING");
    st = resolveNextDoctorState(st, { type: "SESSION_COMPLETED" }, { isCompleted: true });
    expect(st).toBe("COMPLETED");
  });

  it("adapts quality downward only smoothly after sustained low FPS without jitter", () => {
    const gov = new AdaptiveQualityGovernor();
    for (let i = 0; i < 60; i++) {
      gov.recordFrameDelta(55); // ~18.2 FPS
    }
    expect(gov.maybeAdjustQuality("AUTO", "HIGH", 6000)).toBe("BALANCED");
    // Cooldown prevents immediate thrashing
    expect(gov.maybeAdjustQuality("AUTO", "BALANCED", 7000)).toBe("BALANCED");
  });
});
