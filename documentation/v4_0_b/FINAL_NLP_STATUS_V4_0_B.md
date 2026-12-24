# FINAL NLP ENGINE STATUS REPORT (SYMPAKIN V4.0-B)

**Classification:** **`RULE-BASED NLP OPERATIONAL WITH DOCUMENTED LIMITATIONS`**  
**Ready for V4.0-C Transformer Training:** **`YES`** *(clinical safety review and independent human dialogue annotation remain external requirements)*

| Metric | Verified Result |
| --- | --- |
| Snapshot Integrity | `117/117` V4.0-A SHA256 + `67/67` V2 files intact |
| Terminology Index Size | `59,256` unrestricted + `181,881` research-only phrases (`18,529` ambiguous) |
| Development NER (`MedMentions val` / `NCBI val`) | `F1 = 0.1103` (`3.47x` vs V4.0-A LF `0.0318`) / `relaxed_f1 = 0.6448` (`F_hybrid P=0.5066`) |
| Spelling / Context / Answer Parsing (Controlled) | Spelling `1.0` (`9/9`) | Negation F1 `1.0` | Answer Parsing `1.0` (`8/8`) |
| Latency / Throughput / Memory | Cold `3432.51ms`, Warm `1.39ms`, P50 `0.962ms`, P95 `1.838ms`, `944.19 RPS`, Peak RSS `972.32MB` |
| Offline & Security | `0` outbound socket attempts, `6/6` fuzz tests passed |
| Automated Tests | **`57 passed, 0 failed, 0 skipped`** (`37` NLP/ML/Backend + `20` V2 Repo) |
| Acceptance Gates (`GATE_01`–`GATE_24`) | **`24/24 PASS`** within documented scope boundaries |
