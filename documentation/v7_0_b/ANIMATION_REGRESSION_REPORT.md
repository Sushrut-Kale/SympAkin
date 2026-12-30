# Animation Regression Report

- Verified morph target bounds (`0` NaN/Inf, `0` invalid morph weights) across unit tests (`v7_0_b_digital_human.test.tsx`), GLB binary validation (`validate_doctor_glb.py`), 126 lip-sync runs, and `42/42` live browser scenarios.
- Verified Pause freezes exact `audio.currentTime` frame, Stop returns mouth toward silence, reducedMotion disables blink/breathing oscillation, safety preemption interrupts speech to `CONCERNED` priority 1, and WebGL context loss falls back to `2D_FALLBACK`.
- Zero React portal errors or antipodal quaternion head flips across all 17 normalized clips.
