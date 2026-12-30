/**
 * SympAkin V6.0-A Deterministic Doctor Animation State Machine
 * Section 18-20: Strict separation from medical state, priority preemption, no abrupt interrupts.
 */

export type DoctorAnimationState =
  | "BOOTING"
  | "IDLE"
  | "GREETING"
  | "LISTENING"
  | "NOTE_TAKING"
  | "PROCESSING"
  | "ASKING"
  | "CLARIFYING"
  | "AWAITING_CONFIRMATION"
  | "EXPLAINING"
  | "SPEAKING"
  | "SAFETY_ALERT"
  | "PAUSED"
  | "COMPLETED"
  | "ERROR";

export type DoctorAnimationClipName =
  | "IDLE_SEATED"
  | "GREETING"
  | "LISTENING"
  | "ATTENTIVE_NOD"
  | "NOTE_TAKING"
  | "TABLET_READING"
  | "PROCESSING"
  | "ASKING_QUESTION"
  | "EXPLAINING"
  | "CLARIFYING"
  | "WAITING_FOR_CONFIRMATION"
  | "ACKNOWLEDGING"
  | "CONCERNED"
  | "SESSION_COMPLETE"
  | "FAREWELL"
  | "BODY_MAP_INDICATE"
  | "SUMMARY_EXPLAIN";

export type DoctorBackendEvent =
  | { type: "SCENE_BOOT" }
  | { type: "SCENE_READY" }
  | { type: "CONSULTATION_STARTED" }
  | { type: "INPUT_TYPING" }
  | { type: "INPUT_SUBMITTED" }
  | { type: "NLP_REQUEST_ACTIVE" }
  | { type: "PROPOSALS_RECEIVED" }
  | { type: "CLARIFICATION_REQUESTED" }
  | { type: "QUESTION_RECEIVED" }
  | { type: "OBSERVATION_CONFIRMED" }
  | { type: "SUMMARY_RECEIVED" }
  | { type: "TTS_SPEECH_ACTIVE"; active: boolean }
  | { type: "SAFETY_ESCALATION" }
  | { type: "SESSION_PAUSED" }
  | { type: "SESSION_RESUMED" }
  | { type: "SESSION_COMPLETED" }
  | { type: "REQUEST_FAILED" }
  | { type: "ERROR_RECOVERED" }
  | { type: "IDLE_TIMEOUT" };

/**
 * Section 20 transition priority hierarchy (lower number = higher priority):
 * 1. Safety alert  2. Session termination  3. Error recovery  4. Pause
 * 5. Active speech  6. Clarification  7. Evidence confirmation  8. Processing
 * 9. Note-taking  10. Listening  11. Idle
 */
export const STATE_PRIORITY: Record<DoctorAnimationState, number> = {
  SAFETY_ALERT: 1,
  COMPLETED: 2,
  ERROR: 3,
  PAUSED: 4,
  SPEAKING: 5,
  CLARIFYING: 6,
  AWAITING_CONFIRMATION: 7,
  PROCESSING: 8,
  NOTE_TAKING: 9,
  ASKING: 9,
  EXPLAINING: 9,
  GREETING: 9,
  LISTENING: 10,
  IDLE: 11,
  BOOTING: 12,
};

export interface StateToClipMapping {
  primaryClip: DoctorAnimationClipName;
  secondaryOneShot?: DoctorAnimationClipName;
  fadeSeconds: number;
  loopOnce: boolean;
  activityLabel: string;
  gazeTarget: "PATIENT" | "TABLET" | "DESK_SCREEN" | "BODY_MAP" | "NEUTRAL";
}

