# Evaluation Results & Research Limitations

## Frozen DDXPlus Synthetic Benchmark (Unmodified Model)
| Evaluation | Synthetic Cases | Top-1 Accuracy |
| --- | ---: | ---: |
| Full information | 134,529 | 99.602% |
| Adaptive (5 questions) | 2,000 | 79.50% |
| Adaptive (10 questions) | 2,000 | 94.75% |
| Adaptive (15 questions) | 2,000 | 97.95% |
| Adaptive (20 questions) | 2,000 | 97.35% |

*Corrected in RC-20: earlier documentation conflated the 134,529 full-information sample size with adaptive runs (2,000 cases/budget). Synthetic accuracy does not establish clinical safety or patient diagnostic performance.*

## Mandatory External Clinical & Platform Limitations
- Independent clinician review of patient-language NLP and emergency red-flag rules remains incomplete.
- Prospective clinical evaluation, authentic medical speech evaluation, and native-speaker medical translation review remain incomplete.
- Hindi and Marathi ASR exceed the 20% WER gate and remain restricted by default.
- Manual assistive-technology screen-reader evaluation (NVDA/JAWS/VoiceOver) remains incomplete.
- Signed Windows EXE installer remains unavailable (missing tooling / WDAC restrictions).
- Live Linux/Render container memory measurement and cross-browser HTTPS→loopback permission testing require live deployment authorization (WSL/Docker are not installed locally).
- 3,600 s hardware soak in `9.1.1rc1` was stopped early at user request (`826.83 s`, `126` paired cycles, `0` failures); Gate 43/58 stays honestly open until a full uninterrupted 3,600 s run completes.
