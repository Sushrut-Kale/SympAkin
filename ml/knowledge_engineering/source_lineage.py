"""Source Lineage & Shared Upstream Provenance Grouping (Section 27)."""

from __future__ import annotations

from typing import Any

# Prevents counting repackaged or derived downstream copies (e.g., HOOM + Orphadata + HPO + ORDO + Monarch)
# as independent clinical corroboration.
UPSTREAM_LINEAGE_MAP: dict[str, dict[str, str]] = {
    "ddxplus": {"lineage_group": "LIN_DDXPLUS_SYMCAT_SYNTH", "origin_family": "DDXPLUS_SYNTHETIC_SIMULATOR"},
    "open_xddx": {"lineage_group": "LIN_DDXPLUS_SYMCAT_SYNTH", "origin_family": "DERIVED_FROM_DDXPLUS"},
    "symcat": {"lineage_group": "LIN_SYMCAT_LEGACY", "origin_family": "SYMCAT_KNOWLEDGE_BASE"},
    "nlice": {"lineage_group": "LIN_SYMCAT_LEGACY", "origin_family": "DERIVED_SYMCAT_NLICE"},
    "orphadata_phenotypes": {"lineage_group": "LIN_ORPHANET_HPO_RARE_DISEASE", "origin_family": "ORPHANET_CURATED"},
    "hoom": {"lineage_group": "LIN_ORPHANET_HPO_RARE_DISEASE", "origin_family": "ORPHANET_HOOM_ANNOTATION"},
    "ordo": {"lineage_group": "LIN_ORPHANET_HPO_RARE_DISEASE", "origin_family": "ORPHANET_ONTOLOGY"},
    "hpo": {"lineage_group": "LIN_ORPHANET_HPO_RARE_DISEASE", "origin_family": "HPO_ONTOLOGY"},
    "hpo_phenotype_hpoa": {"lineage_group": "LIN_ORPHANET_HPO_RARE_DISEASE", "origin_family": "HPO_CURATED_ANNOTATIONS"},
    "phenopacket_store": {"lineage_group": "LIN_GA4GH_PHENOPACKET_CLINICAL", "origin_family": "GA4GH_CURATED_CASE_REPORTS"},
    "monarch_initiative": {"lineage_group": "LIN_MONARCH_BIOLINK_AGG", "origin_family": "BIOMEDICAL_KG_AGGREGATOR"},
    "primekg": {"lineage_group": "LIN_PRIMEKG_AGG", "origin_family": "BIOMEDICAL_KG_AGGREGATOR"},
    "hetionet": {"lineage_group": "LIN_HETIONET_AGG", "origin_family": "BIOMEDICAL_KG_AGGREGATOR"},
    "mondo": {"lineage_group": "LIN_MONDO_ONTOLOGY", "origin_family": "MONARCH_DISEASE_ONTOLOGY"},
    "disease_ontology": {"lineage_group": "LIN_DOID_ONTOLOGY", "origin_family": "DISEASE_ONTOLOGY"},
    "symptom_ontology": {"lineage_group": "LIN_SYMP_ONTOLOGY", "origin_family": "SYMPTOM_ONTOLOGY"},
    "mesh": {"lineage_group": "LIN_NLM_MESH", "origin_family": "NLM_MESH_VOCABULARY"},
    "icd10": {"lineage_group": "LIN_WHO_ICD10", "origin_family": "WHO_ICD10_TERMINOLOGY"},
    "ctd": {"lineage_group": "LIN_CTD_KB", "origin_family": "COMPARATIVE_TOXICOGENOMICS_DB"},
    "bodhi_s": {"lineage_group": "LIN_BODHI_CLINICAL", "origin_family": "BODHI_CLINICIAN_CONSENSUS"},
    "bodhi_m": {"lineage_group": "LIN_BODHI_CLINICAL", "origin_family": "BODHI_CLINICIAN_CONSENSUS"},
    "hsdn": {"lineage_group": "LIN_HSDN_LITERATURE", "origin_family": "PUBMED_MEDLINE_COOCCURRENCE"},
    "medlineplus_genetics": {"lineage_group": "LIN_NLM_MEDLINEPLUS", "origin_family": "NLM_MEDLINEPLUS"},
    "medlineplus_topics": {"lineage_group": "LIN_NLM_MEDLINEPLUS", "origin_family": "NLM_MEDLINEPLUS"},
    "ncbi_disease": {"lineage_group": "LIN_NCBI_CORPUS", "origin_family": "NCBI_LITERATURE_CORPUS"},
    "nhamcs": {"lineage_group": "LIN_CDC_NCHS_NHAMCS", "origin_family": "US_CDC_ED_SURVEY"},
    "namcs": {"lineage_group": "LIN_CDC_NCHS_NAMCS", "origin_family": "US_CDC_AMBULATORY_SURVEY"},
    "nhanes": {"lineage_group": "LIN_CDC_NCHS_NHANES", "origin_family": "US_CDC_HEALTH_EXAM_SURVEY"},
    "mimic_iv_ed_demo": {"lineage_group": "LIN_MIT_MIMIC_ED_DEMO", "origin_family": "PHYSIONET_MIMIC_DEMO"},
    "scin": {"lineage_group": "LIN_GOOGLE_SCIN_DERM", "origin_family": "CROWDSOURCED_DERM"},
    "mddial": {"lineage_group": "LIN_MDDIAL_DIALOGUE", "origin_family": "SIMULATED_CLINICAL_DIALOGUE"},
    "agentclinic": {"lineage_group": "LIN_AGENTCLINIC_LLM", "origin_family": "OSCE_LLM_SIMULATION"},
    "semigran_45": {"lineage_group": "LIN_SEMIGRAN_45", "origin_family": "CLINICIAN_AUTHORED_VIGNETTES"},
    "pmc_patients": {"lineage_group": "LIN_PMC_PATIENTS", "origin_family": "PUBMED_CASE_REPORTS"},
    "synapse_csympdata": {"lineage_group": "LIN_SYNAPSE_CSYMPDATA", "origin_family": "CHINA_EHR_TEXT_CASES"},
    "ctcae_v5": {"lineage_group": "LIN_NCI_CTCAE", "origin_family": "NCI_TERMINOLOGY"},
    "pro_ctcae": {"lineage_group": "LIN_NCI_PRO_CTCAE", "origin_family": "NCI_PRO_INSTRUMENT"},
    "columbia_dskb": {"lineage_group": "LIN_COLUMBIA_DSKB", "origin_family": "NLP_EHR_ASSOCIATION_OLD"},
    "dhivyeshrk_disease_symptom": {"lineage_group": "LIN_KAGGLE_DSD_CLUSTER", "origin_family": "REPACKAGED_KAGGLE_MATRIX"},
    "kaushil268_disease_prediction": {"lineage_group": "LIN_KAGGLE_DSD_CLUSTER", "origin_family": "REPACKAGED_KAGGLE_MATRIX"},
    "itachi9604_disease_symptom": {"lineage_group": "LIN_KAGGLE_DSD_CLUSTER", "origin_family": "REPACKAGED_KAGGLE_MATRIX"},
    "sibamsamanta07_disease_symptom": {"lineage_group": "LIN_KAGGLE_DSD_CLUSTER", "origin_family": "REPACKAGED_KAGGLE_MATRIX"},
    "sympscan": {"lineage_group": "LIN_SYMP_SYNTH_MISC", "origin_family": "SYNTHETIC_DISEASE_SYMPTOM"},
    "abhishekgodara_symptoms_to_diseases": {"lineage_group": "LIN_ABHISHEK_SYNTH", "origin_family": "SYNTHETIC_DISEASE_SYMPTOM"},
    "dxy": {"lineage_group": "LIN_CHINESE_ONLINE_CONSULT_DXY", "origin_family": "CHINESE_ONLINE_TELEMEDICINE"},
    "mz_4": {"lineage_group": "LIN_CHINESE_ONLINE_CONSULT_MUZHI", "origin_family": "CHINESE_ONLINE_TELEMEDICINE"},
    "mz_10": {"lineage_group": "LIN_CHINESE_ONLINE_CONSULT_MUZHI", "origin_family": "CHINESE_ONLINE_TELEMEDICINE"},
    "bangla_disease_symptom": {"lineage_group": "LIN_BANGLA_DISEASE_SYMPTOM", "origin_family": "REGIONAL_CLINICAL_RECORDS"},
    "mtsamples": {"lineage_group": "LIN_MTSAMPLES_TRANSCRIPTS", "origin_family": "CLINICAL_TRANSCRIPTIONS"},
    "uci_heart_disease": {"lineage_group": "LIN_UCI_CLINICAL", "origin_family": "UCI_ML_CLINICAL"},
    "uci_z_alizadeh_sani": {"lineage_group": "LIN_UCI_CLINICAL", "origin_family": "UCI_ML_CLINICAL"},
    "uci_dermatology": {"lineage_group": "LIN_UCI_CLINICAL", "origin_family": "UCI_ML_CLINICAL"},
    "who_gho": {"lineage_group": "LIN_WHO_GHO", "origin_family": "WHO_GLOBAL_OBSERVATORY"},
    "faers": {"lineage_group": "LIN_FDA_ADVERSE_EVENTS", "origin_family": "PHARMACOVIGILANCE_ADVERSE_EVENTS"},
    "openfda_drug_labels": {"lineage_group": "LIN_FDA_DRUG_LABELS", "origin_family": "PHARMACOVIGILANCE_DRUG_LABELS"},
    "sider": {"lineage_group": "LIN_SIDER_ADR", "origin_family": "PHARMACOVIGILANCE_SIDER"},
    "cadec": {"lineage_group": "LIN_CADEC_ADE", "origin_family": "PHARMACOVIGILANCE_FORUM_ADE"},
}


