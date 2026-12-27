# Camera Framing & Hospital Lighting Report

- **Presets (`cameraStore.ts`):** `PATIENT_EYE` (balanced upper-torso + desk + workstation), `DOCTOR_FOCUS` (head, shoulders & stethoscope close-up, verified in `03_doctor_closeup.png`), `ROOM_WIDE` (architectural room overview, verified in `11_wide_room_view.png`), `TABLET_FOCUS` (note-taking desk angle).
- **Mobile Separation:** Camera controls dock cleanly below the canvas on viewports `<768px` (`md:hidden`) so `390x844` and `360x800` viewports keep the doctor's face unobstructed (`21_mobile_consultation.png`).
- **Lighting (`HospitalLighting.tsx`):** Balanced daylight window key light, soft cool sky ambient fill, subtle corneal catchlight, and non-blocking safety accent shift under `SAFETY_ALERT`.
