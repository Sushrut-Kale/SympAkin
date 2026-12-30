# Coarticulation Engine Report

Implemented in `frontend/src/features/voice/synchronization/coarticulationEngine.ts`:
- Anticipatory lead: `40 ms` (scaled with speech rate).
- Smooth decay release: `62 ms` (`32 ms` capped for crisp `viseme_PP` bilabial closures).
- Strict bilabial closure suppression (`p/b/m`): attenuates competing vowels and jawOpen during closure peaks.
- Invalid or absent timeline degrades explicitly to `ENVELOPE_FALLBACK` (`envelope_50ms`), never fake lip motion.
