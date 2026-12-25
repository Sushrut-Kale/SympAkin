# Confirmation Transaction Security Audit (CRITICAL DEFECT DEF_01)

> **FAILED MANDATORY INVARIANT (`zero_unauthorized_evidence_commits` / Section 21)**

| Attack Vector | Measured HTTP Status | Expected | Outcome |
|---|---|---|---|
| Tampered `evidence_id` under `CONFIRM` | `422` | `422` | PASS |
| **`CONFIRM` overriding `presence_status` (`PRESENT -> ABSENT`)** | **`200`** | **`400 / 422`** | **FAIL (`DEF_01` CRITICAL)** |
| Replay already-confirmed proposal | `422` | `409 / 422` | PASS |
| Cross-session `proposal_id` substitution | `422` | `422` | PASS |
| Unknown `proposal_id` | `422` | `422` | PASS |
| Direct posterior bypass without confirmation | Rejected (`True`) | Reject | PASS |

**Root Cause:** `backend/app/services/assessment_service.py::confirm_evidence_batch` computes `pst_raw = str(it.get("presence_status") or matched_p["proposed_assertion"])`, allowing `action="CONFIRM"` to silently overwrite server-proposed polarity/value instead of enforcing immutability under `CONFIRM` and requiring `action="CORRECT"` with server-side supersession audit logging.