def get_lineage_info(source_dataset_id: str) -> dict[str, str]:
    """Return upstream lineage group and origin family for independent corroboration checks."""
    key = str(source_dataset_id or "").strip().lower()
    if key in UPSTREAM_LINEAGE_MAP:
        return UPSTREAM_LINEAGE_MAP[key]
    return {"lineage_group": f"LIN_{key.upper()}", "origin_family": "INDEPENDENT_SOURCE"}


def build_source_lineage_rows(observed_sources: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Construct machine-readable source lineage registry rows."""
    rows: list[dict[str, Any]] = []
    for src in observed_sources:
        sid = src["source_dataset_id"]
        lin = get_lineage_info(sid)
        rows.append({
            "source_dataset_id": sid,
            "lineage_group": lin["lineage_group"],
            "origin_family": lin["origin_family"],
            "license_profile": src.get("license_profile", "unverified_quarantine"),
            "data_origin": src.get("data_origin", "UNKNOWN"),
            "is_derived_or_repackaged": lin["lineage_group"] in ("LIN_KAGGLE_DSD_CLUSTER", "LIN_MONARCH_BIOLINK_AGG", "LIN_PRIMEKG_AGG", "LIN_HETIONET_AGG") or "DERIVED" in lin["origin_family"],
        })
    return rows
