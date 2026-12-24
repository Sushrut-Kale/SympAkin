# Canonical Retrieval Failure Analysis (n=3,647 Eval Positives)
- Research Hybrid: Strict ID Top-1=`0.2545`, Equivalent Top-1=`0.459` (CI [0.4437, 0.4746]), Top-3=`0.618`, Top-5=`0.674`, Top-10=`0.7401`, MRR@5=`0.5425`, Recall@50=`0.9166`, Selective Top-1=`0.604` (abstain rate `0.4675`).
- Unrestricted (n=1,000): Top-1=`0.357`, Top-5=`0.54`, Recall@50=`0.709`.
- Failure Breakdown: `{"retrieved_in_top50_but_misranked": 1174, "present_in_index_but_not_retrieved_top50": 243, "target_absent_from_index": 556}`.
- Ambiguous 494 eval terms handled: `250/494` (`50.6%`).
