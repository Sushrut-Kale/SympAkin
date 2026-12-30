# Multilingual Leakage Audit

All 7 language variants (`en`, `hi`, `mr`, `hi-en`, `mr-en`, `hi-Latn`, `mr-Latn`) of each underlying `MLC_###` scenario share the exact same split (`train=120`, `val=60`, `locked_test=120`). Zero translation-pair leakage; historical V3/V4 locked clinical benchmarks remain untouched.
