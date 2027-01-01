import React, { useDeferredValue, useEffect, useMemo, useRef } from "react";
import { useAnimations, useGLTF } from "@react-three/drei";
import { useFrame } from "@react-three/fiber";
import * as THREE from "three";
import { clone as cloneSkeleton } from "three/examples/jsm/utils/SkeletonUtils.js";
import { DoctorAnimationState } from "@/three/animation/DoctorStateMachine";
import { planDoctorBehavior } from "@/three/behavior/behaviorPlanner";
import {
  GAZE_OFFSETS,
  advanceNaturalBlink,
  createSeededBlinkState,
  mixFacialChannels,
} from "@/three/facial/facialMixer";
import { ALL_ENGLISH_VISEMES } from "@/features/voice/synchronization/coarticulationEngine";
import { useDoctorAnimationStore } from "@/stores/doctorAnimationStore";
import { usePreferencesStore } from "@/stores/preferencesStore";
import { useVoiceStore } from "@/stores/voiceStore";
import { QualityPresetSettings } from "@/three/performance/PerformanceController";

export const DOCTOR_GLB_BY_LOD: Record<0 | 1 | 2, string> = {
  0: "/assets/characters/doctor/models/doctor_primary.glb",
  1: "/assets/characters/doctor/models/doctor_lod1.glb",
  2: "/assets/characters/doctor/models/doctor_lod2.glb",
};

interface DoctorCharacterProps {
  animationState: DoctorAnimationState;
  quality: QualityPresetSettings;
  position?: [number, number, number];
  confirmedCount?: number;
  pendingCount?: number;
  bodyMapOpen?: boolean;
  summaryViewOpen?: boolean;
  clarificationActive?: boolean;
  isSafetyAlert?: boolean;
  isPaused?: boolean;
  isSessionEnded?: boolean;
  onReady?: () => void;
}

const KNOWN_MORPH_KEYS = [
  ...ALL_ENGLISH_VISEMES,
  "jawOpen",
  "jawForward",
  "jawLeft",
  "jawRight",
  "mouthClose",
  "mouthFunnel",
  "mouthPucker",
  "mouthStretchLeft",
  "mouthStretchRight",
  "mouthSmileLeft",
  "mouthSmileRight",
  "mouthSmile",
  "mouthFrownLeft",
  "mouthFrownRight",
  "mouthPressLeft",
  "mouthPressRight",
  "mouthRollLower",
  "mouthRollUpper",
  "mouthLowerDownLeft",
  "mouthLowerDownRight",
  "mouthUpperUpLeft",
  "mouthUpperUpRight",
  "cheekSquintLeft",
  "cheekSquintRight",
  "noseSneerLeft",
  "noseSneerRight",
  "browInnerUp",
  "browOuterUpLeft",
  "browOuterUpRight",
  "browDownLeft",
  "browDownRight",
  "eyeSquintLeft",
  "eyeSquintRight",
  "eyeWideLeft",
  "eyeWideRight",
  "eyeBlinkLeft",
  "eyeBlinkRight",
  "eyeLookInLeft",
  "eyeLookOutLeft",
  "eyeLookUpLeft",
  "eyeLookDownLeft",
  "eyeLookInRight",
  "eyeLookOutRight",
  "eyeLookUpRight",
  "eyeLookDownRight",
];

/**
 * Genuine Rigged 3D Digital Human Doctor Renderer (V7.0-B).
 * - 163 bones, 60 body morph targets (15 English visemes + 45 ARKit-subset facial controls)
 * - 9 lower-teeth synchronized morph targets on `teeth_base`
 * - 17 consultation animation clips with consistent quaternion hemisphere normalization
 * - Deterministic 9-level behavior planner, seeded double-blinking, bounded non-accumulating gaze tracking
 * - Audio-clock-coupled multi-channel facial mixer (zero fake lip movement)
 */
