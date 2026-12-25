# End-to-End 8-Mode Research Assessment Benchmark

_Generated UTC: 2026-12-25T16:32:26.266681+00:00_

{
  "LEGACY_BAYESIAN": {
    "license_profile": "unrestricted",
    "vignettes_run": 12,
    "mean_successful_engines": 0.33,
    "latency_p50_ms": 2.1,
    "latency_p95_ms": 2.55,
    "latency_max_ms": 2.78,
    "sample_outputs": [
      {
        "vignette": "v1_acs",
        "successful_engines": [
          "ddxplus_bayesian_eig_v3"
        ],
        "top_organized_candidate": "Pulmonary neoplasm",
        "cross_engine_overlap": 0
      },
      {
        "vignette": "v4_marfan_rare",
        "successful_engines": [],
        "top_organized_candidate": null,
        "cross_engine_overlap": 0
      },
      {
        "vignette": "v5_ed_triage",
        "successful_engines": [],
        "top_organized_candidate": null,
        "cross_engine_overlap": 0
      }
    ]
  },
  "BAYESIAN_WITH_ASSOCIATION_SHADOW": {
    "license_profile": "unrestricted",
    "vignettes_run": 12,
    "mean_successful_engines": 0.5,
    "latency_p50_ms": 3.06,
    "latency_p95_ms": 1728.75,
    "latency_max_ms": 3821.45,
    "sample_outputs": [
      {
        "vignette": "v1_acs",
        "successful_engines": [
          "ddxplus_bayesian_eig_v3"
        ],
        "top_organized_candidate": "Pulmonary neoplasm",
        "cross_engine_overlap": 0
      },
      {
        "vignette": "v4_marfan_rare",
        "successful_engines": [
          "association_unrestricted_cohort_4"
        ],
        "top_organized_candidate": "Stickler syndrome",
        "cross_engine_overlap": 0
      },
      {
        "vignette": "v5_ed_triage",
        "successful_engines": [],
        "top_organized_candidate": null,
        "cross_engine_overlap": 0
      }
    ]
  },
  "EXPANDED_ASSOCIATION_RESEARCH": {
    "license_profile": "unrestricted",
    "vignettes_run": 12,
    "mean_successful_engines": 0.17,
    "latency_p50_ms": 1.71,
    "latency_p95_ms": 10.03,
    "latency_max_ms": 11.76,
    "sample_outputs": [
      {
        "vignette": "v1_acs",
        "successful_engines": [],
        "top_organized_candidate": null,
        "cross_engine_overlap": 0
      },
      {
        "vignette": "v4_marfan_rare",
        "successful_engines": [
          "association_unrestricted_cohort_4"
        ],
        "top_organized_candidate": "Stickler syndrome",
        "cross_engine_overlap": 0
      },
      {
        "vignette": "v5_ed_triage",
        "successful_engines": [],
        "top_organized_candidate": null,
        "cross_engine_overlap": 0
      }
    ]
  },
  "DDXPLUS_MODEL_COMPARISON": {
    "license_profile": "research_only",
    "vignettes_run": 12,
    "mean_successful_engines": 0.83,
    "latency_p50_ms": 66.71,
    "latency_p95_ms": 81.05,
    "latency_max_ms": 81.33,
    "sample_outputs": [
      {
        "vignette": "v1_acs",
        "successful_engines": [
          "ddxplus_bayesian_eig_v3"
        ],
        "top_organized_candidate": "Pulmonary neoplasm",
        "cross_engine_overlap": 0
      },
      {
        "vignette": "v4_marfan_rare",
        "successful_engines": [],
        "top_organized_candidate": null,
        "cross_engine_overlap": 0
      },
      {
        "vignette": "v5_ed_triage",
        "successful_engines": [],
        "top_organized_candidate": null,
        "cross_engine_overlap": 0
      }
    ]
  },
  "NHAMCS_ED_RESEARCH": {
    "license_profile": "research_only",
    "vignettes_run": 12,
    "mean_successful_engines": 0.17,
    "latency_p50_ms": 0.6,
    "latency_p95_ms": 15.2,
    "latency_max_ms": 32.68,
    "sample_outputs": [
      {
        "vignette": "v1_acs",
        "successful_engines": [],
        "top_organized_candidate": null,
        "cross_engine_overlap": 0
      },
      {
        "vignette": "v4_marfan_rare",
        "successful_engines": [],
        "top_organized_candidate": null,
        "cross_engine_overlap": 0
      },
      {
        "vignette": "v5_ed_triage",
        "successful_engines": [
          "nhamcs_ed_lightgbm_v5c",
          "nhamcs_ed_logreg_v5c"
        ],
        "top_organized_candidate": "Pain in joint",
        "cross_engine_overlap": 0
      }
    ]
  },
  "NAMCS_AMBULATORY_RESEARCH": {
    "license_profile": "research_only",
    "vignettes_run": 12,
    "mean_successful_engines": 0.0,
    "latency_p50_ms": 0.58,
    "latency_p95_ms": 3.15,
    "latency_max_ms": 6.07,
    "sample_outputs": [
      {
        "vignette": "v1_acs",
        "successful_engines": [],
        "top_organized_candidate": null,
        "cross_engine_overlap": 0
      },
      {
        "vignette": "v4_marfan_rare",
        "successful_engines": [],
        "top_organized_candidate": null,
        "cross_engine_overlap": 0
      },
      {
        "vignette": "v5_ed_triage",
        "successful_engines": [],
        "top_organized_candidate": null,
        "cross_engine_overlap": 0
      }
    ]
  },
  "PHENOTYPE_EXPLORATION_RESEARCH": {
    "license_profile": "research_only",
    "vignettes_run": 12,
    "mean_successful_engines": 0.75,
    "latency_p50_ms": 2.38,
    "latency_p95_ms": 4984.81,
    "latency_max_ms": 11060.05,
    "sample_outputs": [
      {
        "vignette": "v1_acs",
        "successful_engines": [],
        "top_organized_candidate": null,
        "cross_engine_overlap": 0
      },
      {
        "vignette": "v4_marfan_rare",
        "successful_engines": [
          "association_research_only_cohort_4",
          "phenopacket_conditional_phenotype_v5c"
        ],
        "top_organized_candidate": "classic homocystinuria",
        "cross_engine_overlap": 0
      },
      {
        "vignette": "v5_ed_triage",
        "successful_engines": [
          "phenopacket_conditional_phenotype_v5c"
        ],
        "top_organized_candidate": "OMIM:256500",
        "cross_engine_overlap": 0
      }
    ]
  },
  "MULTI_ENGINE_RESEARCH": {
    "license_profile": "research_only",
    "vignettes_run": 12,
    "mean_successful_engines": 2.25,
    "latency_p50_ms": 121.9,
    "latency_p95_ms": 136.79,
    "latency_max_ms": 142.18,
    "sample_outputs": [
      {
        "vignette": "v1_acs",
        "successful_engines": [
          "ddxplus_bayesian_eig_v3",
          "knowledge_graph_v5",
          "phenopacket_conditional_phenotype_v5c"
        ],
        "top_organized_candidate": "Pulmonary neoplasm",
        "cross_engine_overlap": 0
      },
      {
        "vignette": "v4_marfan_rare",
        "successful_engines": [
          "association_research_only_cohort_4",
          "knowledge_graph_v5",
          "phenopacket_conditional_phenotype_v5c"
        ],
        "top_organized_candidate": "classic homocystinuria",
        "cross_engine_overlap": 0
      },
      {
        "vignette": "v5_ed_triage",
        "successful_engines": [
          "knowledge_graph_v5",
          "phenopacket_conditional_phenotype_v5c"
        ],
        "top_organized_candidate": "OMIM:256500",
        "cross_engine_overlap": 0
      }
    ]
  }
}