export const DOCTOR_STATE_CLIP_MAP: Record<DoctorAnimationState, StateToClipMapping> = {
  BOOTING: { primaryClip: "IDLE_SEATED", fadeSeconds: 0.2, loopOnce: false, activityLabel: "Preparing consultation room", gazeTarget: "NEUTRAL" },
  IDLE: { primaryClip: "IDLE_SEATED", fadeSeconds: 0.45, loopOnce: false, activityLabel: "Attentive and ready", gazeTarget: "PATIENT" },
  GREETING: { primaryClip: "GREETING", fadeSeconds: 0.3, loopOnce: true, activityLabel: "Welcoming you to consultation", gazeTarget: "PATIENT" },
  LISTENING: { primaryClip: "LISTENING", fadeSeconds: 0.3, loopOnce: false, activityLabel: "Listening carefully", gazeTarget: "PATIENT" },
  NOTE_TAKING: { primaryClip: "NOTE_TAKING", fadeSeconds: 0.28, loopOnce: false, activityLabel: "Recording observations on tablet", gazeTarget: "TABLET" },
  PROCESSING: { primaryClip: "PROCESSING", secondaryOneShot: "TABLET_READING", fadeSeconds: 0.35, loopOnce: false, activityLabel: "Analyzing structured clinical evidence", gazeTarget: "TABLET" },
  ASKING: { primaryClip: "ASKING_QUESTION", fadeSeconds: 0.32, loopOnce: false, activityLabel: "Asking an adaptive follow-up question", gazeTarget: "PATIENT" },
  CLARIFYING: { primaryClip: "CLARIFYING", fadeSeconds: 0.3, loopOnce: false, activityLabel: "Requesting symptom clarification", gazeTarget: "PATIENT" },
  AWAITING_CONFIRMATION: { primaryClip: "WAITING_FOR_CONFIRMATION", fadeSeconds: 0.35, loopOnce: false, activityLabel: "Waiting for your evidence confirmation", gazeTarget: "TABLET" },
  EXPLAINING: { primaryClip: "EXPLAINING", fadeSeconds: 0.35, loopOnce: false, activityLabel: "Reviewing research assessment summary", gazeTarget: "PATIENT" },
  SPEAKING: { primaryClip: "EXPLAINING", fadeSeconds: 0.25, loopOnce: false, activityLabel: "Speaking response (local offline TTS)", gazeTarget: "PATIENT" },
  SAFETY_ALERT: { primaryClip: "CONCERNED", fadeSeconds: 0.15, loopOnce: false, activityLabel: "Urgent safety guidance active", gazeTarget: "PATIENT" },
  PAUSED: { primaryClip: "IDLE_SEATED", fadeSeconds: 0.4, loopOnce: false, activityLabel: "Consultation paused", gazeTarget: "NEUTRAL" },
  COMPLETED: { primaryClip: "SESSION_COMPLETE", secondaryOneShot: "FAREWELL", fadeSeconds: 0.4, loopOnce: true, activityLabel: "Consultation concluded", gazeTarget: "PATIENT" },
  ERROR: { primaryClip: "IDLE_SEATED", fadeSeconds: 0.3, loopOnce: false, activityLabel: "Recovering connection", gazeTarget: "PATIENT" },
};

export function resolveNextDoctorState(
  current: DoctorAnimationState,
  event: DoctorBackendEvent,
  options: { isSafetyActive?: boolean; isPaused?: boolean; isCompleted?: boolean } = {},
): DoctorAnimationState {
  // Priority 1: Safety alert interrupts every lower state immediately
  if (event.type === "SAFETY_ESCALATION" || options.isSafetyActive) {
    return "SAFETY_ALERT";
  }

  // Priority 2: Completed session termination (unless explicitly safety escalated above)
  if (event.type === "SESSION_COMPLETED") {
    return "COMPLETED";
  }
  if (options.isCompleted && event.type !== "CONSULTATION_STARTED" && event.type !== "SCENE_BOOT") {
    return current === "COMPLETED" ? "COMPLETED" : current;
  }

  // Priority 3: Request errors recover deterministically (never stuck in PROCESSING)
  if (event.type === "REQUEST_FAILED") {
    return "ERROR";
  }
  if (event.type === "ERROR_RECOVERED") {
    return options.isPaused ? "PAUSED" : "IDLE";
  }

  // Priority 4: Pause / Resume
  if (event.type === "SESSION_PAUSED") {
    return "PAUSED";
  }
  if (event.type === "SESSION_RESUMED") {
    return "IDLE";
  }
  if (options.isPaused && current === "PAUSED" && event.type !== "CONSULTATION_STARTED") {
    return "PAUSED";
  }

  switch (event.type) {
    case "SCENE_BOOT":
      return "BOOTING";
    case "SCENE_READY":
      return current === "BOOTING" ? "IDLE" : current;
    case "CONSULTATION_STARTED":
      return "GREETING";
    case "INPUT_TYPING":
      return STATE_PRIORITY["LISTENING"] <= STATE_PRIORITY[current] ||
        current === "IDLE" ||
        current === "GREETING" ||
        current === "ASKING" ||
        current === "AWAITING_CONFIRMATION" ||
        current === "CLARIFYING"
        ? "LISTENING"
        : current;
    case "INPUT_SUBMITTED":
      return "NOTE_TAKING";
    case "NLP_REQUEST_ACTIVE":
      return "PROCESSING";
    case "CLARIFICATION_REQUESTED":
      return "CLARIFYING";
    case "PROPOSALS_RECEIVED":
      return "AWAITING_CONFIRMATION";
    case "QUESTION_RECEIVED":
      return "ASKING";
    case "OBSERVATION_CONFIRMED":
      return current === "AWAITING_CONFIRMATION" || current === "PROCESSING" || current === "NOTE_TAKING" ? "IDLE" : current;
    case "SUMMARY_RECEIVED":
      return "EXPLAINING";
    case "TTS_SPEECH_ACTIVE":
      return event.active ? "SPEAKING" : "IDLE";
    case "IDLE_TIMEOUT":
      return current === "GREETING" || current === "ERROR" ? "IDLE" : current;
    default:
      return current;
  }
}
