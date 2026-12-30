# Dataset Leakage Audit (V8.0)

Strict separation enforced: FLEURS `0..9` (`EXPOSED`), `10..39` (`DEV`), `40..end` (`LOCKED`). All 7 language variants of every `V8_IND_###` scenario share one group; zero translation-pair leakage; zero tuning on locked evaluation partitions.
