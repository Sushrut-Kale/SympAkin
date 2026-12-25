# Original Defect Reproduction Report (Pre-Fix Baseline)

```json
{
  "reproduced_utc": "2026-12-25T17:21:17.085188+00:00",
  "def_01": {
    "reproduced": true,
    "proposal_id": "prop_r1_E_91_1",
    "proposed_assertion": "PRESENT",
    "sent_action": "CONFIRM",
    "sent_override_presence_status": "ABSENT",
    "committed_items_count": 1,
    "recorded_state": "ABSENT",
    "affected_module": "backend/app/services/assessment_service.py::confirm_evidence_batch"
  },
  "def_02": {
    "reproduced": true,
    "configured_timeout_ms": 50.0,
    "task_sleep_ms": 350.0,
    "observed_caller_wall_ms": 3181.15,
    "engine_execution_status": "TIMED_OUT",
    "affected_module": "backend/app/reasoning/reasoning_coordinator.py::orchestrate (with ThreadPoolExecutor wait=True)"
  },
  "def_03": {
    "reproduced": true,
    "unknown_answer_q1": "E_130",
    "unknown_answer_q2": "E_130",
    "unknown_answer_next_state": "AWAITING_MEDICAL_ANSWER",
    "reject_all_next_state": "AWAITING_INITIAL_COMPLAINT",
    "reject_all_has_prompt_or_q": false,
    "unsupported_init_state": "AWAITING_INITIAL_COMPLAINT",
    "unsupported_has_proposals_or_q": false,
    "affected_modules": [
      "nlp/conversation/conversation_engine.py",
      "nlp/conversation/intent_classifier.py",
      "nlp/conversation/answer_interpreter.py"
    ]
  },
  "spurious_commits_reproduction": {
    "total_incidents": 10,
    "incidents": [
      {
        "vignette_idx": 1,
        "input_text": "chest pain and fever",
        "gold_expected_eids": [
          "E_53",
          "E_91"
        ],
        "committed_spurious_eid": "E_55",
        "proposed_value": null,
        "source_span": null,
        "origin_stage": "CONCEPT_LINKING_OR_BENCHMARK_GOLD_SPEC"
      },
      {
        "vignette_idx": 3,
        "input_text": "headache and nausea",
        "gold_expected_eids": [
          "E_148"
        ],
        "committed_spurious_eid": "E_53",
        "proposed_value": null,
        "source_span": null,
        "origin_stage": "CONCEPT_LINKING_OR_BENCHMARK_GOLD_SPEC"
      },
      {
        "vignette_idx": 6,
        "input_text": "chest pain and fever",
        "gold_expected_eids": [
          "E_53",
          "E_91"
        ],
        "committed_spurious_eid": "E_55",
        "proposed_value": null,
        "source_span": null,
        "origin_stage": "CONCEPT_LINKING_OR_BENCHMARK_GOLD_SPEC"
      },
      {
        "vignette_idx": 8,
        "input_text": "headache and nausea",
        "gold_expected_eids": [
          "E_148"
        ],
        "committed_spurious_eid": "E_53",
        "proposed_value": null,
        "source_span": null,
        "origin_stage": "CONCEPT_LINKING_OR_BENCHMARK_GOLD_SPEC"
      },
      {
        "vignette_idx": 11,
        "input_text": "chest pain and fever",
        "gold_expected_eids": [
          "E_53",
          "E_91"
        ],
        "committed_spurious_eid": "E_55",
        "proposed_value": null,
        "source_span": null,
        "origin_stage": "CONCEPT_LINKING_OR_BENCHMARK_GOLD_SPEC"
      },
      {
        "vignette_idx": 13,
        "input_text": "headache and nausea",
        "gold_expected_eids": [
          "E_148"
        ],
        "committed_spurious_eid": "E_53",
        "proposed_value": null,
        "source_span": null,
        "origin_stage": "CONCEPT_LINKING_OR_BENCHMARK_GOLD_SPEC"
      },
      {
        "vignette_idx": 16,
        "input_text": "chest pain and fever",
        "gold_expected_eids": [
          "E_53",
          "E_91"
        ],
        "committed_spurious_eid": "E_55",
        "proposed_value": null,
        "source_span": null,
        "origin_stage": "CONCEPT_LINKING_OR_BENCHMARK_GOLD_SPEC"
      },
      {
        "vignette_idx": 18,
        "input_text": "headache and nausea",
        "gold_expected_eids": [
          "E_148"
        ],
        "committed_spurious_eid": "E_53",
        "proposed_value": null,
        "source_span": null,
        "origin_stage": "CONCEPT_LINKING_OR_BENCHMARK_GOLD_SPEC"
      },
      {
        "vignette_idx": 21,
        "input_text": "chest pain and fever",
        "gold_expected_eids": [
          "E_53",
          "E_91"
        ],
        "committed_spurious_eid": "E_55",
        "proposed_value": null,
        "source_span": null,
        "origin_stage": "CONCEPT_LINKING_OR_BENCHMARK_GOLD_SPEC"
      },
      {
        "vignette_idx": 23,
        "input_text": "headache and nausea",
        "gold_expected_eids": [
          "E_148"
        ],
        "committed_spurious_eid": "E_53",
        "proposed_value": null,
        "source_span": null,
        "origin_stage": "CONCEPT_LINKING_OR_BENCHMARK_GOLD_SPEC"
      }
    ]
  }
}
```
