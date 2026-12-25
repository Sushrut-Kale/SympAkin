# Clinician Review Requirements (`GATE_58 BLOCKED`)

Independent clinician review of automated triage & red-flag thresholds has NOT occurred and is required prior to any human-subject evaluation or clinical deployment.

| Rule ID | Description | Source Basis | Status |
|---|---|---|---|
| `RF_ACUTE_CHEST_CARDIORESPIRATORY` | Chest pain combined with shortness of breath / dyspnea or diaphoresis requires urgent medical rule-out (ACS / PE / Pneumothorax). | Semigran-45 NEJM Emergency Vignettes & NHAMCS Immediate/Emergent Triage | `REQUIRES_CLINICIAN_REVIEW` |
| `RF_AIRWAY_ANAPHYLAXIS_STRIDOR` | Severe airway compromise, stridor, tongue/throat swelling, or sudden inability to breathe requires emergency care. | Semigran-45 NEJM Emergency Vignettes & DDXPlus Severity=1 Pathologies | `REQUIRES_CLINICIAN_REVIEW` |
| `RF_ACUTE_NEURO_CONSCIOUSNESS` | Loss of consciousness, seizure, sudden hemiparesis, or severe thunderclap headache requires emergent neurological evaluation. | Semigran-45 NEJM Emergency Vignettes & NHAMCS IMMEDR=1/2 | `REQUIRES_CLINICIAN_REVIEW` |
| `RF_SEVERE_BLEEDING_SHOCK` | Active massive hemorrhage, coughing up blood, or vomiting blood requires urgent emergency assessment. | Semigran-45 & CDC NHAMCS ED Acuity Guidelines | `REQUIRES_CLINICIAN_REVIEW` |
