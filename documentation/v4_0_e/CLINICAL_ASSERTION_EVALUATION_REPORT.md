# Clinical Assertion Evaluation Report
- Weak-label evaluation (`106` unseen cues, support `{"UNCERTAIN": 21, "ABSENT": 37, "PRESENT": 48}`): Rules `acc=0.9434, mf1=0.698` (false PRESENT `0.0`, false ABSENT `0.0`); DistilBERT `acc=0.9906, mf1=0.7416`; Disagreement rate `0.0566`.
- Synthetic adversarial challenge: `4/8` (`fever without cough, headache present` failed due to comma clause defect).
