# CLINICAL NEGATION DETECTION REPORT (NEGEX / CONTEXT STYLE)

Module: [context_resolver.py](../../nlp/context/context_resolver.py)

- **Scope Resolution:** Enforces hard clause breakpoints (`.;!?but/however/yet/except/although/though`) and subject shifts (`"and I..."` / `"and my..."`) so negation never bleeds across contrastive clauses (`"No fever, but I have chills"` -> `fever=ABSENT`, `chills=PRESENT`) or experiences (`"My father has diabetes, but I do not"`).
- **Supported Phenomena:** Pre-negation (`no`, `not`, `denies`, `without`, `never`), coordinated negation (`"No fever or vomiting"`), post-mention resolved negation (`"gone now"`, `"resolved"`, `"breathe normally"`), pseudo-negation (`"cannot rule out"` -> `UNCERTAIN`), double negation (`"not without"`), and modifier-only negation (`"don't think the headache is severe"` preserves `headache=PRESENT`).
- **Controlled Synthetic Negation Suite (`1.0` F1):** All synthetic negation, contrastive, coordinated, historical-resolved, and pseudo-negation test assertions pass cleanly.
