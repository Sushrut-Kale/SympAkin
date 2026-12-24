# SPELLING CORRECTION REPORT

Module: [spelling_corrector.py](../../nlp/preprocessing/spelling_corrector.py)

- **Algorithm:** `rapidfuzz.fuzz.ratio` (`score_threshold = 82.0`, `min_word_len = 5`, length difference `<= 2`, shared initial preference) with ambiguity detection (`margin = 3.0`).
- **Safety Protections Verified:** Protects medications (`metformin`, `ibuprofen`, `aspirin`, `acetaminophen`, `penicillin`, dynamically indexed CADEC drugs), abbreviations (`SOB`), numeric measurements, and common English modals/stopwords (`should`, `would`, `could`, `rather`, `develop`, preventing `"should" -> "shoulder"` false recovery).
- **Controlled Accuracy (`n=9` cases including typos `hedache`, `nausia`, `vommiting`, `dizzines`, `diarhea`, `fatiuge` + protected tokens `metformin`, `SOB`, `102`):** **`100.0%`** (`9/9`).
