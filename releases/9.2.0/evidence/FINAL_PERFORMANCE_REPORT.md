# Performance and workload report (9.1.1rc1)

Measured on local laptop: 20 physical / 28 logical CPU cores, 15.71 GB usable RAM, `NVIDIA GeForce RTX 5050 Laptop GPU, 610.74, 8151 MiB, 0 MiB, 0 %`.

## Cold startup and API latency

- Cold startup to `/health/ready`: **2076.31 ms** (warm backend RSS: **349.04 MB**; core ZIP: **23.21 MB**; doctor GLB: **8.52 MB**).

| Endpoint / Micro-benchmark | n | p50 (ms) | p95 (ms) | p99 (ms) | Max (ms) |
| --- | ---: | ---: | ---: | ---: | ---: |
| `health_ready` | 25 | 15.135 | 22.126 | 25.711 | 25.711 |
| `anatomy_regions` | 20 | 15.317 | 17.065 | 20.728 | 20.728 |
| `conversation_start_nlp` | 25 | 37.836 | 39.617 | 39.718 | 39.718 |
| `conversation_confirm_inference_eig` | 25 | 25.528 | 35.417 | 35.771 | 35.771 |
| `conversation_summary` | 25 | 23.428 | 25.898 | 26.109 | 26.109 |
| `conversation_delete` | 25 | 19.847 | 26.359 | 29.883 | 29.883 |
| `bayesian_posterior_and_entropy` | 50 | 0.037 | 0.114 | 0.286 | 0.286 |
| `eig_select_next` | 50 | 0.227 | 0.493 | 0.641 | 0.641 |

## Browser frame pacing (D3D11 headless)

| Route | Frames | Seconds | Mean FPS | p95 frame (ms) |
| --- | ---: | ---: | ---: | ---: |
| `consultation` | 379 | 6.52 | 58.16 | 16.80 |
| `body-map` | 387 | 6.52 | 59.39 | 16.80 |

## Continuous packaged workloads

| Profile | Elapsed (s) | Target (s) | Cycles | Median (ms) | p95 (ms) | Max gap (s) | Failures | RSS min–max (MB) | Passed |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- | --- |
| hardware | 826.83 | 3600 | 126 | 91 | 209 | 7.09 | 0 | 61.3–350.8 | False |
| low (2D) | 904.78 | 900 | 136 | 142 | 239 | 6.81 | 0 | 57.3–349.7 | True |

Hardware renderer reported by Chromium: `ANGLE (Intel, Intel(R) UHD Graphics (0x0000A788) Direct3D11 vs_5_0 ps_5_0, D3D11)` (Windows Optimus selected Intel UHD rather than RTX 5050 for headless Chromium). No matched historical baseline supports a speedup percentage claim.
