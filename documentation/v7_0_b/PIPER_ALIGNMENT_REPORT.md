# Piper Alignment Report

`rhasspy/piper-voices` ONNX graphs omit an explicit duration output tensor (`outputs = ['output']`). Therefore `voice/alignment/aligner.py:align_piper_acoustic_dp` computes 10 ms RMS energy curves, detects real acoustic silence valleys (`energy < 0.065`, `>= 40 ms`) to anchor punctuation pauses, and performs bounded Viterbi energy-matching refinement per clause.
- **Runs tested:** `18` (`en_US-ryan-medium`).
- **Median latency:** `127.71 ms` (`RTF=0.0369`).
- **DP error vs Kokoro ground-truth reference:** median `120.0 ms`, bilabial median `106.15 ms`, within 100 ms `0.4304`.
- **Before vs after silence-valley anchoring:** median dropped from `177.0 ms` -> `120.0 ms`, p95 from `489.46 ms` -> `436.0 ms`.
