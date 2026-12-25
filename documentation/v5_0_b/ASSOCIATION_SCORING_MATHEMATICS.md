# Association Scoring Mathematics
`Score(d) = max(0, (0.80*(sum(w_s * a_{d,s}) / sum(w_s)) + 0.20*cov_ratio) - neg_penalty - conflict_penalty)`. Strictly a bounded relevance heuristic (`ASSOCIATION_RELEVANCE_SCORE`), NOT a probability.
