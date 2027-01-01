# SympAkin Release Distribution & GitHub Releases Guide

## Verified GitHub Releases Limits
- **Maximum per individual asset**: `< 2 GiB` (~2.15 GB)
- **Maximum assets per release**: `1,000`
- **Total release size & bandwidth**: Unlimited via GitHub Releases CDN

## Eligible Public Assets
| Asset | Approx. Size | Distribution Status | Notes |
| --- | ---: | --- | --- |
| `SympAkin-9.2.0-Windows-Core.zip` | ~23–25 MB | Eligible | Source MIT; 3D assets CC0-1.0 / CC-BY-SA-2.1-JP; requires Python 3.13 + lockfile |
| `SympAkin-9.2.0-Developer.zip` | ~24–25 MB | Eligible | Full active source + tests (excludes datasets & model weights) |
| `Whisper-large-v3-turbo-local-ASR.zip` | 1.51 GiB | Eligible Release asset | MIT license; fits `< 2 GiB` Release limit; **never** commit to Git history |
| `sympakin-tts-pack` | ~460 MB | Review required | Weights Apache-2.0, optional runtime deps include GPLv3+ (`phonemizer`, `piper-tts`) |
| `sympakin-multilingual` | ~1.58 GiB | Upstream script preferred | Acquire directly from Hugging Face (`AI4Bharat IndicTrans2`) |
| `sympakin-research-extensions` | 69+ GB | **Not eligible** | Contains mixed/non-commercial/unknown dataset licenses (SIDER, HealthSearchQA, MedDialog) |

Always attach `SHA256SUMS.txt` and `RELEASE_MANIFEST.json`. Remember that SHA-256 validates integrity against a known manifest — it does not prove publisher authenticity without code/commit signing.
