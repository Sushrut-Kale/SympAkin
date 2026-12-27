import React, { useDeferredValue, useEffect, useMemo, useRef } from "react";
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
  onReady?: () => void;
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
  position = [0, 0.43, -0.58],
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

  // Normalize all QuaternionKeyframeTracks to a consistent 4D hemisphere per bone
  // so crossfades between any pair of clips never interpolate along the long arc (antipodal head flip).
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
  const blinkTimerRef = useRef(0);
  const nextBlinkAtRef = useRef(3.1);
  const headBoneRef = useRef<THREE.Bone | null>(null);
  const baseHeadQuatRef = useRef<THREE.Quaternion>(new THREE.Quaternion());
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
    onReady?.();

    return () => {
      mixer.stopAllAction();
    };
  }, [modelScene, mixer, glbUrl, names.length, setAssetStatus, onReady]);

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
      nextAction.reset();
      nextAction.setEffectiveWeight(1.0);
      nextAction.setLoop(spec.loopOnce ? THREE.LoopOnce : THREE.LoopRepeat, spec.loopOnce ? 1 : Infinity);
      nextAction.clampWhenFinished = spec.loopOnce;
      nextAction.fadeIn(fade).play();
    } else {
      // Initial mount or LOD swap: apply full pose weight immediately on frame 0 (no 0->1 height dip)
      nextAction.reset();
      nextAction.setEffectiveWeight(1.0);
      nextAction.setLoop(spec.loopOnce ? THREE.LoopOnce : THREE.LoopRepeat, spec.loopOnce ? 1 : Infinity);
      nextAction.clampWhenFinished = spec.loopOnce;
      nextAction.play();
      mixer.update(0.016);
    }
    currentClipRef.current = chosenName;
  }, [animationState, actions, mixer, names, reducedMotion]);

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

    // 2. Smooth restrained breathing micro-posture on groupRef (gaze already authored cleanly per clip in Blender)
    if (!reducedMotion && groupRef.current) {
      const tNow = performance.now() * 0.0018;
      groupRef.current.position.y = position[1] + Math.sin(tNow) * 0.003;
    } else if (groupRef.current) {
      groupRef.current.position.y = position[1];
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
