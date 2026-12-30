# Hindi Context Remediation Report

Fixed two real defects:
1. Postposition `"पर"` ("on") collision in `CLAUSE_SPLIT_RE` (only splits when preceded by finite clause verb/negation) -> `uncertainty=1.0`, `hypothetical=1.0`, `family=1.0` on both exposed & fresh 420-scenario suites.
2. Unicode nukta normalization mismatch (`0x921+0x93c` vs `0x95c`) by passing all lexicon/anatomy/safety patterns through `normalize_text()` -> `"दिल की तेज धड़कन"` cleanly maps to `E_155`.
