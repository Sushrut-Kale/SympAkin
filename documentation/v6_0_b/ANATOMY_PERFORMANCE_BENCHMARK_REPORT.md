# V6.0-B Dual Renderer GPU & LOD Benchmark Report
- **Hardware GPU (`ANGLE (NVIDIA, Vulkan 1.4.341 (NVIDIA NVIDIA GeForce RTX 5050 Laptop GPU (0x00002DD8)), NVIDIA)`):**
  - HIGH: Doctor `60 FPS` (`112988 tris`), Anatomy Surface `60 FPS` (`53562 tris`), Combined `52.4 FPS` (`166550 tris`), Anatomy+Skeletal `60 FPS` (`232970 tris`).
  - BALANCED: Doctor `89478 tris`, Anatomy `31206 tris`.
  - LOW: Doctor `33008 tris`, Anatomy `5691 tris`.
- **Software SwiftShader (`ANGLE (Google, Vulkan 1.3.0 (SwiftShader Device (Subzero) (0x0000C0DE)), SwiftShader driver)`):**
  - HIGH Doctor `7.2 FPS`, Anatomy Surface `26 FPS`, Combined `5 FPS`.
