# Robustness & Sensitivity Perturbation Report (Budget 10, N=250)

| Condition | Top-1 | Top-3 | NLL | ECE |
|---|---|---|---|---|
| `clean_b10` | `0.944` | `0.968` | `0.17274` | `0.01804` |
| `noise_flip_10pct_b10` | `0.704` | `0.836` | `2.53962` | `0.21276` |
| `unknown_20pct_b10` | `0.94` | `0.964` | `0.21768` | `0.04169` |
| `combined_noise10_unk20_b10` | `0.66` | `0.836` | `2.2308` | `0.20411` |

Observation: 10% evidence bit-flips degrade calibrated NLL (`0.1727 -> 2.5396`) and ECE (`0.0180 -> 0.2128`), whereas 20% missingness (`UNKNOWN`) maintains `top1=0.9400` because `UNKNOWN` induces zero likelihood penalty.
