# MEDICAL SAFETY VERIFICATION

**Clinician Validation Status:** `EXTERNAL_BLOCKER` — All 4 emergency rules carry `"review_status": "REQUIRES_CLINICIAN_REVIEW"`. Technical fail-closed behavior is verified; clinical sufficiency is NOT claimed.

| Rule ID | Trigger Specification (V3.1 Repaired) | Source Reference | Technical Status | Clinical Review Status |
| --- | --- | --- | --- | --- |
| `RF_ACUTE_CHEST_CARDIORESPIRATORY` | Unnegated chest-pain/sweating keywords OR localized `E_55` chest `V_*` (`CHEST_PAIN_E55_V_CODES`) + `E_66` | Semigran-45 & NHAMCS | FIXED & VERIFIED (`DEFECT_001`) | `REQUIRES_CLINICIAN_REVIEW` |
| `RF_AIRWAY_ANAPHYLAXIS_STRIDOR` | Unnegated airway/stridor/swelling keywords | Semigran-45 & DDXPlus Sev=1 | VERIFIED (`DEFECT_001` negation) | `REQUIRES_CLINICIAN_REVIEW` |
| `RF_ACUTE_NEURO_CONSCIOUSNESS` | Unnegated consciousness/seizure/paralysis/suicidal keywords | Semigran-45 & NHAMCS | VERIFIED (`DEFECT_001` negation) | `REQUIRES_CLINICIAN_REVIEW` |
| `RF_SEVERE_BLEEDING_SHOCK` | Unnegated hemoptysis/hematemesis/severe bleeding keywords | Semigran-45 & NHAMCS | VERIFIED (`DEFECT_001` negation) | `REQUIRES_CLINICIAN_REVIEW` |

- **Fail-Closed Verification:** Disabling `SafetyScreener` forces HTTP **`503 SAFETY_SUBSYSTEM_UNAVAILABLE`**, never permitting bypassed assessments (`test_safety_subsystem_failure_fails_closed`).
