# ASR Routing and Fallback Report

Qualification-gated routing (`GET /api/v1/language/capabilities`):
```json
{
  "en": {
    "model": "openai/whisper-large-v3-turbo",
    "license": "MIT",
    "dataset": "google/fleurs en_us dev[40:240]",
    "n_clips": 200,
    "wer_norm": 0.0504,
    "cer_norm": 0.022,
    "p50_latency_ms": 384.1,
    "target_max_wer": 0.1,
    "qualified": true,
    "default_mode": "QUALIFIED_RESEARCH",
    "notes": "Beats <=10% EN target on 200 fresh authentic clips (5.04% WER, 2.20% CER). Not clinically validated."
  },
  "hi": {
    "model": "openai/whisper-large-v3-turbo",
    "license": "MIT",
    "dataset": "google/fleurs hi_in dev[40:239] + Kathbath CC0-1.0 (100)",
    "n_clips": 199,
    "wer_norm": 0.3108,
    "kathbath_wer_norm": 0.3317,
    "cer_norm": 0.1349,
    "p50_latency_ms": 1084.5,
    "target_max_wer": 0.2,
    "qualified": false,
    "default_mode": "RESTRICTED_EXPERIMENTAL_TYPED_FALLBACK",
    "notes": "Nearly halved V7.1 whisper-small (60.0% -> 31.08% FLEURS, 33.17% Kathbath CC0), but exceeds <=20% qualification target. Draft-only transcript review + typed fallback enforced."
  },
  "mr": {
    "model": "steja/whisper-small-marathi",
    "license": "Apache-2.0",
    "dataset": "google/fleurs mr_in dev[40:240]",
    "n_clips": 200,
    "wer_norm": 0.5186,
    "wer_norm_raw_with_prefix": 0.5517,
    "turbo_reference_wer_norm": 0.8192,
    "turbo_reference_cer_norm": 0.2528,
    "cer_norm": 0.1699,
    "p50_latency_ms": 2276.1,
    "target_max_wer": 0.2,
    "qualified": false,
    "default_mode": "RESTRICTED_EXPERIMENTAL_TYPED_FALLBACK",
    "notes": "Cut V7.1 whisper-small (109.04% -> 51.86% stripped / 55.17% raw; special <|mr|> prefix stripped before scoring), while whisper-large-v3-turbo reached 25.28% CER. Exceeds <=20% target -> draft-only experimental mode with typed fallback enforced. Note durgesh10/whisper-medium-marathi collapsed ('!' loop, WER=1.0) and was rejected."
  }
}
```
Unqualified voice modes default to **experimental/restricted with localized typed input fallback**; zero silent switching to lower-quality models.
