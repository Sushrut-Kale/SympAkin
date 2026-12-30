# Language Identification Report

Script-agnostic Devanagari/Romanized LID combining Marathi-unique `ळ`, morphological verb endings (`-तंय/-तोय/-तेय`), function words, and clause-level scoring.

Results (300 scenarios / 2,100 rows):
```json
{
  "en": {
    "correct": 300,
    "total": 300,
    "accuracy": 1.0,
    "ci_95": [
      0.9874,
      1.0
    ]
  },
  "hi": {
    "correct": 300,
    "total": 300,
    "accuracy": 1.0,
    "ci_95": [
      0.9874,
      1.0
    ]
  },
  "mr": {
    "correct": 300,
    "total": 300,
    "accuracy": 1.0,
    "ci_95": [
      0.9874,
      1.0
    ]
  },
  "hi-en": {
    "correct": 293,
    "total": 300,
    "accuracy": 0.9767,
    "ci_95": [
      0.9526,
      0.9887
    ]
  },
  "mr-en": {
    "correct": 240,
    "total": 300,
    "accuracy": 0.8,
    "ci_95": [
      0.7511,
      0.8413
    ]
  },
  "hi-Latn": {
    "correct": 300,
    "total": 300,
    "accuracy": 1.0,
    "ci_95": [
      0.9874,
      1.0
    ]
  },
  "mr-Latn": {
    "correct": 292,
    "total": 300,
    "accuracy": 0.9733,
    "ci_95": [
      0.9483,
      0.9864
    ]
  }
}
```
