# NLP System Architecture

- **Cloud Lite**: Bounded deterministic clause-aware extractor (`backend/cloud_lite/demo_model.py`) covering 12 synthetic demo symptoms with contrastive negation (`no`, `not`, `without`), uncertainty (`not sure`, `unsure`, `maybe`), family-history filtering, and remote-history filtering.
- **Local Core**: Curated deterministic terminology resolver + context/negation/laterality rules (`nlp/`) — zero neural weights required.
- **Local Full**: Optional isolated hybrid BiomedBERT worker (`.venv_nlp`) reconciling neural spans with deterministic rules while keeping exact confirmation-first staging.
- **Safety invariant**: No NLP path may commit evidence directly to the Bayesian ledger. All extracted observations become HMAC-signed pending proposals requiring explicit user `CONFIRM` / `REJECT`.
- **Opening-case check (9.1.1rc1)**: 7/7 synthetic context cases returned valid turns with 0 auto-commits; isolated duration/knee statements remain unresolved for clarification.
