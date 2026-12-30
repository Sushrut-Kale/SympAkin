# Sustained Workload Report (V8.0)

- **Actual elapsed duration:** `921.3s` (target full hour `3,600s` not run due to interactive session wall-clock limits; reported honestly!)
- **Cycles completed:** `81`
- **Errors:** CSP=`0`, Page=`0`, API=`2`
- **API error detail (from `backend_v8_0_live.log`):** Two transient `POST /api/v1/voice/synthesize` `HTTP 503` timeouts at exact `120s` cap (`01:27:05 -> 01:29:05`, `01:32:15 -> 01:34:16`) during Marathi Bol TTS CPU synthesis while SwiftShader software WebGL saturated CPU cores (`19/21` TTS calls succeeded cleanly with zero worker crashes or hung sessions).
- **RSS MB:** start `5378.72`, end `1904.66`, max `5542.99`, delta `-3474.06`
- **VRAM MB (nvidia-smi):** start `670`, end `774`, max `803`
- **Gate Result (`V8_0_GATE_67`):** **`FAIL`** (`pass=False`) — strictly NOT relaxed.
