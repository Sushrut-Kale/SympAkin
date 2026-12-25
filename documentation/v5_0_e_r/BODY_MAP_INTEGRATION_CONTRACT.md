# Body Map Integration Contract (V6.0 Handoff — Not Implemented Yet)

- **Anatomy Lexicon:** `15,047` UBERON concepts (`nlp/data/terminology/anatomy_lexicon.parquet`).
- **DDXPlus Pain / Radiation Tokens (`E_55` / `E_57`):** `165` discrete tokens supporting `(R)`/`(L)` laterality & anterior/posterior distinctions (`upper chest`, `posterior chest wall(R)/(L)`, `iliac fossa(R)/(L)`).
- **Mandatory Rules:** Selection stages a structured observation/proposal ONLY (never a diagnosis); requires `E_53` active parent on V5.0-C secondary models; supports severity, duration, multi-region selection, and explicit patient confirmation (`CONFIRM`/`CORRECT`).
