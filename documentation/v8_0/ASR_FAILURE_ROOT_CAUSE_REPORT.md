# ASR Failure Root Cause Report

Reproduced V7.1 `whisper-small` Marathi WER on exposed clips:
```json
{
  "language_mr_transcribe_greedy": {
    "corpus_wer_norm": 1.1887,
    "sub": 196,
    "del": 0,
    "ins": 56,
    "ref_words": 212,
    "latin_script_outputs": 2,
    "repetition_loops": 0
  },
  "language_mr_transcribe_beam5": {
    "corpus_wer_norm": 1.0613,
    "sub": 163,
    "del": 33,
    "ins": 29,
    "ref_words": 212,
    "latin_script_outputs": 1,
    "repetition_loops": 1
  },
  "auto_detect_transcribe_greedy": {
    "corpus_wer_norm": 1.1934,
    "sub": 196,
    "del": 0,
    "ins": 57,
    "ref_words": 212,
    "latin_script_outputs": 2,
    "repetition_loops": 0
  },
  "language_mr_translate_check": {
    "corpus_wer_norm": 1.1415,
    "sub": 178,
    "del": 32,
    "ins": 32,
    "ref_words": 212,
    "latin_script_outputs": 10,
    "repetition_loops": 0
  }
}
```
Conclusion: pipeline did **NOT** accidentally run `task='translate'` (`10/10` Latin output under translate vs `2/10` under transcribe). Failure was caused by **244M `whisper-small` capacity limits on Marathi** (196 substitutions + 56 insertions / 212 ref words + rare Latin fallback & beam loops).
