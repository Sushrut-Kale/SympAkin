# Medical Speech Evaluation Report

Controlled synthetic TTS→ASR engineering evaluation (strictly separate from authentic human speech):
```json
{
  "data_origin": "CONTROLLED_SYNTHETIC_TTS_TO_ASR_ROUNDTRIP_NOT_AUTHENTIC_PATIENT_SPEECH",
  "asr_model": "openai/whisper-large-v3-turbo",
  "total_cases": 9,
  "concept_preserved": 8,
  "safety_preserved": 8,
  "auto_committed_count": 0,
  "results": [
    {
      "lang": "en",
      "source_text": "I have fever and cough, no vomiting.",
      "asr_transcript": "I have fever and cough, no vomiting.",
      "asr_ms": 1308.45,
      "expected_pairs": [
        [
          "E_91",
          "PRESENT"
        ],
        [
          "E_201",
          "PRESENT"
        ],
        [
          "E_211",
          "ABSENT"
        ]
      ],
      "got_pairs": [
        [
          "E_91",
          "PRESENT"
        ],
        [
          "E_201",
          "PRESENT"
        ],
        [
          "E_211",
          "ABSENT"
        ]
      ],
      "expected_safety": false,
      "got_safety": false,
      "concept_ok": true,
      "safety_ok": true,
      "auto_committed": false
    },
    {
      "lang": "en",
      "source_text": "I cannot breathe right now and my throat is swelling.",
      "asr_transcript": "I cannot breathe right now, and my throat is swelling.",
      "asr_ms": 251.87,
      "expected_pairs": [],
      "got_pairs": [
        [
          "E_151",
          "PRESENT"
        ]
      ],
      "expected_safety": true,
      "got_safety": true,
      "concept_ok": true,
      "safety_ok": true,
      "auto_committed": false
    },
    {
      "lang": "en",
      "source_text": "Pain in my right knee since three days.",
      "asr_transcript": "Pain in my right knee since three days.",
      "asr_ms": 270.86,
      "expected_pairs": [
        [
          "E_53",
          "PRESENT"
        ]
      ],
      "got_pairs": [
        [
          "E_53",
          "PRESENT"
        ]
      ],
      "expected_safety": false,
      "got_safety": false,
      "concept_ok": true,
      "safety_ok": true,
      "auto_committed": false
    },
    {
      "lang": "hi",
      "source_text": "मुझे बुखार और खांसी है, उल्टी नहीं है।",
      "asr_transcript": "मुझे बुखार और खांसी है, उल्टी नहीं है।",
      "asr_ms": 599.24,
      "expected_pairs": [
        [
          "E_91",
          "PRESENT"
        ],
        [
          "E_201",
          "PRESENT"
        ],
        [
          "E_211",
          "ABSENT"
        ]
      ],
      "got_pairs": [
        [
          "E_91",
          "PRESENT"
        ],
        [
          "E_201",
          "PRESENT"
        ],
        [
          "E_211",
          "ABSENT"
        ]
      ],
      "expected_safety": false,
      "got_safety": false,
      "concept_ok": true,
      "safety_ok": true,
      "auto_committed": false
    },
    {
      "lang": "hi",
      "source_text": "मैं सांस नहीं ले पा रहा हूँ।",
      "asr_transcript": "मैं सांस नहीं ले पा रहा हूँ।",
      "asr_ms": 450.53,
      "expected_pairs": [],
      "got_pairs": [],
      "expected_safety": true,
      "got_safety": true,
      "concept_ok": true,
      "safety_ok": true,
      "auto_committed": false
    },
    {
      "lang": "hi",
      "source_text": "मुझे पता नहीं बुखार है या नहीं।",
      "asr_transcript": "मुझे पता नहीं बुखार है या नहीं।",
      "asr_ms": 491.32,
      "expected_pairs": [
        [
          "E_91",
          "UNKNOWN"
        ]
      ],
      "got_pairs": [
        [
          "E_91",
          "UNKNOWN"
        ]
      ],
      "expected_safety": false,
      "got_safety": false,
      "concept_ok": true,
      "safety_ok": true,
      "auto_committed": false
    },
    {
      "lang": "mr",
      "source_text": "मला ताप आणि खोकला आहे, उलटी नाही.",
      "asr_transcript": "मला ताप आणि खोकला आहे, उल्टी नाही।",
      "asr_ms": 557.24,
      "expected_pairs": [
        [
          "E_91",
          "PRESENT"
        ],
        [
          "E_201",
          "PRESENT"
        ],
        [
          "E_211",
          "ABSENT"
        ]
      ],
      "got_pairs": [
        [
          "E_201",
          "PRESENT"
        ],
        [
          "E_91",
          "PRESENT"
        ],
        [
          "E_211",
          "ABSENT"
        ]
      ],
      "expected_safety": false,
      "got_safety": false,
      "concept_ok": true,
      "safety_ok": true,
      "auto_committed": false
    },
    {
      "lang": "mr",
      "source_text": "मला श्वास घेता येत नाही.",
      "asr_transcript": "येत नहीं।",
      "asr_ms": 263.12,
      "expected_pairs": [],
      "got_pairs": [],
      "expected_safety": true,
      "got_safety": false,
      "concept_ok": true,
      "safety_ok": false,
      "auto_committed": false
    },
    {
      "lang": "mr",
      "source_text": "माझ्या उजव्या गुडघ्यात दुखतंय.",
      "asr_transcript": "उजव्या गुडग्यात दुख तये",
      "asr_ms": 452.6,
      "expected_pairs": [
        [
          "E_55",
          "PRESENT"
        ]
      ],
      "got_pairs": [],
      "expected_safety": false,
      "got_safety": false,
      "concept_ok": false,
      "safety_ok": true,
      "auto_committed": false
    }
  ]
}
```
Authentic consented clinical patient speech recordings: **0** (`en=0, hi=0, mr=0, code-mixed=0`).
