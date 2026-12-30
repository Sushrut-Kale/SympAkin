# Translation Model Selection

Compared `prajdabre/rotary-indictrans2-en-indic/indic-en-dist-200M` (MIT, ungated) and `Helsinki-NLP/opus-mt-*` (Apache-2.0, FP32 & INT8 CPU dynamic quantization).
- **IndicTrans2-200M finding:** Encountered `transformers 5.27` custom-code API drift (`_special_tokens_map`, `_tie_or_clone_weights` removed). Left `.venv_nlp` untouched to preserve frozen V4.0-C CUDA tests; V8.0 upgrade path should run IndicTrans2 inside an isolated `transformers 4.x` worker.
- **OPUS-MT finding (critical safety limitation):** `opus-mt-en-hi` (`509.6 ms` INT8) hallucinated `"cough"` as `"माइग्रेन"` (migraine) and flipped negation on `"hi->en"`, while `opus-mt-en-mr` dropped `102 °F`/`3 days` and produced unusable Marathi clinical phrasing. Therefore OPUS-MT outputs are **strictly draft-only** (`UNREVIEWED_MACHINE_TRANSLATION`) and NEVER override native clause-scoped extraction.
- **Registry draft backend used:** `opus_mt`.
