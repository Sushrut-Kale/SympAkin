# Noisy Evidence Robustness & Safeguards

- Preserved budget-10 development sensitivity baseline: `clean=0.944`, `unknown_20pct=0.94`, `noise_flip_10pct=0.704`, `combined=0.66`.
- Remediated non-diagnostic safeguards in V5.0-E-R: explicit two-step `CORRECT` workflow (`CS37/CS39`), uncertainty/unknown preservation (`unknown_converted_to_absent=0`), contradiction detection, and confidence/entropy abstention thresholds. Confirmed observations are never silently overwritten.
