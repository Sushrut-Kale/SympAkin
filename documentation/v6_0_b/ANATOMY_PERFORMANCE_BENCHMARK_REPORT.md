# V6.0-B Dual Renderer GPU & LOD Benchmark Report
- **Hardware GPU (`ANGLE (NVIDIA, Vulkan 1.4.341 (NVIDIA NVIDIA GeForce RTX 5050 Laptop GPU (0x00002DD8)), NVIDIA)`):**
  - HIGH: Doctor `41.9 FPS` (`117116 tris`), Anatomy Surface `60 FPS` (`2 tris`), Combined `60 FPS` (`53562 tris`), Anatomy+Skeletal `60 FPS` (`232970 tris`).
  - BALANCED: Doctor `89478 tris`, Anatomy `31206 tris`.
  - LOW: Doctor `33008 tris`, Anatomy `5691 tris`.
- **Software SwiftShader (`ANGLE (Google, Vulkan 1.3.0 (SwiftShader Device (Subzero) (0x0000C0DE)), SwiftShader driver)`):**
  - HIGH Doctor `9.1 FPS`, Anatomy Surface `21 FPS`, Combined `7 FPS`.
