# CLINICAL ATTRIBUTE EXTRACTION REPORT

Module: [attribute_extractor.py](../../nlp/attributes/attribute_extractor.py)

Extracts typed, unit-normalized clinical attributes preserving original surface values:
- `DURATION`: numeric & English word counts (`"for two days"` -> `{"value": 2.0, "unit": "day", "text": "for two days"}`).
- `ONSET`: relative anchors (`"since yesterday"`, `"suddenly"`, `"gradually"`).
- `SEVERITY` & `FREQUENCY`: (`"severe"`, `"mild"`, `"7/10"`, `"sometimes"`, `"twice a day"`); honors `severity_uncertainty_only` flag when uncertainty modifies severity alone.
- `LATERALITY`, `ANATOMICAL_LOCATION`, `TRIGGER`/`RELIEVING`: (`"left"`, `"shoulder"`, `"when i move"`, `"better with rest"`).
- `MEASUREMENT`: (`"102°F"` -> `{"value": 102.0, "unit": "degF", "original_unit": "°F"}`, `"mmHg"`, `"bpm"`, `"%"`).
