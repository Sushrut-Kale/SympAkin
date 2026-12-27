# Adaptive Question Controls & Uncertainty Semantics Report

- `AdaptiveQuestionCard.tsx` dynamically adapts UI controls to backend DDXPlus question types: **Binary (`Yes`/`No`)**, **Single-Choice**, **Multi-Select** toggle chips (verified in `v6_0_c_experience.test.tsx`), and **0–10 Numeric Severity Scale** slider + quick numeric buttons alongside explicit **I don't know / Skip** (`UNKNOWN`) and **Not sure / Uncertain** (`UNCERTAIN`) actions (`08_asking_question.png`, `SCEN_15`..`SCEN_17`).
- Also displays the exact backend EIG rationale (`Why asked: Maximizes expected Shannon entropy reduction...`).
