import { DoctorAnimationState } from "@/three/animation/DoctorStateMachine";

export type ExtendedGazeTarget = "PATIENT" | "TABLET" | "DESK_SCREEN" | "BODY_MAP" | "NEUTRAL";
export type ExpressionPreset =
  | "neutral"
  | "warm_greeting"
  | "attentive"
  | "thoughtful"
  | "inquiring"
  | "concerned"
  | "explaining";

export interface BehaviorContext {
  doctorState: DoctorAnimationState;
  isSafetyEscalated: boolean;
  isSessionEnded: boolean;
  isPaused: boolean;
  isSpeechPlaying: boolean;
  isMicrophoneRecording: boolean;
  isBackendProcessing: boolean;
  pendingProposalCount: number;
  confirmedCount: number;
  bodyMapOpen: boolean;
  summaryViewOpen: boolean;
  clarificationActive: boolean;
}

export interface BehaviorPlan {
  priorityLevel: number;
  resolvedState: DoctorAnimationState;
  clipName: string;
  gazeTarget: ExtendedGazeTarget;
  expressionPreset: ExpressionPreset;
  allowLipSync: boolean;
  allowBlink: boolean;
  allowSubtleNod: boolean;
  cameraSuggestion: "PATIENT_EYE" | "DOCTOR_CLOSE" | "CONSULTATION_WIDE" | "TABLET_FOCUS" | null;
  activityLabel: string;
}

/**
 * Deterministic 9-level context-aware Behavior Planner (V7.0-B Section 35 & 36).
 * Priority: 1.Safety -> 2.End -> 3.Pause/Error -> 4.Speech -> 5.Listening ->
 *           6.Confirmation/Clarification -> 7.Processing -> 8.Note-taking -> 9.Idle.
 * Never alters medical state, proposals, posterior probabilities, or safety rules.
 */
