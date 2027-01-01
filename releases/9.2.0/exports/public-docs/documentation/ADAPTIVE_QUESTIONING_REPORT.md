# ADAPTIVE QUESTIONING BENCHMARK REPORT (PHASE 6 & 14)

Evaluated identically via air-gapped `PatientSimulatorView` -> `DisclosedState` on `validate` (`N=1500`).

```mermaid
flowchart LR
    S0["Initial Chief Complaint + Demographics"] --> E["Compute Disclosed Posterior P(D|E)"]
    E --> SAF["Independent Safety Screen"]
    SAF --> ELG["Filter Eligible Unasked Questions"]
    ELG --> EIG["Rank by EIG = H(D) - E[H(D|E,Q)]"]
    EIG --> STP{"Stopping / Abstention Criterion?"}
    STP -->|No| Q["Ask Best Question Q*"] --> ANS["Update Log-Posterior (PRESENT/ABSENT/UNKNOWN)"] --> E
    STP -->|Yes| OUT["Return Differential + Explanation or Abstain"]
```

| Strategy | Budget | Top-1 Acc | Top-3 Acc | Top-5 Acc | Macro-F1 | MRR | ECE | 95% Bootstrap CI |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| random | 1 | 0.356 | 0.59933 | 0.72 | 0.33848 | 0.51552 | 0.03193 | [0.33267, 0.38003] |
| random | 3 | 0.39533 | 0.632 | 0.74133 | 0.37963 | 0.5505 | 0.03992 | [0.37032, 0.42067] |
| random | 5 | 0.42067 | 0.66133 | 0.77867 | 0.41749 | 0.57566 | 0.03726 | [0.396, 0.44733] |
| random | 10 | 0.51533 | 0.752 | 0.84267 | 0.53601 | 0.65519 | 0.03393 | [0.49165, 0.54435] |
| random | 15 | 0.588 | 0.808 | 0.87933 | 0.58331 | 0.71463 | 0.03282 | [0.56232, 0.61003] |
| random | 20 | 0.65667 | 0.87533 | 0.926 | 0.6569 | 0.77306 | 0.02504 | [0.63333, 0.67768] |
| random | 30 | 0.74933 | 0.918 | 0.95667 | 0.73858 | 0.84087 | 0.02127 | [0.72933, 0.77] |
| static_freq | 1 | 0.336 | 0.57667 | 0.69667 | 0.31686 | 0.49514 | 0.03868 | [0.31232, 0.36067] |
| static_freq | 3 | 0.658 | 0.89 | 0.94267 | 0.6208 | 0.78396 | 0.05043 | [0.63495, 0.68267] |
| static_freq | 5 | 0.72333 | 0.952 | 0.99067 | 0.68797 | 0.83834 | 0.04729 | [0.7006, 0.74537] |
| static_freq | 10 | 0.818 | 0.98733 | 0.994 | 0.79043 | 0.89985 | 0.02596 | [0.7993, 0.83835] |
| static_freq | 15 | 0.906 | 0.994 | 0.998 | 0.87461 | 0.94771 | 0.01392 | [0.89098, 0.922] |
| static_freq | 20 | 0.90867 | 0.994 | 0.998 | 0.87805 | 0.94904 | 0.0143 | [0.89298, 0.92572] |
| static_freq | 30 | 0.95933 | 0.998 | 1.0 | 0.93782 | 0.97883 | 0.01332 | [0.95, 0.96835] |
| eig_hybrid | 1 | 0.44867 | 0.70867 | 0.79867 | 0.44675 | 0.60544 | 0.04039 | [0.42232, 0.47768] |
| eig_hybrid | 3 | 0.68933 | 0.842 | 0.894 | 0.67501 | 0.78211 | 0.01741 | [0.66597, 0.71133] |
| eig_hybrid | 5 | 0.816 | 0.91133 | 0.948 | 0.80892 | 0.87208 | 0.01305 | [0.79663, 0.838] |
| eig_hybrid | 10 | 0.94333 | 0.974 | 0.98333 | 0.9284 | 0.96193 | 0.01623 | [0.93298, 0.954] |
| eig_hybrid | 15 | 0.978 | 0.994 | 0.99667 | 0.95878 | 0.98656 | 0.01025 | [0.97133, 0.98467] |
| eig_hybrid | 20 | 0.986 | 0.99733 | 0.99733 | 0.96499 | 0.99184 | 0.00488 | [0.98098, 0.99133] |
| eig_hybrid | 30 | 0.992 | 0.99933 | 1.0 | 0.97054 | 0.99583 | 0.00366 | [0.98765, 0.996] |

- **Early-Stopping Adaptive EIG (`max=20`):** Mean questions = `5.39`, Top-1 = `0.97467`, Top-3 = `0.996`, Abstention Rate = `0.008`.
