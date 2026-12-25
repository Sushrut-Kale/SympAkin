# Interactive Body Map Integration Contract

- **Anatomy Terminology Asset (`nlp/data/terminology/anatomy_lexicon.parquet`):** `15,047` UBERON canonical anatomy entries (`sources=[('uberon', 'unrestricted', 15047)]`).
- **Structured Location Evidences (`E_55` pain site & `E_57` radiation):** `165` discrete anatomical `V_*` location tokens (`nowhere` = `V_123`).
- **Child-Parent Active Requirement:** Clicking a body region for `E_55` / `E_57` requires `E_53` (pain parent) to be confirmed active (`ABSENT` / non-active parents trigger `ACTIVE_PARENT_REQUIRED` gating on secondary V5.0-C models).
- **Safe Confirmation Rule:** Body map hover/selection stages a **candidate location**; patient confirmation (`CONFIRM`/`CORRECT`) is required before committing `E_55` / `E_57` to the canonical evidence ledger.

## Sample DDXPlus Anatomical Location Tokens (First 25 of 165)
| Code | Label |
|---|---|
| `V_123` | nowhere |
| `V_14` | iliac wing(R) |
| `V_15` | iliac wing(L) |
| `V_16` | groin(R) |
| `V_17` | groin(L) |
| `V_19` | axilla(L) |
| `V_18` | axilla(R) |
| `V_20` | tonsil(R) |
| `V_21` | tonsil(L) |
| `V_22` | anus |
| `V_26` | back of the neck |
| `V_25` | back of head |
| `V_30` | biceps(R) |
| `V_31` | biceps(L) |
| `V_32` | mouth |
| `V_33` | thyroid cartilage |
| `V_34` | ankle(R) |
| `V_35` | ankle(L) |
| `V_36` | clitoris |
| `V_37` | coccyx |
| `V_38` | cervical spine |
| `V_39` | thoracic spine |
| `V_40` | lumbar spine |
| `V_41` | commissure(R) |
| `V_42` | commissure(L) |
