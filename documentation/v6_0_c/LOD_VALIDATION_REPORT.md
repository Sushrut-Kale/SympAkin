# LOD Hierarchy & Triangle Reduction Verification (Discrepancy #2 Fixed)

Both Hardware Vulkan and Software SwiftShader now exhibit identical, strictly monotonic geometry reduction across tiers (`HIGH > BALANCED > LOW`):
- **Doctor Scene Triangles:** `119,858` (HIGH) -> `91,296` (BALANCED, `-23.8%`) -> `33,134` (LOW, `-72.4%` vs HIGH).
- **Anatomy Surface Triangles:** `53,562` (HIGH) -> `31,206` (BALANCED, `-41.7%`) -> `5,691` (LOW, `-89.4%` vs HIGH).
- **Combined Consultation + Inline Anatomy Triangles:** `173,420` (HIGH) -> `122,502` (BALANCED) -> `38,825` (LOW).
