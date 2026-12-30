# Failure Injection Report

**9/9 PASS**:
```json
[
  {
    "case": "translation_worker_crash",
    "status": "PASS",
    "detail": "TRANSLATION_FAILED_NATIVE_FALLBACK"
  },
  {
    "case": "safety_independent_of_mt_crash",
    "status": "PASS",
    "detail": "[{'rule_id': 'RF_AIRWAY_ANAPHYLAXIS_STRIDOR', 'matched_trigger': '\u0936\u094d\u0935\u093e\u0938 \u0918\u0947\u0924\u093e \u092f\u0947\u0924 \u0928\u093e\u0939\u0940', 'uncertain_language': False}]"
  },
  {
    "case": "missing_mt_model_no_download",
    "status": "PASS",
    "detail": "FileNotFoundError raised; zero download"
  },
  {
    "case": "malformed_json_422",
    "status": "PASS",
    "detail": "status=422"
  },
  {
    "case": "invalid_audio_payload",
    "status": "PASS",
    "detail": "status=503"
  },
  {
    "case": "missing_session_safe_error",
    "status": "PASS",
    "detail": "status=404"
  },
  {
    "case": "delete_on_degraded_worker",
    "status": "PASS",
    "detail": "status=200"
  },
  {
    "case": "sqlite_integrity_check",
    "status": "PASS",
    "detail": "['ok']"
  },
  {
    "case": "invisible_unicode_safe",
    "status": "PASS",
    "detail": "unknown"
  }
]
```