export const DoctorCharacter: React.FC<DoctorCharacterProps> = ({
  animationState,
  quality,
  position = [0, 0.43, -0.58],
  confirmedCount = 0,
  pendingCount = 0,
  bodyMapOpen = false,
  summaryViewOpen = false,
  clarificationActive = false,
  isSafetyAlert = false,
  isPaused = false,
  isSessionEnded = false,
  onReady,
}) => {
  const rawGlbUrl = DOCTOR_GLB_BY_LOD[quality.lodIndex] ?? DOCTOR_GLB_BY_LOD[0];
  const glbUrl = useDeferredValue(rawGlbUrl);
  const prevGlbUrlRef = useRef<string | null>(null);
  const gltf = useGLTF(glbUrl);
  useEffect(() => {
    if (prevGlbUrlRef.current && prevGlbUrlRef.current !== glbUrl) {
      useGLTF.clear(prevGlbUrlRef.current);
    }
    prevGlbUrlRef.current = glbUrl;
  }, [glbUrl]);

  const groupRef = useRef<THREE.Group>(null);
  const setAssetStatus = useDoctorAnimationStore((s) => s.setAssetStatus);
  const reducedMotion = usePreferencesStore((s) => s.reducedMotion);
  const recordingState = useVoiceStore((s) => s.recordingState);
  const ttsPlaybackState = useVoiceStore((s) => s.ttsPlaybackState);

  const behaviorPlan = useMemo(
    () =>
      planDoctorBehavior({
        doctorState: animationState,
        isSafetyEscalated: isSafetyAlert,
        isSessionEnded,
        isPaused,
        isSpeechPlaying: ttsPlaybackState === "PLAYING",
        isMicrophoneRecording: recordingState === "RECORDING",
        isBackendProcessing: animationState === "PROCESSING" || recordingState === "PROCESSING_ASR",
        pendingProposalCount: pendingCount,
        confirmedCount,
        bodyMapOpen,
        summaryViewOpen,
        clarificationActive,
      }),
    [
      animationState,
      isSafetyAlert,
      isSessionEnded,
      isPaused,
      ttsPlaybackState,
      recordingState,
      pendingCount,
      confirmedCount,
      bodyMapOpen,
      summaryViewOpen,
      clarificationActive,
    ],
  );

  // Clone via SkeletonUtils so SkinnedMesh skeletons rebind cleanly
  const modelScene = useMemo(() => {
    const root = cloneSkeleton(gltf.scene);
    root.traverse((obj) => {
      if (obj instanceof THREE.Mesh) {
        obj.castShadow = quality.shadows;
        obj.receiveShadow = quality.shadows;
        // V8.1 visual polish: eliminate alpha-sorting hairline card-edge spots on forehead hair/brow meshes
        // SkeletonUtils shares source materials. Own each material we modify
        // and dispose, leaving cached GLTF resources available to other views.
        obj.material = Array.isArray(obj.material)
          ? obj.material.map((material) => material.clone())
          : obj.material.clone();
        const mats = Array.isArray(obj.material) ? obj.material : [obj.material];
        for (const m of mats) {
          if (m && (m.transparent || /hair|brow|lash/i.test(`${obj.name} ${m.name || ""}`))) {
            m.alphaTest = Math.max(m.alphaTest || 0, 0.45);
            m.depthWrite = true;
            m.needsUpdate = true;
          }
        }
      }
    });
    return root;
  }, [gltf.scene, quality.shadows]);

  // Clean GPU disposal on model swap/unmount
  useEffect(() => {
    return () => {
      modelScene.traverse((obj) => {
        if (obj instanceof THREE.Mesh) {
          if (Array.isArray(obj.material)) obj.material.forEach((m) => m.dispose());
          else obj.material?.dispose();
        }
      });
    };
  }, [modelScene]);

  // Normalize all QuaternionKeyframeTracks to consistent 4D hemisphere per bone
  const normalizedAnimations = useMemo(() => {
    const idleClip =
      gltf.animations.find((c) => c.name.toUpperCase() === "IDLE_SEATED") ?? gltf.animations[0];
    const refByTrack = new Map<string, [number, number, number, number]>();

    if (idleClip) {
      for (const track of idleClip.tracks) {
        if (track instanceof THREE.QuaternionKeyframeTrack && track.values.length >= 4) {
          refByTrack.set(track.name, [
            track.values[0] ?? 0,
            track.values[1] ?? 0,
            track.values[2] ?? 0,
            track.values[3] ?? 1,
          ]);
        }
      }
    }

    return gltf.animations.map((clip) => {
      const cloned = clip.clone();
      for (const track of cloned.tracks) {
        if (!(track instanceof THREE.QuaternionKeyframeTrack) || track.values.length < 4) {
          continue;
        }
        const vals = track.values;
        let ref = refByTrack.get(track.name);
        if (!ref) {
          ref = [vals[0] ?? 0, vals[1] ?? 0, vals[2] ?? 0, vals[3] ?? 1];
          refByTrack.set(track.name, ref);
        }
        let px = ref[0];
        let py = ref[1];
        let pz = ref[2];
        let pw = ref[3];
        for (let i = 0; i + 3 < vals.length; i += 4) {
          let x = vals[i] ?? 0;
          let y = vals[i + 1] ?? 0;
          let z = vals[i + 2] ?? 0;
          let w = vals[i + 3] ?? 1;
          const dot = x * px + y * py + z * pz + w * pw;
          if (dot < 0) {
            x = -x;
            y = -y;
            z = -z;
            w = -w;
            vals[i] = x;
            vals[i + 1] = y;
            vals[i + 2] = z;
            vals[i + 3] = w;
          }
          px = x;
          py = y;
          pz = z;
          pw = w;
        }
      }
      return cloned;
    });
  }, [gltf.animations]);

  const { actions, mixer, names } = useAnimations(normalizedAnimations, groupRef);
  const currentClipRef = useRef<string | null>(null);
  const blinkStateRef = useRef(createSeededBlinkState(1337));
  const headBoneRef = useRef<THREE.Bone | null>(null);
  const gazeEulerRef = useRef({ yaw: 0, pitch: 0 });
  const morphMeshesRef = useRef<THREE.Mesh[]>([]);
  const frameAccumRef = useRef(0);
  const lastTelemetryRef = useRef(0);
  const bodyMorphCountRef = useRef(0);
  const teethMorphCountRef = useRef(0);
  const onReadyRef = useRef(onReady);
  onReadyRef.current = onReady;

  // Index skeleton head bone & morph target meshes (base + teeth_base) once per scene load
  useEffect(() => {
    let foundHead: THREE.Bone | null = null;
    const morphs: THREE.Mesh[] = [];
    let bodyM = 0;
    let teethM = 0;
    modelScene.traverse((obj) => {
      if (obj instanceof THREE.Bone && !foundHead && /^head$/i.test(obj.name)) {
        foundHead = obj;
      }
      if (obj instanceof THREE.Mesh && obj.morphTargetDictionary && obj.morphTargetInfluences) {
        morphs.push(obj);
        const cnt = Object.keys(obj.morphTargetDictionary).length;
        if (/teeth/i.test(obj.name)) teethM = Math.max(teethM, cnt);
        else bodyM = Math.max(bodyM, cnt);
      }
    });
    if (!foundHead) {
      modelScene.traverse((obj) => {
        if (obj instanceof THREE.Bone && !foundHead && /head/i.test(obj.name)) {
          foundHead = obj;
        }
      });
    }
    headBoneRef.current = foundHead;
    morphMeshesRef.current = morphs;
    bodyMorphCountRef.current = bodyM;
    teethMorphCountRef.current = teethM;
    currentClipRef.current = null;
    setAssetStatus("READY", `Loaded ${glbUrl.split("/").pop()} (${names.length} clips, ${bodyM} morphs)`);
    onReadyRef.current?.();

    return () => {
      mixer.stopAllAction();
    };
  }, [modelScene, mixer, glbUrl, names.length, setAssetStatus]);

  // Smooth crossfaded clip transitions strictly driven by behaviorPlanner
  useEffect(() => {
    if (!names.length) return;
    const targetName = behaviorPlan.clipName;
    const chosenName =
      actions[targetName] != null
        ? targetName
        : names.find((n) => n.toUpperCase() === targetName) ?? names.find((n) => n.toUpperCase() === "IDLE_SEATED") ?? names[0];

    if (!chosenName || chosenName === currentClipRef.current) return;
    const nextAction = actions[chosenName];
    if (!nextAction) return;

    const loopOnce = chosenName === "GREETING" || chosenName === "FAREWELL" || chosenName === "SESSION_COMPLETE";
    const fade = reducedMotion ? 0.04 : behaviorPlan.priorityLevel === 1 ? 0.14 : 0.30;
    const prevAction = currentClipRef.current ? actions[currentClipRef.current] : null;
    if (prevAction && prevAction !== nextAction) {
      prevAction.fadeOut(fade);
      nextAction.reset();
      nextAction.setEffectiveWeight(1.0);
      nextAction.setLoop(loopOnce ? THREE.LoopOnce : THREE.LoopRepeat, loopOnce ? 1 : Infinity);
      nextAction.clampWhenFinished = loopOnce;
      nextAction.fadeIn(fade).play();
    } else {
      nextAction.reset();
      nextAction.setEffectiveWeight(1.0);
      nextAction.setLoop(loopOnce ? THREE.LoopOnce : THREE.LoopRepeat, loopOnce ? 1 : Infinity);
      nextAction.clampWhenFinished = loopOnce;
      nextAction.play();
      mixer.update(0.016);
    }
    currentClipRef.current = chosenName;
  }, [behaviorPlan.clipName, behaviorPlan.priorityLevel, actions, mixer, names, reducedMotion]);

  // Frame loop: cadence-throttled respiration, seeded double-blink, non-accumulating gaze, multi-channel morph mixer
  useFrame((_, rawDelta) => {
    const stepLimit = 1 / quality.animationHz;
    frameAccumRef.current += rawDelta;
    if (frameAccumRef.current < stepLimit) return;
    const dt = Math.min(frameAccumRef.current - (frameAccumRef.current % stepLimit), 0.1);
    frameAccumRef.current %= stepLimit;

    // 1. Seeded natural blink + 20% double-blink (suppressed only when reducedMotion enabled)
    const blinkWeight = advanceNaturalBlink(blinkStateRef.current, dt, !reducedMotion && behaviorPlan.allowBlink);

    // 2. Restrained breathing micro-posture
    if (!reducedMotion && groupRef.current) {
      const tNow = performance.now() * 0.0018;
      groupRef.current.position.y = position[1] + Math.sin(tNow) * 0.003;
    } else if (groupRef.current) {
      groupRef.current.position.y = position[1];
    }

    // 3. Subtle bounded non-accumulating torso orient toward active target (NEVER mutates headBone.quaternion
    //    so Blender-authored clip head poses stay crisp & impossible to accumulate or stare down during crossfades!)
    if (groupRef.current && !reducedMotion) {
      const gazeCfg = GAZE_OFFSETS[behaviorPlan.gazeTarget] ?? GAZE_OFFSETS.PATIENT;
      const targetBodyYaw = THREE.MathUtils.clamp(gazeCfg.yawRad * 0.55, -0.10, 0.10);
      gazeEulerRef.current.yaw = THREE.MathUtils.lerp(gazeEulerRef.current.yaw, gazeCfg.yawRad, Math.min(1, dt * 4.5));
      gazeEulerRef.current.pitch = THREE.MathUtils.lerp(gazeEulerRef.current.pitch, gazeCfg.pitchRad, Math.min(1, dt * 4.5));
      groupRef.current.rotation.y = THREE.MathUtils.lerp(groupRef.current.rotation.y, targetBodyYaw, Math.min(1, dt * 3.8));
    } else if (groupRef.current) {
      groupRef.current.rotation.y = 0;
    }

    // 4. Multi-channel facial mixing driven strictly by audio-clock-sampled voice store state
    const vs = useVoiceStore.getState();
    const isSpeaking = vs.ttsPlaybackState === "PLAYING" && behaviorPlan.allowLipSync;
    const isFrozenPause = vs.audioPaused && vs.activeCoarticulated !== null;
    const mixed = mixFacialChannels({
      speech: isSpeaking || isFrozenPause ? vs.activeCoarticulated : null,
      isSpeaking: isSpeaking || isFrozenPause,
      blinkWeight,
      expression: behaviorPlan.expressionPreset,
      gazeTarget: behaviorPlan.gazeTarget,
    });

    for (const m of morphMeshesRef.current) {
      const dict = m.morphTargetDictionary;
      const inf = m.morphTargetInfluences;
      if (!dict || !inf) continue;
      const isTeethMesh = /teeth/i.test(m.name);

      for (const key of KNOWN_MORPH_KEYS) {
        const idx = dict[key];
        if (idx === undefined || inf[idx] === undefined) continue;
        const rawTarget = mixed.morphs[key] ?? 0;
        const isViseme = key.startsWith("viseme_") || key === "jawOpen";
        const target = isTeethMesh && isViseme ? rawTarget * 0.55 : rawTarget;
        const rate = key.startsWith("eyeBlink") ? 28 : isViseme ? (isFrozenPause ? 40 : target > inf[idx] ? 30 : 20) : 7;
        inf[idx] = THREE.MathUtils.lerp(inf[idx], target, Math.min(1, dt * rate));
      }
    }

    // 5. Low-overhead telemetry snapshot (~6 Hz) for automated E2E / lip-sync verification
    const now = performance.now();
    if (typeof window !== "undefined" && now - lastTelemetryRef.current >= 160) {
      lastTelemetryRef.current = now;
      (window as unknown as Record<string, unknown>).__SYMPAKIN_FACIAL__ = {
        behavior_priority: behaviorPlan.priorityLevel,
        resolved_state: behaviorPlan.resolvedState,
        clip_name: currentClipRef.current ?? behaviorPlan.clipName,
        gaze_target: behaviorPlan.gazeTarget,
        expression_preset: behaviorPlan.expressionPreset,
        allow_lip_sync: behaviorPlan.allowLipSync,
        allow_subtle_nod: behaviorPlan.allowSubtleNod,
        blink_weight: Number(blinkWeight.toFixed(3)),
        blink_count: blinkStateRef.current.blinkCount,
        body_morph_count: bodyMorphCountRef.current,
        teeth_morph_count: teethMorphCountRef.current,
        clip_count: names.length,
        alignment_status: vs.alignmentStatus,
        alignment_method: vs.alignmentMethod,
        audio_time_sec: Number(vs.playbackPositionSec.toFixed(3)),
        dominant_viseme: vs.activeCoarticulated?.dominantViseme ?? "viseme_sil",
        dominant_weight: Number((vs.activeCoarticulated?.dominantWeight ?? 0).toFixed(3)),
        jaw_open: Number((mixed.morphs.jawOpen ?? 0).toFixed(3)),
        bilabial_closed: Boolean(vs.activeCoarticulated?.isBilabialClosed),
        audio_paused: Boolean(vs.audioPaused),
        invalid_morph_count: mixed.invalidCount,
        gaze_yaw_rad: Number(gazeEulerRef.current.yaw.toFixed(3)),
        gaze_pitch_rad: Number(gazeEulerRef.current.pitch.toFixed(3)),
      };
    }
  });

  return (
    <group ref={groupRef} position={position} name="DoctorCharacterRoot">
      <primitive object={modelScene} />
    </group>
  );
};
