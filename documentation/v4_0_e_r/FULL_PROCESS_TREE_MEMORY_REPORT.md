# Complete Recursive Process-Tree Memory Report
- Prior V4.0-E measurement (`5.53 MB`) inspected only the `.venv_nlp` launcher shim (`PID 12828`).
- **Full Recursive Measurement:**
  - Backend `.venv` (`PID 25396`): `652.27 MB` RSS (`567.83 MB` USS)
  - Worker Shim Launcher (`PID 12828`): `5.53 MB` RSS
  - Worker CUDA Python Child (`PIDs [13080]`): `1583.22 MB` RSS
  - **Combined Process-Tree Total:** `2241.02 MB` RSS
  - CUDA VRAM (`WorkerRuntime`): Allocated `1056.79 MB`, Reserved `1150.0 MB`.
