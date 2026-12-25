# NLP to Expanded Canonical Evidence Compatibility
```json
{
  "surface_ddxplus_entries_checked": 32,
  "aligned_to_v5_canonical": 32,
  "canonical_to_ddxplus_hpo_mapped": 18,
  "known_v4_1_discrepancy_recommendations": [
    {
      "issue": "nausea and vomiting compound span",
      "v4_1_behavior": "Extracted as 1 unsupported phrase instead of splitting to E_148/HP:0002018 + HP:0002013",
      "v5_0_b_recommendation": "Decompose compound coordinate symptom phrases cautiously only when explicitly linked cleanly; preserve nausea vs vomiting distinction in V5 canonical registry."
    },
    {
      "issue": "sore throat multi-ontology ambiguity",
      "v4_1_behavior": "Matches HP:0033050 / SYMP:0000505 / C0031350 -> clarification before E_181 commit",
      "v5_0_b_recommendation": "Link verified HP:0033050/SYMP:0000505 equivalence cleanly for V5.0-D after ambiguity review."
    },
    {
      "issue": "runny nose ambiguity",
      "v4_1_behavior": "Triggers multi-candidate clarification before E_173 commit",
      "v5_0_b_recommendation": "Bind HP:0031417 -> E_173 cleanly while preserving GERD symptom wording exclusions."
    },
    {
      "issue": "abdominal pain assertion disagreement",
      "v4_1_behavior": "Assertion transformer predicted ABSENT after comma negation clause -> safe clarification",
      "v5_0_b_recommendation": "Retain confirmation-first disagreement clarification; clause-scoped context remains safety gate."
    }
  ],
  "sample_compatibility_matrix": [
    {
      "surface_or_phrase": "abdominal pain",
      "ddxplus_evidence_id": "E_55",
      "ddxplus_value_code": "V_187",
      "v5_canonical_symptom_id": "CANSYM_30b8242e10fb8f",
      "mapping_status": "ALIGNED"
    },
    {
      "surface_or_phrase": "blocked nose",
      "ddxplus_evidence_id": "E_144",
      "ddxplus_value_code": null,
      "v5_canonical_symptom_id": "CANSYM_b80dbd467cd42a",
      "mapping_status": "ALIGNED"
    },
    {
      "surface_or_phrase": "breathe normally",
      "ddxplus_evidence_id": "E_66",
      "ddxplus_value_code": null,
      "v5_canonical_symptom_id": "CANSYM_115abd244f0812",
      "mapping_status": "ALIGNED"
    },
    {
      "surface_or_phrase": "chest pain",
      "ddxplus_evidence_id": "E_55",
      "ddxplus_value_code": "V_101",
      "v5_canonical_symptom_id": "CANSYM_b842ea437ea328",
      "mapping_status": "ALIGNED"
    },
    {
      "surface_or_phrase": "cough",
      "ddxplus_evidence_id": "E_201",
      "ddxplus_value_code": null,
      "v5_canonical_symptom_id": "CANSYM_935e3d51aaa0a4",
      "mapping_status": "ALIGNED"
    },
    {
      "surface_or_phrase": "coughing",
      "ddxplus_evidence_id": "E_201",
      "ddxplus_value_code": null,
      "v5_canonical_symptom_id": "CANSYM_6c7863efb5e17e",
      "mapping_status": "ALIGNED"
    },
    {
      "surface_or_phrase": "diarrhea",
      "ddxplus_evidence_id": "E_78",
      "ddxplus_value_code": null,
      "v5_canonical_symptom_id": "CANSYM_0cc6ec311555f4",
      "mapping_status": "ALIGNED"
    },
    {
      "surface_or_phrase": "difficulty breathing",
      "ddxplus_evidence_id": "E_66",
      "ddxplus_value_code": null,
      "v5_canonical_symptom_id": "CANSYM_115abd244f0812",
      "mapping_status": "ALIGNED"
    },
    {
      "surface_or_phrase": "dizziness",
      "ddxplus_evidence_id": "E_79",
      "ddxplus_value_code": null,
      "v5_canonical_symptom_id": "CANSYM_75795227b3043a",
      "mapping_status": "ALIGNED"
    },
    {
      "surface_or_phrase": "epigastric pain",
      "ddxplus_evidence_id": "E_55",
      "ddxplus_value_code": "V_197",
      "v5_canonical_symptom_id": "CANSYM_de681d629a0269",
      "mapping_status": "ALIGNED"
    },
    {
      "surface_or_phrase": "fatigue",
      "ddxplus_evidence_id": "E_88",
      "ddxplus_value_code": null,
      "v5_canonical_symptom_id": "CANSYM_eea28ec0e1b7c3",
      "mapping_status": "ALIGNED"
    },
    {
      "surface_or_phrase": "fever",
      "ddxplus_evidence_id": "E_91",
      "ddxplus_value_code": null,
      "v5_canonical_symptom_id": "CANSYM_7ea22909168bef",
      "mapping_status": "ALIGNED"
    },
    {
      "surface_or_phrase": "forehead pain",
      "ddxplus_evidence_id": "E_55",
      "ddxplus_value_code": "V_89",
      "v5_canonical_symptom_id": "CANSYM_40f05f1673e49b",
      "mapping_status": "ALIGNED"
    },
    {
      "surface_or_phrase": "headache",
      "ddxplus_evidence_id": "E_53",
      "ddxplus_value_code": null,
      "v5_canonical_symptom_id": "CANSYM_a8ae088048e36f",
      "mapping_status": "ALIGNED"
    },
    {
      "surface_or_phrase": "left shoulder pain",
      "ddxplus_evidence_id": "E_55",
      "ddxplus_value_code": "V_195",
      "v5_canonical_symptom_id": "CANSYM_40f05f1673e49b",
      "mapping_status": "ALIGNED"
    },
    {
      "surface_or_phrase": "nasal congestion",
      "ddxplus_evidence_id": "E_144",
      "ddxplus_value_code": null,
      "v5_canonical_symptom_id": "CANSYM_d45a93850a5814",
      "mapping_status": "ALIGNED"
    },
    {
      "surface_or_phrase": "nausea",
      "ddxplus_evidence_id": "E_148",
      "ddxplus_value_code": null,
      "v5_canonical_symptom_id": "CANSYM_2e2b0813384919",
      "mapping_status": "ALIGNED"
    },
    {
      "surface_or_phrase": "nose is blocked",
      "ddxplus_evidence_id": "E_144",
      "ddxplus_value_code": null,
      "v5_canonical_symptom_id": "CANSYM_b80dbd467cd42a",
      "mapping_status": "ALIGNED"
    },
    {
      "surface_or_phrase": "palpitations",
      "ddxplus_evidence_id": "E_151",
      "ddxplus_value_code": null,
      "v5_canonical_symptom_id": "CANSYM_b2f8e7b4f78655",
      "mapping_status": "ALIGNED"
    },
    {
      "surface_or_phrase": "rash",
      "ddxplus_evidence_id": "E_129",
      "ddxplus_value_code": null,
      "v5_canonical_symptom_id": "CANSYM_887b4cd78d8ece",
      "mapping_status": "ALIGNED"
    }
  ]
}
```
