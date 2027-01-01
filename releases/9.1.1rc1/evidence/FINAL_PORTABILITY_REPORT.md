# Windows portability and failure recovery (9.1.1rc1)

- **Packaged Core**: `SympAkin-9.1.1rc1-Windows-Core.zip` (23.21 MB, SHA-256 `7917a64e7749005ffda05a299e9b872ac9e53222141508d63d805aea54c867ce`), 349/349 payload checksums verified.
- **Relocation**: extracted outside source tree to Unicode path `Sealed core Ω` with a fresh Python 3.13 environment.
- **Fault-recovery matrix (`packaged-recovery.json` + `animation-and-lifecycle.json`)**:
  - Occupied port: exit `2` (0.21 s)
  - Missing model: exit `3` (3.25 s)
  - Invalid writable directory: exit `1` (3.27 s)
  - Restore & auto-port: ready on `18490` (5.13 s)
  - Corrupted model manifest: exit `3` (fails closed)
  - Malformed optional marker (`portable-core.json`): `started_ignoring_malformed_marker`
  - Unreachable NLP/Voice workers: ready `True`, voice TTS ready `False`, confirmed `0`
  - Restart session recovery: matches `True`, pending proposals preserved `True`, inaccessible after delete `True`
  - WebGL unavailable → 2D fallback: `True`; audio permission denied handled: `True`.
- **Known packaging limits**: requires prepared Python 3.13 + pinned lockfile; no signed Windows EXE installer (missing tooling/WDAC restrictions documented); graph tables and neural workers live in separate local research installations.
