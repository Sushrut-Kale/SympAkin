# Multilingual NER Report

```json
{
  "en": {
    "passed": 297,
    "total": 300,
    "rate": 0.99,
    "ci_95": [
      0.971,
      0.9966
    ]
  },
  "hi": {
    "passed": 278,
    "total": 300,
    "rate": 0.9267,
    "ci_95": [
      0.8915,
      0.9511
    ]
  },
  "mr": {
    "passed": 293,
    "total": 300,
    "rate": 0.9767,
    "ci_95": [
      0.9526,
      0.9887
    ]
  },
  "hi-en": {
    "passed": 297,
    "total": 300,
    "rate": 0.99,
    "ci_95": [
      0.971,
      0.9966
    ]
  },
  "mr-en": {
    "passed": 289,
    "total": 300,
    "rate": 0.9633,
    "ci_95": [
      0.9355,
      0.9794
    ]
  },
  "hi-Latn": {
    "passed": 290,
    "total": 300,
    "rate": 0.9667,
    "ci_95": [
      0.9397,
      0.9818
    ]
  },
  "mr-Latn": {
    "passed": 274,
    "total": 300,
    "rate": 0.9133,
    "ci_95": [
      0.876,
      0.9402
    ]
  }
}
```

## Known Failure Modes Observed (Synthetic 300-Scenario Challenge Suite)
- Hindi postposition `"पर"` ("on", e.g., `"त्वचा पर चकत्ते"`) triggers the contrastive barrier regex (intended for Hindi `"पर"` = "but"), dropping upstream `"शायद"`/`"अगर"` markers (`hi` `uncertainty=0.8667`, `temporality_hypothetical=0.8667`).
- Hindi lexicon missing phrase variant `"दिल की तेज धड़कन"` (palpitations).
- Inherently negative terms (`E_103` loss of smell, `E_161` loss of appetite) double-negated in synthetic templates (`"गंध न आना नहीं है"`) remain `PRESENT`.
- `mr-Latn` / `mr-en` `safety_red_flag` scored `0.7333` (`mr-Latn` `laterality_anatomy` scored `0.7000`); inspect and tighten Romanized Marathi patterns before V8.0.
