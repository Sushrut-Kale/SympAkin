# V6.0-C Preflight Verification Report
- Audited V6.0-C baseline (`SYMPAKIN_VIRTUAL_HOSPITAL_V6_0_C_DEV`, `V6.0-C PREMIUM VIRTUAL HOSPITAL OPERATIONAL WITH DOCUMENTED LIMITATIONS`): `139` Python + `24` Vitest + `42` Playwright tests reported passing.
- Verified on-disk GLB checksums:
  - `doctor_primary.glb`: `8289228` bytes (`79455b277001c938745ef71a0201bdcda3de3ece344e789f89aab633e99295fc`)
  - `doctor_lod1.glb`: `7802392` bytes (`69448d249875c2b415b0b30d21b0bf7d3b158c6106b3a6ea8e35b9b786184c62`)
  - `doctor_lod2.glb`: `7360216` bytes (`ddb4df1f4b2b452b9be36286fd511139d42b5d665dd9ef18ecb951853dced7c5`)
- Resolved `DISC_07` manifest drift by recording live verified hashes in `VOICE_RELEASE_MANIFEST.json`.
