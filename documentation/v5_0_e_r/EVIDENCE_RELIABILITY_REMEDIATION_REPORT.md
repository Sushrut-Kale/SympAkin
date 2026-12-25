# Evidence Reliability & Mapper Remediation Report

Audited all target evidence IDs in `nlp/integration/evidence_mapper.py` against `ddxplus_metadata.json` and corrected mis-pointed DDXPlus question mappings that previously mapped respiratory/GI symptoms to antecedent lifestyle/GERD items (`wheezing` `E_215->E_214`, `diarrhea` `E_78->E_51`, `sore throat` `E_181->E_97`, `palpitations` `E_151->E_155`, `dizziness` `E_79->E_76`, `runny nose`/`nasal congestion` `E_173/144->E_181`, `chills` `E_50->E_94`).

| Phrase | Verified Expected DDXPlus ID | Extracted Direct | Routing | Matched |
|---|---|---|---|---|
| `wheezing` | `E_214` | `['E_214']` | `accepted_evidence` | `True` |
| `diarrhea` | `E_51` | `['E_51']` | `accepted_evidence` | `True` |
| `sore throat` | `E_97` | `[]` | `clarification_candidate` | `True` |
| `palpitations` | `E_155` | `['E_155']` | `accepted_evidence` | `True` |
| `chills` | `E_94` | `['E_94']` | `accepted_evidence` | `True` |
| `runny nose` | `E_181` | `[]` | `clarification_candidate` | `True` |