export function planDoctorBehavior(ctx: BehaviorContext): BehaviorPlan {
  // 1. Safety escalation preempts every other behavior unconditionally
  if (ctx.isSafetyEscalated || ctx.doctorState === "SAFETY_ALERT") {
    return {
      priorityLevel: 1,
      resolvedState: "SAFETY_ALERT",
      clipName: "CONCERNED",
      gazeTarget: "PATIENT",
      expressionPreset: "concerned",
      allowLipSync: ctx.isSpeechPlaying,
      allowBlink: true,
      allowSubtleNod: false,
      cameraSuggestion: "DOCTOR_CLOSE",
      activityLabel: "Urgent safety guidance active",
    };
  }

  // 2. Session termination / summary presentation
  if (ctx.isSessionEnded || ctx.doctorState === "COMPLETED") {
    return {
      priorityLevel: 2,
      resolvedState: "COMPLETED",
      clipName: ctx.summaryViewOpen ? "SUMMARY_EXPLAIN" : "FAREWELL",
      gazeTarget: "PATIENT",
      expressionPreset: "warm_greeting",
      allowLipSync: ctx.isSpeechPlaying,
      allowBlink: true,
      allowSubtleNod: false,
      cameraSuggestion: "PATIENT_EYE",
      activityLabel: ctx.summaryViewOpen ? "Reviewing research assessment summary" : "Consultation concluded",
    };
  }

  // 3. Pause / Error recovery
  if (ctx.isPaused || ctx.doctorState === "PAUSED") {
    return {
      priorityLevel: 3,
      resolvedState: "PAUSED",
      clipName: "IDLE_SEATED",
      gazeTarget: "NEUTRAL",
      expressionPreset: "neutral",
      allowLipSync: false,
      allowBlink: true,
      allowSubtleNod: false,
      cameraSuggestion: null,
      activityLabel: "Consultation paused",
    };
  }
  if (ctx.doctorState === "ERROR") {
    return {
      priorityLevel: 3,
      resolvedState: "ERROR",
      clipName: "IDLE_SEATED",
      gazeTarget: "PATIENT",
      expressionPreset: "neutral",
      allowLipSync: false,
      allowBlink: true,
      allowSubtleNod: false,
      cameraSuggestion: null,
      activityLabel: "Recovering local connection",
    };
  }

  // 4. Active synthesized speech synchronization
  if (ctx.isSpeechPlaying || ctx.doctorState === "SPEAKING") {
    const useSummaryClip = ctx.summaryViewOpen;
    const useBodyMapClip = ctx.bodyMapOpen;
    return {
      priorityLevel: 4,
      resolvedState: "SPEAKING",
      clipName: useSummaryClip ? "SUMMARY_EXPLAIN" : useBodyMapClip ? "BODY_MAP_INDICATE" : "EXPLAINING",
      gazeTarget: useBodyMapClip ? "BODY_MAP" : "PATIENT",
      expressionPreset: ctx.clarificationActive ? "inquiring" : "explaining",
      allowLipSync: true,
      allowBlink: true,
      allowSubtleNod: false,
      cameraSuggestion: null,
      activityLabel: "Speaking local synthesized response",
    };
  }

  // 5. Active patient microphone listening (strictly no agreement nodding!)
  if (ctx.isMicrophoneRecording || ctx.doctorState === "LISTENING") {
    return {
      priorityLevel: 5,
      resolvedState: "LISTENING",
      clipName: "LISTENING",
      gazeTarget: "PATIENT",
      expressionPreset: "attentive",
      allowLipSync: false,
      allowBlink: true,
      allowSubtleNod: false, // Section 30: never imply agreement with unconfirmed symptoms
      cameraSuggestion: "PATIENT_EYE",
      activityLabel: "Listening carefully",
    };
  }

  // 6. Confirmation & clarification states
  if (ctx.clarificationActive || ctx.doctorState === "CLARIFYING") {
    return {
      priorityLevel: 6,
      resolvedState: "CLARIFYING",
      clipName: "CLARIFYING",
      gazeTarget: "PATIENT",
      expressionPreset: "inquiring",
      allowLipSync: false,
      allowBlink: true,
      allowSubtleNod: false,
      cameraSuggestion: null,
      activityLabel: "Requesting symptom clarification",
    };
  }
  if (ctx.pendingProposalCount > 0 || ctx.doctorState === "AWAITING_CONFIRMATION") {
    return {
      priorityLevel: 6,
      resolvedState: "AWAITING_CONFIRMATION",
      clipName: "WAITING_FOR_CONFIRMATION",
      gazeTarget: "TABLET",
      expressionPreset: "attentive",
      allowLipSync: false,
      allowBlink: true,
      allowSubtleNod: false,
      cameraSuggestion: null,
      activityLabel: "Waiting for your evidence confirmation",
    };
  }

  // 7. Actual backend processing (zero artificial delays!)
  if (ctx.isBackendProcessing || ctx.doctorState === "PROCESSING") {
    return {
      priorityLevel: 7,
      resolvedState: "PROCESSING",
      clipName: "PROCESSING",
      gazeTarget: "DESK_SCREEN",
      expressionPreset: "thoughtful",
      allowLipSync: false,
      allowBlink: true,
      allowSubtleNod: false,
      cameraSuggestion: null,
      activityLabel: "Analyzing structured clinical evidence",
    };
  }

  // 8. Note-taking / Tablet review / Body-map indication
  if (ctx.doctorState === "NOTE_TAKING") {
    return {
      priorityLevel: 8,
      resolvedState: "NOTE_TAKING",
      clipName: "NOTE_TAKING",
      gazeTarget: "TABLET",
      expressionPreset: "thoughtful",
      allowLipSync: false,
      allowBlink: true,
      allowSubtleNod: false,
      cameraSuggestion: "TABLET_FOCUS",
      activityLabel: "Recording observations on tablet",
    };
  }
  if (ctx.bodyMapOpen) {
    return {
      priorityLevel: 8,
      resolvedState: ctx.doctorState,
      clipName: "BODY_MAP_INDICATE",
      gazeTarget: "BODY_MAP",
      expressionPreset: "attentive",
      allowLipSync: false,
      allowBlink: true,
      allowSubtleNod: false,
      cameraSuggestion: null,
      activityLabel: "Reviewing localized anatomy selection",
    };
  }
  if (ctx.doctorState === "ASKING") {
    return {
      priorityLevel: 8,
      resolvedState: "ASKING",
      clipName: "ASKING_QUESTION",
      gazeTarget: "PATIENT",
      expressionPreset: "inquiring",
      allowLipSync: false,
      allowBlink: true,
      allowSubtleNod: false,
      cameraSuggestion: null,
      activityLabel: "Asking an adaptive follow-up question",
    };
  }
  if (ctx.doctorState === "GREETING") {
    return {
      priorityLevel: 8,
      resolvedState: "GREETING",
      clipName: "GREETING",
      gazeTarget: "PATIENT",
      expressionPreset: "warm_greeting",
      allowLipSync: false,
      allowBlink: true,
      allowSubtleNod: false,
      cameraSuggestion: "PATIENT_EYE",
      activityLabel: "Welcoming you to consultation",
    };
  }

  // 9. Relaxed neutral idle posture
  return {
    priorityLevel: 9,
    resolvedState: "IDLE",
    clipName: "IDLE_SEATED",
    gazeTarget: "PATIENT",
    expressionPreset: ctx.confirmedCount > 0 ? "attentive" : "neutral",
    allowLipSync: false,
    allowBlink: true,
    allowSubtleNod: false,
    cameraSuggestion: null,
    activityLabel: "Attentive and ready",
  };
}
