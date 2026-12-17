# Physical File & Download Integrity Report

- **Physical file audit summary across 96 downloaded datasets:** `{"VERIFIED_MEDICAL_DATA_PRESENT": 88, "ISSUES_FOUND": 7, "CODE_OR_DOCS_ONLY_NO_MEDICAL_DATA": 1}`
- **Zip CRC verification:** Zero zip integrity errors across all downloaded `.zip` archives.
- **Empty/placeholder files observed:** `cadec` negative `.ann` files (legitimate empty annotations), `remedi` `Entity.txt` (0B upstream), `muzhi`/`dxy` `OpenMedicalChatBox` empty placeholder `.txt` files (other `.pk`/`.txt` data files valid), `mesh` `desc2026.gz` (pre-decompressed valid 312.95 MB XML fixed in `03_extracted/mesh/direct/desc2026.xml`).
- **Code-only rejection:** `symcat_synthetic` (`SympCheck/NeuralSymptomChecker`) verified as pipeline code only and reclassified `NOT_A_DOWNLOADABLE_DATASET`.