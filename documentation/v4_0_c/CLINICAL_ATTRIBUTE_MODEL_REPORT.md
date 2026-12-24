# Clinical Attribute Extraction Feasibility Report

- Remediated records available: `812` train docs, `33` validation docs; label distribution: `{"DURATION": 71, "LATERALITY": 655, "SEVERITY": 157, "FREQUENCY": 121, "TRIGGER": 18, "ONSET": 39, "RELIEVING_FACTOR": 5}`.
- Recommendation: **`RETAIN_V4_0_B_DETERMINISTIC_ATTRIBUTE_RULES`**.
- Rationale: Zero human-annotated attribute records exist locally (only 890 weak documents across multiple sparse attribute classes). Deterministic severity/duration/onset/frequency/measurement regex+unit extractors prevent hallucinated numeric values and remain preferred until human-reviewed attribute data is curated.
