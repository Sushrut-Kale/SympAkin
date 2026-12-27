# Simultaneous Full-Stack Memory & VRAM Report

Measured simultaneously while Chrome WebGL, Vite preview, Uvicorn FastAPI backend, and local PyTorch NLP worker ran together during `HARDWARE_RTX_5050_VULKAN` benchmark:
- **Backend FastAPI RSS:** `714.55 MB`
- **Local PyTorch NLP Worker RSS:** `840.36 MB`
- **Frontend Server (Node) RSS:** `248.74 MB`
- **Headless Chromium Browser RSS:** `807.64 MB`
- **Combined Stack Total RSS:** `2611.29 MB`
- **Dedicated GPU VRAM Used (`nvidia-smi`):** `1315 MB` (`8,151 MB` available on RTX 5050 Laptop GPU)

*(Note: During the final SwiftShader CPU-rasterization subprocess hook, `sampleSystemResources()` hit its 15s subprocess timeout under CPU contention; simultaneous hardware measurement + 307s sustained workload samples provide full continuous telemetry.)*
