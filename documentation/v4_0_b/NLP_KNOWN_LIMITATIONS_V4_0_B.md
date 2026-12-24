# KNOWN LIMITATIONS (V4.0-B RULE-BASED ENGINE)

1. **Literature Exact NER Performance Bounded (`MedMentions F1 = 0.1103`, `NCBI F1 = 0.281`):** Dictionary rules cannot capture long morphological/descriptive PubMed disease mentions or resolve out-of-vocabulary context without neural encoders.
2. **Lexical Hard-Negative Sensitivity (`FP rate = 0.4396`):** Bag-of-token/edit scores confuse clinically distinct minimal pairs unless guarded by explicit `HARD_NEGATIVE_CLUSTERS` or future bi-encoders.
3. **Lack of Human-Annotated Patient-Dialogue Gold Evaluation:** Rule accuracy on `context_and_answers` (`1.0`) reflects synthetic/controlled validation units; real patient conversational evaluation requires adjudication of the `750`-item review queue (`human_review_queue_v4_0_b.jsonl`).
4. **English Scope & Open External Clinical Review:** Non-English dialogue turns remain segregated; all 4 `EMERGENCY_RED_FLAG_RULES` still require external clinician sign-off (`V3.1 EXTERNAL_BLOCKER`).
