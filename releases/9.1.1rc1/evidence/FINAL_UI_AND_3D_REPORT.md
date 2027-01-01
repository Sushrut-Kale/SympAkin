# Interface, 3D doctor, and anatomy report (9.1.1rc1)

Compare [original reception](../portfolio/before/before-reception.png) with [candidate reception](../portfolio/screenshots/01-reception.png), and [original consultation](../portfolio/before/before-consultation.png) with [candidate consultation](../portfolio/screenshots/03-confirmation.png).

- **GLB Binary Audit (`doctor_primary.glb`, 8.52 MB)**: 17 clips, 163 joints, 13 meshes, 18 materials, **0 NaN/Inf quaternion values** across 2771 tracks. Raw quaternion hemisphere sign flips identified in 13 clips are normalized at runtime by `DoctorCharacter.tsx`.
- **Live State Transitions**: verified 6 consultation states (`AWAITING_CONFIRMATION`, `LISTENING`, `PAUSED`, `SAFETY_ALERT`) with 0 invalid morph targets.
- **Audio-Driven Lip Sync (`voice-browser.json`)**: 304 rig samples (297 nonzero, 0.133–4.160 s), **0 clock monotonicity violations**, **11 distinct visemes** (viseme_CH, viseme_E, viseme_FF, viseme_I, viseme_PP, viseme_RR, viseme_TH, viseme_aa, viseme_kk, viseme_nn, viseme_sil), clean return to `viseme_sil` weight `0`. Timing method is explicitly labeled `model_emitted_duration` (not claimed as independently validated exact acoustic alignment).
- **WebGL Teardown & Fallback**: 6 repeated consultation ↔ body-map mount/unmount cycles kept canvas count at **1** (GC reclaimed heap e.g. 133.84 → 104.99 MB). WebGL unavailable fallback verified: `True`.
- **Anatomy**: posterior labeling corrected, default chest fallback removed, patient-perspective left/right laterality preserved.
