# Duplicate Cluster Report

- Gold NER near-duplicate connected isolation reassignments: `441` out of `5,185` documents (`final_cross_split_component_overlaps = 0`).
- Dialogue turn Union-Find components: `2,263` clusters; `answer_understanding_reassigned = 3,833`.
- Semantic cluster fix: excluded random unrelated negatives from transitive Union-Find edges (preventing giant-component collapse) and kept only intrasplit pairs + generated `7,112` train, `1,422` calibration, and `1,901` validation partition-isolated random negatives.
