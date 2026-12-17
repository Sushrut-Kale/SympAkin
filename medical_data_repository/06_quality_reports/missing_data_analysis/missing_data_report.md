# Missing Data & Presence-State Analysis

## Patient Evidence `presence_status` Distribution
`{
  "PRESENT": 26080783,
  "ABSENT": 147213
}`

## Remaining Gaps
- No unrestricted real clinical English/Indian multi-turn doctor-patient consultation dataset with confirmed diagnoses.
- Calibrated primary-care P(symptom|disease) and P(disease) priors remain limited (MIMIC-IV/eICU/HiRID/MIETIC require PhysioNet credentialing).
- Pasted text(1).txt, Pasted text (2).txt, Pasted text (3).txt were not attached in workspace.
- Gated HuggingFace datasets (DiseaseMatcher, Eka Care Clinical Notes) require HF_TOKEN and card acceptance.