# Software Rendering Fallback Report

- **SwiftShader renderer observed:** `ANGLE (Google, Vulkan 1.3.0 (SwiftShader Device (Subzero) (0x0000C0DE)), SwiftShader driver)`
- **SwiftShader telemetry:** `{"fps": 5.5, "frameTimeMs": 181.4, "p95FrameTimeMs": 443.3, "drawCalls": 48, "triangles": 39753, "textures": 22, "geometries": 50}`
- **HUD labeling:** `ConsultationCanvas.tsx` explicitly detects `/swiftshader|llvmpipe|software/i` via `WEBGL_debug_renderer_info` and appends `(Software)` to the render tier indicator.
- **2D Accessible Fallback:** Tested live (`after_v7_0_b_2d_fallback.png`); disables WebGL completely while preserving full consultation, voice, safety, and confirmation workflows.
