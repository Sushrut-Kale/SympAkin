# DDXPlus Parent-Child Dependency Failure Analysis (N=500 Distinct Validate Cases)

- **Parent-Child Observations Checked:** `3184` active parent edges across `500` distinct DDXPlus validate records.
- **Active-Parent Satisfied:** `3070 / 3184` (**`0.9642`**).
- **Finding:** The remaining `3.58%` inconsistency (`114/3,184`) originates upstream in DDXPlus synthetic data generation where child attributes (`E_130..E_136`, `E_152`, `E_54`, `E_55`) appear even when their `code_question` binary parent (`E_129` rash, `E_151` swelling, `E_53` pain) is emitted as absent. Runtime `evidence_projection.py` blocks unparented child features from distorting secondary engines.

| Missing Parent Edge | Occurrences (N=500) |
|---|---|
| `E_130->E_129` | 11 |
| `E_131->E_129` | 11 |
| `E_135->E_129` | 11 |
| `E_133->E_129` | 11 |
| `E_136->E_129` | 11 |
| `E_132->E_129` | 11 |
| `E_134->E_129` | 11 |
| `E_152->E_151` | 7 |
| `E_55->E_53` | 5 |
| `E_54->E_53` | 5 |
