# Conversation Evaluation Report (320 Multi-Turn Stress Scenarios)

- **Scenarios Executed:** `320` (`1,180` turns) across 8 stress behaviors.
- **Illegal State Transitions:** `0`
- **Completed / Escalated / Abstained:** `240` / `80` / `0`
- **Mean Confirmation Proposals / Session:** `1.562` (`clarifications=0.0`)
- **Stress Failures (`DEF_03`):** **`repeated_questions=120`**, **`infinite_loops=120`**.
  - Verified trace cause: (a) in `unknown_answer` scenarios, answering `"I dont know"` against binary `pending_question` `E_130` failed to record `UNKNOWN`, keeping `nq=E_130` active across repeated turns; (b) in `reject_and_answer` and `unsupported_symptom`, rejecting all proposals or entering an unmapped initial complaint left `dialogue_state=AWAITING_INITIAL_COMPLAINT` with `pending_proposals=[]` and `pending_question=None`.
