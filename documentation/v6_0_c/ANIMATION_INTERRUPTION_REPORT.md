# Animation Blending & Interruption Handling Report

- **Crossfade Integrity:** Clip transitions crossfade over `0.25s–0.45s` (`0.04s` under `reducedMotion`) after normalizing all `QuaternionKeyframeTrack` values per bone track across all 15 clips to prevent >180-degree slerp/lerp reversals.
- **Priority Preemption:** `SAFETY_ALERT` (priority `1`), `COMPLETED` (`2`), `ERROR` (`3`), and `PAUSED` (`4`) immediately preempt lower conversation/listening states deterministically.
- **LOD Continuity:** `useDeferredValue(glbUrl)` holds the active rigged mesh visible on screen until the replacement LOD `.glb` finishes suspense parsing, preventing blank frames during `AdaptiveQualityGovernor` upgrades.
