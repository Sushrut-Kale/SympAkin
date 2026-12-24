# Multi-Channel Candidate Retrieval Report
- Channels: Exact canonical/alias, safe abbreviation expansion, Aho-Corasick curated trie, inverted BM25 + stem index, character 3-gram + RapidFuzz, and fine-tuned BGE dense vectors (`research_only` profile).
- Measured Candidate Recall@K on 500 validation pairs: `@5=0.562`, `@10=0.63`, `@20=0.678`, `@50=0.772`.
