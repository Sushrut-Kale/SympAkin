# Full-Stack Resource Report

- **Browser Hardware WebGL GPU:** `ANGLE (Intel, Vulkan 1.4.323 (Intel(R) RaptorLake-S Mobile Graphics Controller (0x0000A788)), Intel Corporation)`
- **PyTorch CUDA GPU (`nvidia-smi`):** `NVIDIA GeForce RTX 5050 Laptop GPU` (`2188 / 8151 MB VRAM`)
- **Simultaneous stack snapshot:** `{"timestamp": "2026-12-30T16:41:37.332Z", "gpuName": "NVIDIA GeForce RTX 5050 Laptop GPU", "vramUsedMb": 2188, "vramTotalMb": 8151, "stackRssMb": 2825.97}`
- **Hardware tier telemetry note:** `HIGH`: `60 FPS` (`126362 tris`, `82 drawCalls`); `BALANCED`: `59.9 FPS` (`103712 tris`, `83 drawCalls`); `LOW` caveat: `measure_hw_tiers.mjs` sampled mid-swap (`triangles: 0`, `fps: 82`), whereas Playwright `S30` cleanly observed `LOW: 39765 tris`.
- **Sustained `647.7s` RSS bounds:** start `2817.61 MB`, end `2399.8 MB`, max `3249.61 MB`, delta `-417.81 MB`.
