# SympAkin V9.1.0 — Mathematical Foundations

## 1. Log-Space Bernoulli Naive Bayes
For $K = 49$ pathology classes $D_k$ and $M = 363$ binary evidence tokens $e_j \in \{0, 1\}$:
$$\log P(D_k \mid E) \propto \log P(D_k) + \sum_{j \in E_{\text{present}}} \log P(e_j = 1 \mid D_k) + \sum_{j \in E_{\text{absent}}} \log (1 - P(e_j = 1 \mid D_k))$$
Unknown or unconfirmed evidences are omitted from the sum (marginalized under conditional independence). Laplace smoothing ($\alpha = 1.0$) prevents zero probabilities.

## 2. Numerical Stability & Temperature Scaling
Log-sum-exp normalization with temperature $T = 1.0073$ (calibrated on `102,570` validation rows):
$$P_T(D_k \mid E) = \frac{\exp(\ell_k / T)}{\sum_{c=1}^{K} \exp(\ell_c / T)}, \quad \ell_k = \log P(D_k, E) - \max_c \log P(D_c, E)$$
Validation ECE (15 bins) improved from `0.00040` (uncalibrated) to `0.00038` (`T=1.0073`), NLL `0.01066`, Brier `0.00636`.

## 3. Shannon Entropy & Expected Information Gain (EIG)
Current diagnostic uncertainty:
$$H(D \mid E) = -\sum_{k=1}^{K} P_T(D_k \mid E) \log_2 P_T(D_k \mid E)$$
For an unasked binary evidence $q$, the Expected Information Gain is:
$$\text{EIG}(q \mid E) = H(D \mid E) - \sum_{v \in \{0, 1\}} P(q = v \mid E) \, H(D \mid E, q = v)$$
SympAkin selects $q^* = \arg\max_{q \notin E} \text{EIG}(q \mid E)$ at each adaptive turn.

## 4. Worked Illustrative Example (Not Clinical Performance)
Suppose 2 equiprobable pathologies ($H = 1.0$ bit). If symptom $q_1$ occurs with $P(q_1=1|D_1)=0.9$ and $P(q_1=1|D_2)=0.1$, then $P(q_1=1)=0.5$, conditional entropy $H(D|q_1) \approx 0.469$ bits, yielding $\text{EIG}(q_1) \approx 0.531$ bits.

## 5. Complexity & Limitations
Per-turn EIG evaluation over $U$ remaining questions and $K=49$ classes is $O(U \cdot K)$ vectorized in NumPy. Conditional independence is an approximation; therefore synthetic benchmark probabilities are NOT real-world clinical risk estimates. Association scores from the 226,782-node knowledge graph are strictly separated from $P_T(D_k \mid E)$.
