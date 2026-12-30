# Gaze and Blinking Report

- **Blinking:** Deterministic Mulberry-style LCG (`createSeededBlinkState(1337)`), `165 ms` sinusoidal closure, `20%` natural double-blink probability, `2.4–5.2 s` inter-blink interval. Suppressed under `reducedMotion`.
- **Gaze:** Bounded non-accumulating torso yaw orientation (`groupRef.rotation.y` clamped to `±0.10 rad`, zero `headBone.quaternion` mutation) paired with `eyeLook*` facial morphs (`PATIENT`, `TABLET`, `DESK_SCREEN`, `BODY_MAP`, `NEUTRAL`) — eliminating cumulative head-pitch drift.
