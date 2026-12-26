import React, { useEffect, useMemo, useRef } from "react";
import { useAnimations, useGLTF } from "@react-three/drei";
import { useFrame } from "@react-three/fiber";
import * as THREE from "three";
import { clone as cloneSkeleton } from "three/examples/jsm/utils/SkeletonUtils.js";
import {
  DOCTOR_STATE_CLIP_MAP,
  DoctorAnimationState,
} from "@/three/animation/DoctorStateMachine";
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
}

/**
 * Genuine Rigged 3D Doctor Character Renderer (V6.0-C Visual & Behavioral Upgrade).
 * Drives skeletal clip crossfades via AnimationMixer, gaze-target head tracking
 * (PATIENT / TABLET / DESK_SCREEN / NEUTRAL), subtle respiration, natural periodic blinks,
 * and future audio-driven viseme articulation.
 */
export const DoctorCharacter: React.FC<DoctorCharacterProps> = ({
  animationState,
  quality,
  position = [0, 0, -0.58],
}) => {
  const glbUrl = DOCTOR_GLB_BY_LOD[quality.lodIndex] ?? DOCTOR_GLB_BY_LOD[0];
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
  const activeViseme = useVoiceStore((s) => s.activeViseme);

  // Clone via SkeletonUtils so SkinnedMesh skeletons rebind cleanly
  const modelScene = useMemo(() => {
    const root = cloneSkeleton(gltf.scene);
    root.traverse((obj) => {
      if (obj instanceof THREE.Mesh) {
        obj.castShadow = quality.shadows;
        obj.receiveShadow = quality.shadows;
      }
    });
    return root;
  }, [gltf.scene, quality.shadows]);

  // Clean GPU disposal on model swap/unmount to prevent leaks across route navigation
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

  const { actions, mixer, names } = useAnimations(gltf.animations, groupRef);
  const currentClipRef = useRef<string | null>(null);
  const blinkTimerRef = useRef(0);
  const nextBlinkAtRef = useRef(3.1);
  const headBoneRef = useRef<THREE.Bone | null>(null);
  const baseHeadQuatRef = useRef<THREE.Quaternion>(new THREE.Quaternion());
  const gazeOffsetRef = useRef<{ pitch: number; yaw: number }>({ pitch: 0, yaw: 0 });
  const morphMeshesRef = useRef<THREE.Mesh[]>([]);
  const frameAccumRef = useRef(0);

  // Index skeleton head bone & morph target meshes once per loaded scene
  useEffect(() => {
    let foundHead: THREE.Bone | null = null;
    const morphs: THREE.Mesh[] = [];
    modelScene.traverse((obj) => {
      if (obj instanceof THREE.Bone && !foundHead && /^head$/i.test(obj.name)) {
        foundHead = obj;
      }
      if (obj instanceof THREE.Mesh && obj.morphTargetDictionary && obj.morphTargetInfluences) {
        morphs.push(obj);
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
    if (foundHead) {
      baseHeadQuatRef.current.copy((foundHead as THREE.Bone).quaternion);
    }
    morphMeshesRef.current = morphs;
    currentClipRef.current = null;
    setAssetStatus("READY", `Loaded ${glbUrl.split("/").pop()} (${names.length} clips)`);

    return () => {
      mixer.stopAllAction();
    };
  }, [modelScene, mixer, glbUrl, names.length, setAssetStatus]);

  // Trigger smooth crossfaded clip transitions strictly when animationState changes
  useEffect(() => {
    if (!names.length) return;
    const spec = DOCTOR_STATE_CLIP_MAP[animationState] ?? DOCTOR_STATE_CLIP_MAP.IDLE;
    const chosenName =
      actions[spec.primaryClip] != null
        ? spec.primaryClip
        : names.find((n) => n.toUpperCase() === spec.primaryClip) ?? names[0];

    if (!chosenName || chosenName === currentClipRef.current) return;
    const nextAction = actions[chosenName];
    if (!nextAction) return;

    const fade = reducedMotion ? 0.04 : spec.fadeSeconds;
    const prevAction = currentClipRef.current ? actions[currentClipRef.current] : null;
    if (prevAction && prevAction !== nextAction) {
      prevAction.fadeOut(fade);
    }

    nextAction.reset();
    nextAction.setLoop(spec.loopOnce ? THREE.LoopOnce : THREE.LoopRepeat, spec.loopOnce ? 1 : Infinity);
    nextAction.clampWhenFinished = spec.loopOnce;
    nextAction.fadeIn(fade).play();
    currentClipRef.current = chosenName;
  }, [animationState, actions, names, reducedMotion]);

  // Frame loop: throttled cadence, gaze-target head blend, periodic blink, expression morphs & speech visemes
  useFrame((_, rawDelta) => {
    const stepLimit = 1 / quality.animationHz;
    frameAccumRef.current += rawDelta;
    if (frameAccumRef.current < stepLimit) return;
    const dt = Math.min(frameAccumRef.current, 0.1);
    frameAccumRef.current = 0;

    // 1. Periodic natural blink (suppressed under reducedMotion)
    let blinkWeight = 0;
    if (!reducedMotion) {
      blinkTimerRef.current += dt;
      if (blinkTimerRef.current >= nextBlinkAtRef.current) {
        const elapsed = blinkTimerRef.current - nextBlinkAtRef.current;
        if (elapsed < 0.16) {
          blinkWeight = Math.sin((elapsed / 0.16) * Math.PI);
        } else {
          blinkTimerRef.current = 0;
          nextBlinkAtRef.current = 2.8 + (Math.sin(performance.now() * 0.0017) + 1) * 1.1;
        }
      }
    }

    // 2. Smooth restrained head gaze offset aligned with DOCTOR_STATE_CLIP_MAP.gazeTarget
    const spec = DOCTOR_STATE_CLIP_MAP[animationState] ?? DOCTOR_STATE_CLIP_MAP.IDLE;
    let targetPitch = 0.0;
    let targetYaw = 0.0;
    if (!reducedMotion) {
      if (spec.gazeTarget === "TABLET") {
        targetPitch = 0.14;
        targetYaw = -0.11; // Slight look down toward right-hand consultation tablet
      } else if (spec.gazeTarget === "DESK_SCREEN") {
        targetPitch = 0.04;
        targetYaw = 0.22;
      } else if (spec.gazeTarget === "PATIENT") {
        targetPitch = animationState === "LISTENING" ? 0.03 : 0.0;
        targetYaw = 0.0;
      }
      gazeOffsetRef.current.pitch = THREE.MathUtils.lerp(gazeOffsetRef.current.pitch, targetPitch, Math.min(1, dt * 4.5));
      gazeOffsetRef.current.yaw = THREE.MathUtils.lerp(gazeOffsetRef.current.yaw, targetYaw, Math.min(1, dt * 4.5));
      if (headBoneRef.current) {
        const qOff = new THREE.Quaternion().setFromEuler(
          new THREE.Euler(gazeOffsetRef.current.pitch, gazeOffsetRef.current.yaw, 0, "YXZ"),
        );
        headBoneRef.current.quaternion.multiply(qOff);
      }
    }

    // 3. Restrained clinical expressions + future synchronized visemes (zero fake lip movement)
    const targetSmile =
      animationState === "GREETING" || animationState === "EXPLAINING" || animationState === "COMPLETED"
        ? 0.22
        : animationState === "LISTENING"
          ? 0.10
          : 0.0;
    const targetBrowUp = animationState === "ASKING" || animationState === "CLARIFYING" ? 0.22 : 0.0;
    const targetBrowConcern = animationState === "SAFETY_ALERT" || animationState === "PROCESSING" ? 0.24 : 0.0;

    for (const m of morphMeshesRef.current) {
      const dict = m.morphTargetDictionary;
      const inf = m.morphTargetInfluences;
      if (!dict || !inf) continue;

      const setMorph = (key: string, val: number, lerpRate = 10) => {
        const idx = dict[key];
        if (idx !== undefined && inf[idx] !== undefined) {
          inf[idx] = THREE.MathUtils.lerp(inf[idx], val, Math.min(1, dt * lerpRate));
        }
      };

      setMorph("eyeBlinkLeft", blinkWeight, 22);
      setMorph("eyeBlinkRight", blinkWeight, 22);
      setMorph("mouthSmile", targetSmile, 6);
      setMorph("browInnerUp", targetBrowUp, 6);
      setMorph("browDownLeft", targetBrowConcern, 6);
      setMorph("browDownRight", targetBrowConcern, 6);

      const visKeys = ["jawOpen", "viseme_aa", "viseme_oh", "viseme_ee"];
      if (activeViseme.speech_state === "PLAYING" && activeViseme.viseme_id) {
        for (const vk of visKeys) {
          setMorph(vk, vk === activeViseme.viseme_id ? activeViseme.viseme_weight : 0, 18);
        }
      } else {
        for (const vk of visKeys) {
          setMorph(vk, 0, 14);
        }
      }
    }
  });

  return (
    <group ref={groupRef} position={position} name="DoctorCharacterRoot">
      <primitive object={modelScene} />
    </group>
  );
};
