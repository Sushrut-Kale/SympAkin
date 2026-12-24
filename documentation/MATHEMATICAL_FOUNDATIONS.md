# SYMPAKIN V3 MATHEMATICAL FOUNDATIONS (PHASE 3)

## 1. Sequential Probabilistic Inference in Log Space

Let $\mathcal{D} = \{d_1, \dots, d_K\}$ denote the finite candidate disease universe (e.g., $K = 49$ DDXPlus pathologies for controlled inference) and $E_t = \{e_1, \dots, e_t\}$ denote only the clinical evidence explicitly disclosed up to turn $t$.

### Posterior Formulation
Using log-space accumulation to prevent floating-point underflow across $t \gg 1$ observations:

$$\ell_t(d_k) = \log P(d_k) + \sum_{j=1}^{t} \Delta \ell(e_j \mid d_k)$$

Under the conditional independence assumption given $d_k$ (Laplace-smoothed Multinomial/Bernoulli likelihoods estimated strictly from `train_fit`), normalization via the Log-Sum-Exp trick yields:

$$m = \max_{k} \ell_t(d_k), \quad \log Z_t = m + \log \sum_{k=1}^{K} \exp\bigl(\ell_t(d_k) - m\bigr), \quad P_t(d_k \mid E_t) = \exp\bigl(\ell_t(d_k) - \log Z_t\bigr)$$

### Six-State Evidence Semantics
For any binary evidence $e$ with smoothed emission $p_k = \text{clip}\bigl(P(e=\text{PRESENT}\mid d_k), \varepsilon, 1-\varepsilon\bigr)$:
- **`PRESENT`**: $\Delta \ell_k = \log p_k$
- **`ABSENT`** (explicitly observed denial): $\Delta \ell_k = \log(1 - p_k)$
- **`UNCERTAIN`**: damped/neutral update ($\Delta \ell_k = 0$ by default)
- **`UNKNOWN` / `NOT_ASKED` / `NOT_APPLICABLE`**: $\Delta \ell_k = 0$ (**never** treated as `ABSENT`)

## 2. Uncertainty via Shannon Entropy

At consultation step $t$, uncertainty over $\mathcal{D}$ is measured in bits:

$$H_t(D) = -\sum_{k:\, P_t(d_k) > 0} P_t(d_k) \log_2 P_t(d_k) \in [0, \log_2 K]$$

## 3. Expected Information Gain (EIG) for Akinator-Style Questioning

For candidate question $Q$ with eligible discrete outcomes $\mathcal{A}_Q$ (e.g. $\{\text{PRESENT}, \text{ABSENT}\}$ or categorical options $v_1,\dots,v_r$), using **only** the disclosed distribution $P_t(D)$ and **never** the patient's hidden answer:

$$P(Q = a \mid E_t) = \sum_{k=1}^{K} P_t(d_k)\, P(Q = a \mid d_k)$$

$$P(d_k \mid E_t, Q=a) = \frac{P_t(d_k)\, P(Q=a \mid d_k)}{P(Q=a \mid E_t)}$$

$$\text{IG}(Q \mid E_t) = H_t(D) - \sum_{a \in \mathcal{A}_Q} P(Q=a \mid E_t)\, H\bigl(D \mid E_t, Q=a\bigr) \ge 0$$

Notice that **Expected Information Gain** $\text{IG}(Q \mid E_t) \ge 0$ always holds by concavity of Shannon entropy, whereas **realized** step-by-step entropy reduction after an unexpected patient answer can temporarily increase entropy before converging.

## 4. Question Scoring Policy & Safety Priority

1. **Hard Emergency Safety Override:** Red-flag safety questions/escalations trigger ahead of entropy optimization whenever red-flag presentation patterns appear.
2. **Composite Candidate Score:**
   $$\text{Score}(Q \mid E_t) = \text{IG}(Q \mid E_t) \cdot w_{\text{rel}}(Q) - \lambda_{\text{burden}}\,\text{Burden}(Q)$$
   subject to hard eligibility rules (not previously asked, prerequisites satisfied, non-redundant, valid license tier).

## 5. Probability Calibration & Selective Abstention

Raw model log-scores $\ell_t(d_k)$ are calibrated using Temperature Scaling ($T > 0$ fitted via negative log-likelihood minimization strictly on the reserved `calibration` partition):

$$P_{\text{cal}}(d_k \mid E_t; T) = \frac{\exp(\ell_t(d_k)/T)}{\sum_j \exp(\ell_t(d_j)/T)}$$

Calibration quality is measured with **Expected Calibration Error (ECE)**, **Multi-class Brier Score**, and **Negative Log-Likelihood (NLL)**. These calibrated probabilities denote **benchmark-calibrated likelihoods on DDXPlus**, NOT real-world clinical probabilities.
