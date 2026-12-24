# Confidence Calibration Report

- **NER (`ner_medical`)**: Temperature scaling fit on `55,241` calibration tokens: `T = 1.13`; ECE improved `0.01266 -> 0.00525`, NLL `0.17245 -> 0.16954`. Validation ECE after scaling: `0.01033`.
- **Semantic Matching (`semantic_encoder`)**: Logistic Platt calibration fit on `calibration` (`3,998` pairs): optimal threshold `0.56`, val ECE `0.01938` (down from zero-shot `0.03959`), Brier `0.07274`.
- **Clinical Assertion**: `T = 1.2237`, val ECE `0.01775`.
- **Dialogue Answer**: `T = 0.3`, val ECE `0.00402`.
