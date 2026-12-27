# Sustained Mixed Workload Stability Report (307s)

- **Window:** `2026-12-27T10:47:49.490Z` -> `2026-12-27T10:52:56.010Z` (`307s` elapsed, target `>=300s`).
- **Completed Mixed Cycles:** `30` full cycles (Start consultation -> Natural-language symptom submit -> Evidence confirmation -> 3D Body Map + Skeletal layer toggle -> Summary & SQLite purge every 3 cycles).
- **Page / Console Errors:** `0` page errors, `0` console errors.
- **Resource Progression (Cycle 1 -> Peak -> Cycle 30):**
  - Combined Stack RSS: `4608.9 MB` -> Peak `6272.48 MB` -> End `4024.98 MB` (`backend=743.15 MB`, `nlp_worker=432.12 MB`, `browser=2650.02 MB`).
  - GPU VRAM Used: `1566 MB` -> Peak `1590 MB` -> End `1582 MB`.
  - FPS at Cycle 30 (`HIGH`): `51 FPS` (`19.62 ms`).
- **Post-Workload SQLite Check:** `v6_0_c_workload_sessions.sqlite3` passed `PRAGMA integrity_check` = `['ok']`.
