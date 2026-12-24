# Evaluation Exposure History
| Dataset | Classification | Notes |
|---|---|---|
| `ner_gold_remediated_v4_0_c (evaluation, n=745)` | **INDEPENDENT** | Human-annotated MedMentions + NCBI Disease gold spans; 0 exact/PMID/component overlap with train/val/cal; never accessed by V4.0-C/D. |
| `semantic_pairs_remediated_v4_0_c (evaluation, n=8,658)` | **INDEPENDENT** | 0 surface-term or canonical cluster overlap with train/val/cal; includes 1,277 untouched HARD_NEGATIVE pairs. |
| `clinical_context_remediated_v4_0_c (evaluation, n=65 docs) & answer_understanding (evaluation)` | **INDEPENDENT** | Conversation-cluster isolated (0 overlap with train/val/cal), HOWEVER labels are LOCAL_WEAK_SUPERVISION_1.0.0 — measure weak-label agreement ONLY, not human clinical truth. |
| `ner_weak_filtered_train_v4_0_c & 40-case dev simulation` | **DEVELOPMENT_ONLY** | Used in V4.0-C training or V4.0-D development benchmarking. |
| `human_review_queue_v4_0_b.csv (n=750)` | **DEVELOPMENT_ONLY** | Model-selected triage queue; 0/750 reviewed (750 PENDING_HUMAN_REVIEW). Human patient-language gold eval BLOCKED. |
| `DDXPlus locked test split (n=134,529)` | **PREVIOUSLY_EXPOSED** | Previously executed in V3.0 benchmark (Top-1 99.602% full / 97.35% adaptive); preserved untouched and NOT re-evaluated as a fresh test. |
| `v4_0_b_improved_weak_validation.jsonl & 300-doc MedMentions val slice` | **DEVELOPMENT_ONLY** | Used during V4.0-B weak supervision optimization (cleanly isolated from evaluation). |
