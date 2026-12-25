# Full Runtime Process-Tree Memory & GPU Verification

_Generated UTC: 2026-12-25T16:32:26.267119+00:00_

{
  "worker_spawned": true,
  "worker_health": {
    "status": "HYBRID_READY",
    "license_profile": "research_only",
    "device": "cuda",
    "uptime_seconds": 6.95,
    "models": {
      "ner_medical": "sympakin_ner_biomedbert_gold_plus_weak_s42",
      "semantic_encoder": "sympakin_semantic_bge_small_en_v1_5_ft",
      "clinical_context_assertion": "sympakin_context_assertion_distilbert",
      "dialogue_answer": "sympakin_dialogue_answer_distilbert"
    },
    "error": null
  },
  "nlp_inference_mode": {
    "ner_model": "sympakin_ner_biomedbert_gold_plus_weak_s42",
    "semantic_encoder": "sympakin_semantic_bge_small_en_v1_5_ft",
    "context_policy": "v4_0_b_rules_primary+distilbert_shadow",
    "dialogue_model": "sympakin_dialogue_answer_distilbert"
  },
  "baseline_rss_mb": 2763.29,
  "active_main_rss_mb": 2806.37,
  "active_child_processes": [
    {
      "pid": 31476,
      "name": "python.exe",
      "rss_mb": 5.59
    },
    {
      "pid": 26500,
      "name": "python.exe",
      "rss_mb": 1616.69
    }
  ],
  "active_aggregate_process_tree_rss_mb": 4428.65,
  "post_shutdown_child_processes": 0,
  "lru_cache_bounded_size": true,
  "loader_status": {
    "cached_association_bundles": [
      "unrestricted_cohort_4",
      "research_only_cohort_1",
      "research_only_cohort_4"
    ],
    "cached_probabilistic_models": [
      "ddxplus_mixed_parent_nb_v5c",
      "phenopacket_conditional_phenotype_v5c"
    ],
    "max_cached_association_bundles": 3
  },
  "gpu_snapshot": {
    "queried": true,
    "gpu_name": "NVIDIA GeForce RTX 5050 Laptop GPU",
    "vram_used_mb": 1386.0,
    "vram_total_mb": 8151.0
  },
  "system_ram_total_gb": 15.71,
  "system_ram_available_gb": 2.16
}
