# REMAINING NLP DATA GAPS & DOCUMENTED LIMITATIONS

1. **No Human-Annotated Patient-Authored Prose NER (`ALLERGY` / `RISK_FACTOR` / Consumer Dialogue Spans):** `CADEC.v1` lacks AskaPatient forum `.txt` prose locally, and permitted dialogues (`mts_dialog`, `aci_bench`, `fareez_osce`, `sully_open_clinical`) lack human character-span NER/assertion labels (`weak_supervision` exact match against MedMentions abstracts is `F1=0.2207`).
2. **Restricted Clinical EHR Corpora Unavailable (`31` sources):** Real patient-level assertion/attribute benchmarks (`i2b2`, `n2c2`, `ShARe/CLEF`, `MIMIC-III/IV Notes`) require credentialing/DUAs.
3. **Human Clinician Review Queue Open:** Weak context/attribute extractions (`3,028` context, `890` attribute records) and V3.1 red-flag rules require external clinician validation before clinical claims.
4. **English-Only Initial Training Coverage:** `611,687` Chinese turns and `22,284` Chinese questions are preserved cleanly but untrained in V4.0. Hindi/Marathi patient corpora remain unacquired locally.
5. **External Model/PyTorch Wheel Verification Deferred to V4.0-C:** Fine-tuning transformer models depends on host WDAC compatibility for Python 3.13 + CUDA 12.8+ signed PyTorch wheels.
