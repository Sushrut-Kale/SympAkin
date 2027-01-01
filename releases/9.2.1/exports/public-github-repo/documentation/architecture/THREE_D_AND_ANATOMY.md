# 3D Doctor & Interactive Anatomy Architecture

- **Doctor Model**: Rigged MakeHuman/MPFB2 CC0-1.0 base (`doctor_primary.glb` + `doctor_lod1.glb` + `doctor_lod2.glb`), cloned via `SkeletonUtils` with per-instance material ownership and explicit GPU disposal on teardown (`max_canvases = 1` over 6 mount/unmount cycles).
- **Anatomy Layers**: Surface (CC0-1.0), Skeletal, Muscular, and Organ overlays (BodyParts3D DBCLS, `CC-BY-SA-2.1-JP`). Patient-perspective left/right laterality is preserved across camera rotations; default chest fallback removed; unsupported structures remain notes rather than diagnostic evidence.
- **Graphics Modes**: `AUTO`, `HIGH`, `BALANCED`, `LOW`, and explicit `2D_FALLBACK` (verified automatic fallback when WebGL context creation fails).
- **Accessibility**: `0` automated `axe-core` WCAG 2.0/2.1 AA violations across all 6 tested routes (`reception`, `consultation`, `body-map`, `summary`, `settings`, `privacy`), `0` overflows across 8 viewports (`360–2560 px`). Manual screen-reader testing remains outstanding.
