# SYMPAKIN V4.0 CUSTOM LOCAL NLP INTEGRATION CONTRACT

This frozen interface contract defines how the upcoming offline V4.0 Medical NLP subsystem MUST deliver structured evidence into the V3.1 probabilistic reasoning & safety backend without introducing leakage, silent negative assumptions, or external cloud API calls.

## 1. Non-Negotiable Constraints
1. **Strictly Local Execution:** Zero external LLM/speech/cloud APIs; V4.0 models must execute 100% locally offline from frozen local artifacts.
2. **Quarantine Boundary:** Unstructured NLP extraction outputs are *hypotheses*, never confirmed diagnoses or direct clinical truths.

## 2. Canonical Structured Extraction Schema (`NLPSymptomObservation`)
Every extracted entity passed from V4.0 NLP into V3.1 `AssessmentService` MUST conform to:
```json
{
  "mention_text": "shortness of breath since yesterday, mild",
  "normalized_evidence_id": "E_66",
  "ontology_codes": ["HPO:0002094", "SYMP:0000024"],
  "presence_status": "PRESENT",
  "negation_flag": false,
  "uncertainty_flag": false,
  "temporality": "ACUTE_CURRENT",
  "experiencer": "PATIENT",
  "severity": "MILD",
  "duration": "24_HOURS",
  "anatomical_location": "CHEST_UPPER",
  "mapped_value_code": null,
  "extraction_confidence": 0.91,
  "ambiguity_candidates": [],
  "source_span": {"start_char": 0, "end_char": 36},
  "requires_user_clarification": false
}
```

## 3. Mandatory Integration Rules
1. **6-Value Evidence Preservation:** Negated NLP mentions (`negation_flag=true`) -> `ABSENT`; hedged mentions (`uncertainty_flag=true`) -> `UNCERTAIN`; unmentioned symptoms MUST remain `NOT_ASKED` (NEVER fabricated as `ABSENT`).
2. **Body-Site Pain Resolution:** Chest-area pain descriptions MUST resolve both `E_53=PRESENT` AND structured `E_55` `V_*` body-location code (`mapped_value_code`) so localized safety & EIG prerequisites work accurately without generic `E_53` ambiguity.
3. **Low-Confidence & Ambiguity Clarification:** Any extraction with `extraction_confidence < 0.70` or multiple competing candidates MUST set `requires_user_clarification=true` and route to a binary confirmation question rather than applying probabilistic Bayesian updates directly.
4. **Independent Safety Bypass Guard:** Raw user free text MUST STILL be passed verbatim to `SafetyScreener` alongside structured NLP extractions so NLP omission errors cannot silence emergency red flags.
5. **No Probability Fabrication:** V4.0 NLP confidence scores (`extraction_confidence`) measure text-mapping certainty only and MUST NEVER multiply or replace empirical/benchmark disease likelihood ratios inside `math_engine.py`.
