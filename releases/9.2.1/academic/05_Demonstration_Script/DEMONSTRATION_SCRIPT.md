# SympAkin V9.1.0 — Live Demonstration Script (5–7 Minutes)

**Presenter:** Sushrut Kale (PRN: 202501110147, Division B)  
**Note:** Use synthetic patient scenarios ONLY. Never enter real patient-identifiable data.

## Step-by-Step Flow
1. **Launch (0:00–0:45):** Double-click `Start-SympAkin.bat` from the extracted portable folder. Show loopback URL `http://127.0.0.1:8000/`.
2. **Reception & Disclaimer (0:45–1:15):** Highlight the clinical research disclaimer and 100% offline guarantee. Enter synthetic patient: Age `36`, Sex `F`, complaint `"I have fever, dry cough and chest tightness since yesterday"`. Click **Start Consultation**.
3. **Confirmation-First Evidence (1:15–2:15):** Show that NLP extracts symptoms into **Pending Proposals** rather than auto-committing. Click **Confirm** on fever/cough.
4. **Adaptive EIG Questioning (2:15–3:00):** Answer the next EIG-selected question and observe the digital human doctor's `THINKING` -> `NOTE_TAKING` state transitions.
5. **3D Anatomy Viewer (3:00–3:45):** Navigate to **3D Body Map**, explain patient-perspective Left/Right, toggle layers (Skin Surface / Skeletal / Muscular / Organs), and show 2D accessible fallback.
6. **English Speech & Restricted HI/MR ASR (3:45–4:30):** Show editable English Whisper ASR review box and offline TTS playback. Point out that Hindi/Marathi ASR is intentionally restricted (`403`) with typed fallback.
7. **Multilingual Typed Input (4:30–5:15):** Switch to Hindi (`मुझे बुखार है`) or Marathi (`मला ताप आहे`) typed input.
8. **Summary & System Status (5:15–6:00):** Open **Assessment Summary** (show red-flag escalation if triggered) and **System Status** (show `v9.1.0`, `ddxplus_bayesian_eig:3.0.0`, `Offline Loopback Mode`).
9. **Limitations & Q&A (6:00–6:30):** Summarize open clinical gates (`GATE_57`–`GATE_59`) and invite questions.

## Backup Plan (If GPU / Microphone / TTS Fails Live)
- **GPU/WebGL failure:** Switch to `2D_FALLBACK` in **Settings**; all consultation and anatomy region selection features remain 100% operational.
- **Microphone / ASR failure:** Use typed English input and show `releases/v9.1.0/portfolio/SympAkin-Final-Demo.webm` as verified continuous recording evidence.
- **Edition A TTS unavailable (GPL-3.0 eSpeak-NG excluded):** Explain Edition A vs Edition B licensing boundary and continue with visual text + doctor animations.
