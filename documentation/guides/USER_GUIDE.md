# User Guide (SympAkin 9.2.0)

1. **Choose an operating mode** from the header status pill or `/connect`:
   - **Online Demo (`CLOUD_LITE`)**: Try synthetic scenarios immediately with zero installation.
   - **Local Engine (`LOCAL_CORE` / `LOCAL_FULL`)**: Pair your running local engine via an 8-character approval code.
   - **Offline Mode (`OFFLINE_LOCAL`)**: Open `http://127.0.0.1:8000/` directly with zero internet dependency.
2. **Start a synthetic consultation** on Reception (`/`). Age and sex are optional with no fabricated defaults.
3. **Review extracted evidence**: Every symptom extracted from typed text, speech review, or anatomy enters a **pending confirmation queue**. Click **Confirm** or **Reject** individually — nothing enters inference silently.
4. **Answer adaptive questions**: Choose Present, Absent, Uncertain, or Unknown.
5. **Interactive 3D Body Map (`/body-map`)**: Toggle Surface, Skeletal, Muscular, and Organ overlays. Left/right labels always reflect the **patient's perspective**.
6. **Voice controls**: Available only when the local voice worker is active. English ASR produces an editable Stage-A transcript; Hindi/Marathi ASR remain restricted by default.
7. **Downloads (`/downloads`)**: Inspect package sizes, prerequisites, licenses, and SHA-256 checksums.
8. **Delete session**: Click **Delete session** on the Summary page to erase the active session from SQLite and clear browser memory.
