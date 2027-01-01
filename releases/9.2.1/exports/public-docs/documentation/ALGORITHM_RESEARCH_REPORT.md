# SYMPAKIN V3 ALGORITHM RESEARCH REPORT (PHASE 3)

## 1. Evaluated Algorithmic Families

1. **Bayesian / Bernoulli Naive Bayes with Exact Log-Space Updates:**
   - **Strengths:** Closed-form incremental log-likelihood updates; native handling of `UNKNOWN`/`NOT_ASKED` missingness (`0` update); exact compatibility with vectorized Expected Information Gain (EIG) across candidate questions at any step $t$; transparent additive log-odds explainability per evidence item.
   - **Limitations:** Conditional independence assumption across co-occurring symptoms leads to overconfident raw posteriors (addressed via temperature scaling on the reserved calibration partition).
2. **Tree & Gradient Boosting Classifiers (`DecisionTree`, `RandomForest`, `LightGBM`):**
   - **Strengths:** Capture non-linear symptom interactions and demographic stratification (`age`, `sex`) in full-information settings.
   - **Limitations:** Standard discriminative trees treat unasked `0` entries identically to confirmed `ABSENT` unless explicitly masked with ternary encoding (`+1 / 0 / -1`) or trained with random feature masking during adaptive simulation. Useful as discriminative upper/reference baselines and hybrid re-rankers after question collection.
3. **Rule & Heuristic Questioning Policies (`Random`, `Static Frequency`, `Symptom Overlap`, `Weighted Matching`):**
   - Essential lower-bound baselines demonstrating the quantitative value of adaptive information-theoretic EIG questioning across tight question budgets ($K \in \{1, 3, 5, 10, 15, 20, 30\}$).
4. **Hybrid Candidate Retrieval (Terminology + BM25 + Knowledge Graph):**
   - Supports broad Tier A/B differential expansion (`153,348` normalized disease catalog across MONDO/DOID/Orphanet/HPO/ICD-10) separately from calibrated DDXPlus Bayesian scoring (`49` pathologies), preventing cross-source probability contamination.
5. **Selective Prediction & Abstention:**
   - Triggers `INSUFFICIENT_EVIDENCE` or `UNSUPPORTED_PRESENTATION` when $H(D)$ stays above threshold, $\max_d P(d)$ falls below confidence floor, or zero candidate pathologies match disclosed evidence.
6. **Deep Reinforcement Learning (PPO / DQN) for Questioning:**
   - *Deferred/Rejected for V3 Core:* Requires simulator reward shaping with lower auditability and slower training vs closed-form vectorized EIG over Bayesian posteriors, while EIG already computes exact one-step optimal entropy reduction in `< 1 ms` per turn.
