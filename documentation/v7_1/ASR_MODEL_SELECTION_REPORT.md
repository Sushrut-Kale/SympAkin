# ASR Model Selection Report

Explicit language routing: `en` -> `openai/whisper-small.en` (Apache-2.0); `hi`/`mr`/`auto`/`hi-en`/`mr-en` -> multilingual `openai/whisper-small` (Apache-2.0), loaded offline locally.

## Authentic `google/fleurs` (CC-BY-4.0) Results (`n=10` per language, CPU)
- **`en_us` (`whisper-small`):** norm WER **`0.0361`**, CER `0.0127`, `p50=511.93 ms` (vs `whisper-small.en` `0.0514` / `752.76 ms`).
- **`hi_in` (`whisper-small`):** norm WER **`0.6000`**, CER `0.2810`, `p50=2,266.90 ms` — **usable only as an editable Stage-A draft; dedicated Indic ASR recommended for V8.0.**
- **`mr_in` (`whisper-small`):** norm WER **`1.0904`**, CER `0.6247`, `p50=2,891.66 ms` — **HONEST LIMITATION: off-the-shelf `whisper-small` fails badly on Marathi speech and is NOT qualified for reliable Marathi voice dictation.**
