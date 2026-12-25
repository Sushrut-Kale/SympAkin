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
 * Genuine Rigged 3D Doctor Character Renderer (Sections 13, 15-20, 37).
 * Drives skeletal animation crossfades via AnimationMixer, natural periodic blinks,
 * subtle head gaze tracking toward patient/tablet, and future speech viseme interface.
 */
export const DoctorCharacter: React.FC<DoctorCharacterProps> = ({
  animationState,
  quality,
  position = [0, 0, -0.58],
}) => {
  const glbUrl = DOCTOR_GLB_BY_LOD[quality.lodIndex] ?? DOCTOR_GLB_BY_LOD[0];
  const gltf = useGLTF(glbUrl);
  const groupRef = useRef<THREE.Group>(null);
  const setAssetStatus = useDoctorAnimationStore((s) => s.setAssetStatus);
  const reducedMotion = usePreferencesStore((s) => s.reducedMotion);
  const activeViseme = useVoiceStore((s) => s.activeViseme);

  // Clone scene via SkeletonUtils so SkinnedMesh skeletons rebind cleanly to cloned animated bones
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

  const { actions, mixer, names } = useAnimations(gltf.animations, groupRef);
  const currentClipRef = useRef<string | null>(null);
  const blinkTimerRef = useRef(0);
  const nextBlinkAtRef = useRef(3.1);
  const headBoneRef = useRef<THREE.Bone | null>(null);
  const morphMeshesRef = useRef<THREE.Mesh[]>([]);
  const frameAccumRef = useRef(0);

  // Index skeleton head bone & morph target meshes once per loaded scene
  useEffect(() => {
    let foundHead: THREE.Bone | null = null;
    const morphs: THREE.Mesh[] = [];
    modelScene.traverse((obj) => {
      if (obj instanceof THREE.Bone && !foundHead && /head/i.test(obj.name)) {
        foundHead = obj;
      }
      if (obj instanceof THREE.Mesh && obj.morphTargetDictionary && obj.morphTargetInfluences) {
        morphs.push(obj);
      }
    });
    headBoneRef.current = foundHead;
    morphMeshesRef.current = morphs;
    currentClipRef.current = null;
    setAssetStatus("READY", `Loaded ${glbUrl.split("/").pop()} (${names.length} clips)`);

    return () => {
      mixer.stopAllAction();
    };
  }, [modelScene, mixer, glbUrl, names.length, setAssetStatus]);

  // Trigger smooth crossfaded clip transitions strictly when animationState changes (never every render)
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

    const fade = reducedMotion ? 0.05 : spec.fadeSeconds;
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

  // Frame loop: throttled animation Hz by quality tier, natural blinking, restrained expressions & gaze
  useFrame((_, rawDelta) => {
    const stepLimit = 1 / quality.animationHz;
    frameAccumRef.current += rawDelta;
    if (frameAccumRef.current < stepLimit) return;
    const dt = Math.min(frameAccumRef.current, 0.1);
    frameAccumRef.current = 0;

    // 1. Periodic subtle blink (Section 16-17)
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

    // 2. Restrained expression targets + future synchronized viseme contract (never faked speech!)
    const targetSmile =
      animationState === "GREETING" || animationState === "EXPLAINING" || animationState === "COMPLETED" ? 0.22 : animationState === "LISTENING" ? 0.1 : 0.0;
    const targetBrowUp = animationState === "ASKING" || animationState === "CLARIFYING" ? 0.25 : 0.0;
    const targetBrowConcern = animationState === "SAFETY_ALERT" || animationState === "PROCESSING" ? 0.22 : 0.0;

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

      // Apply real visemes ONLY when external audio playback contract reports PLAYING (never fake random lip flap)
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

    // 3. Subtle gaze / head orientation toward patient vs tablet
    if (headBoneRef.current && !reducedMotion) {
      const spec = DOCTOR_STATE_CLIP_MAP[animationState] ?? DOCTOR_STATE_CLIP_MAP.IDLE;
      const targetPitch = spec.gazeTarget === "TABLET" ? 0.20 : 0.0;
      const targetYaw = spec.gazeTarget === "TABLET" ? 0.14 : spec.gazeTarget === "DESK_SCREEN" ? -0.24 : 0.0;
      headBoneRef.current.rotation.x = THREE.MathUtils.lerp(headBoneRef.current.rotation.x, targetPitch, dt * 4);
      headBoneRef.current.rotation.y = THREE.MathUtils.lerp(headBoneRef.current.rotation.y, targetYaw, dt * 4);
    }
  });

  return (
    <group ref={groupRef} position={position} name="DoctorCharacterRoot">
      <primitive object={modelScene} />
    </group>
  );
};
