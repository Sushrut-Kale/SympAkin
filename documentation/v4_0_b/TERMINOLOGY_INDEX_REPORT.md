# LOCAL AHO-CORASICK TERMINOLOGY INDEX REPORT

Implementation: [trie_matcher.py](../../nlp/entity_recognition/trie_matcher.py) & [resources.py](../../nlp/core/resources.py)

| Metric | Unrestricted Index | Research-Only Index | Combined Totals |
| --- | --- | --- | --- |
| Indexed Phrases | `59,256` | `181,881` | `241,137` |
| Unique Concepts | `56,145` | `67,770` | `123,915` |
| Unique Aliases | `54,987` | `158,774` | `213,761` |
| Ambiguous Surface Entries | — | — | `18,529` |
| Indexed Abbreviations | — | — | `923` |

- **Build Time & Memory:** Cold build from compact V4.0-A Parquets: **`3432.51 ms`** (`warm_init = 1.39 ms`), peak process RSS **`972.32 MB`**, zero 64.45 GiB repo loading, and O(N_tokens) lookup (`p50 = 0.962 ms`).
