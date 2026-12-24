# Local Dense Semantic Retrieval Index Report

- Unrestricted Index: `11,730` entries, `7.935 MB` (`float16`, dim=384), built in `1.73s`, SHA256=`589d859562802824...`.
- Research Index: `69,727` entries (including CHV layperson terms), `47.076 MB`, built in `8.29s`.
- Validation Retrieval Benchmark (`500` unseen query terms): `Top-1=0.322`, `Top-3=0.446`, `Top-5=0.508`, `MRR@5=0.3919`, mean query latency `1.05 ms`, ambiguous validation items flagged `62/100`.
