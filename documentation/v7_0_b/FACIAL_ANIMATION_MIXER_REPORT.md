# Facial Animation Mixer Report

Implemented in `frontend/src/three/facial/facialMixer.ts` with 4 independent channels:
1. Expressions (`warm_greeting`, `attentive`, `thoughtful`, `inquiring`, `concerned`, `explaining`, `neutral`) — mouth targets softened to `35%` during speech and `0%` during bilabial closure.
2. Gaze-coupled eyelid offsets (`eyeLookDown/In/Out`).
3. Blinking (`eyeBlinkLeft/Right`) — highest eyelid priority so speech never freezes blinking.
4. Speech visemes (15 channels) + `jawOpen` applied to **both** `base` and `teeth_base`.
All outputs clamped finite `[0, 1]` with `invalidCount` reported to `window.__SYMPAKIN_FACIAL__`.
