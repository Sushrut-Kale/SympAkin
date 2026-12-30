# Audio Preprocessing Pipeline Report
- Implemented in `voice/audio/preprocessing.py`.
- Pipeline: multi-channel -> mono averaging -> polyphase resampling (`scipy.signal.resample_poly`) to 16 kHz -> DC mean subtraction -> clipping diagnostics -> conservative `-26 dBFS` peak-limited gain normalization without aggressive spectral subtraction that could strip consonants/negations.
