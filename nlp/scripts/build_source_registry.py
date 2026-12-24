"""Stage 3: Audit all 147 registered medical sources and produce NLP_SOURCE_REGISTRY.csv."""

from __future__ import annotations

import csv
import json
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(r"S:\SympAkin")
REG_PATH = ROOT / "medical_data_repository" / "01_registry" / "master_dataset_registry.csv"
INT_DIR = ROOT / "medical_data_repository" / "05_integrated"
DOC_V40A = ROOT / "documentation" / "v4_0_a"
OUT_CSV = ROOT / "nlp" / "data" / "manifests" / "NLP_SOURCE_REGISTRY.csv"
OUT_STATS = ROOT / "nlp" / "data" / "quality_reports" / "source_registry_summary.json"

GOLD_NER_IDS = {"medmentions", "ncbi_disease"}
GOLD_TERM_CONCEPT_IDS = {"cadec"}
QUARANTINED_IDS = {
    "healthcaremagic_100k", "genmedgpt", "agbonnet_augmented_clinical_notes",
    "meddialog_en", "primock57", "meddialog_cn", "chatdoctor", "medpi_dataset",
    "dxy", "postzeun_patient_doctor", "icliniq_10k", "notechat", "omi_health_soap",
    "abhishekgodara_symptoms_to_diseases", "mz_4", "mz_10", "dhivyeshrk_disease_symptom",
    "kaushil268_disease_prediction", "sibamsamanta07_disease_symptom", "bangla_disease_symptom",
    "symptom2disease", "sympscan", "disease_symptom_description_dataset",
    "gretelai_symptom_to_diagnosis", "sajjadhadi_disease_diagnosis",
    "muzhi",
}

DIALOGUE_GOLD_OR_PERMITTED = {
    "mts_dialog", "aci_bench", "fareez_osce",
    "imcs_21", "meditod", "remedi", "meddg", "mddial", "sully_open_clinical",
}
TERMINOLOGY_IDS = {
    "hpo", "hpo_phenotype_hpoa", "symptom_ontology", "mondo", "disease_ontology",
    "uberon", "chv", "mesh", "icd10", "icd10_cm", "medgen", "ordo", "orphadata_phenotypes",
    "medlineplus_genetics", "medlineplus_topics", "primekg", "hetionet", "ctd",
}
QUESTION_BANK_SOURCES = {"ddxplus", "pro_ctcae", "mts_dialog", "aci_bench", "fareez_osce", "meddg", "imcs_21", "mddial", "meditod", "scin"}
QA_EXAM_ONLY_IDS = {"medqa", "medmcqa", "medxpertqa", "pubmedqa", "medcasereasoning", "medreason", "mediq", "medquad", "liveqa_medical"}
LOCKED_EVAL_PROVENANCE = {"ddxplus"}  # train_fit/terminology allowed only for mapping; test/validate LOCKED


def classify_row(r: dict[str, str]) -> dict[str, Any]:
    did = r["dataset_id"]
    dl_status = r["download_status"]
    acc = r["access_type"]
    lic = r["license"]
    comm = r["commercial_use_status"]
    res_status = r["research_use_status"]
    data_orig = r["data_origin"]
    cat = r["category"]
    langs = r["languages"] or "UNKNOWN"

    phys_avail = dl_status in ("DOWNLOADED_AND_VERIFIED", "PARTIALLY_DOWNLOADED")

    # Determine training permission conservatively (never assume public = unrestricted)
    if acc in ("CREDENTIALED", "REGISTRATION_REQUIRED", "LICENSE_REQUIRED") or dl_status in (
        "CREDENTIALING_REQUIRED", "AUTHENTICATION_REQUIRED", "LICENSE_ACCEPTANCE_REQUIRED"
    ):
        train_perm = "RESTRICTED_ACCESS_DENIED"
        suitability = ["RESTRICTED"]
        ann_avail = "NOT_ACCESSIBLE"
        ann_qual = "UNKNOWN"
        ann_orig = "NOT_APPLICABLE"
        nlp_tasks = ["NONE_ACCESS_BLOCKED"]
    elif not phys_avail:
        train_perm = "UNAVAILABLE_NOT_DOWNLOADED"
        suitability = ["UNSUITABLE"]
        ann_avail = "NONE"
        ann_qual = "NONE"
        ann_orig = "NONE"
        nlp_tasks = ["NONE_NO_LOCAL_DATA"]
    elif did in QUARANTINED_IDS:
        train_perm = "QUARANTINED_EXCLUDED_FROM_TRAINING"
        suitability = ["QUARANTINED"]
        ann_avail = "RAW_OR_UNVERIFIED"
        ann_qual = "UNVERIFIED_LICENSE_OR_SCRAPE"
        ann_orig = "UNVERIFIED_WEB_OR_LLM"
        nlp_tasks = ["QUARANTINED_INSPECTION_ONLY"]
    elif did in GOLD_NER_IDS:
        train_perm = "PERMITTED_RESEARCH_TRAINING"
        suitability = ["GOLD_SUPERVISED", "HUMAN_ANNOTATED"]
        ann_avail = "CHARACTER_SPAN_NER_AND_CONCEPT_IDS"
        ann_qual = "GOLD_EXPERT_HUMAN_ANNOTATED"
        ann_orig = "HUMAN_EXPERT_ANNOTATED"
        nlp_tasks = ["NER", "ENTITY_LINKING"]
    elif did in GOLD_TERM_CONCEPT_IDS:
        train_perm = "PERMITTED_RESEARCH_TRAINING"
        suitability = ["HUMAN_ANNOTATED", "TERMINOLOGY_ONLY"]
        ann_avail = "COLLOQUIAL_SPANS_MEDDRA_SNOMED_WITHOUT_SOURCE_PROSE"
        ann_qual = "GOLD_HUMAN_ANNOTATED_MENTIONS_MISSING_ASKAPATIENT_TEXT"
        ann_orig = "HUMAN_EXPERT_ANNOTATED"
        nlp_tasks = ["ENTITY_LINKING", "SEMANTIC_MATCHING", "TERMINOLOGY"]
    elif did in TERMINOLOGY_IDS or cat == "Category E: Knowledge Graphs & Ontologies":
        train_perm = "PERMITTED_RESEARCH_OR_UNRESTRICTED" if "NON_COMMERCIAL" not in lic.upper() and "RESEARCH" not in res_status else "PERMITTED_RESEARCH_ONLY"
        suitability = ["TERMINOLOGY_ONLY"]
        ann_avail = "CONCEPT_IDS_SYNONYMS_DEFINITIONS"
        ann_qual = "CURATED_BIOMEDICAL_ONTOLOGY"
        ann_orig = "EXPERT_ONTOLOGY_CURATION"
        nlp_tasks = ["TERMINOLOGY", "ENTITY_LINKING", "SEMANTIC_MATCHING"]
    elif did in DIALOGUE_GOLD_OR_PERMITTED:
        # Note Chinese sets imcs_21/meddg/remedi preserved non-English; mts_dialog/aci_bench/fareez_osce EN unrestricted
        is_ro = did in {"imcs_21", "meditod", "remedi", "meddg", "mddial", "sully_open_clinical"}
        train_perm = "PERMITTED_RESEARCH_ONLY" if is_ro else "PERMITTED_UNRESTRICTED"
        suitability = ["WEAKLY_SUPERVISED", "UNLABELED_CLINICAL_TEXT", "QUESTION_TEMPLATE_SOURCE"]
        ann_avail = "TURN_SPEAKER_ROLES_CLINICAL_SUMMARIES"
        ann_qual = "STRUCTURED_DIALOGUES_REQUIRING_LOCAL_WEAK_SUPERVISION"
        ann_orig = "SPEAKER_ROLE_AND_LOCAL_WEAK_SUPERVISION"
        nlp_tasks = ["DIALOGUE", "WEAK_NER", "NEGATION_CONTEXT", "QUESTION_UNDERSTANDING"]
    elif did in QA_EXAM_ONLY_IDS:
        train_perm = "PERMITTED_EVALUATION_OR_AUXILIARY_QA_ONLY"
        suitability = ["EVALUATION_ONLY"]
        ann_avail = "MEDICAL_EXAM_OR_CONSUMER_QA_NOT_PATIENT_NER"
        ann_qual = "NOT_DIRECT_PATIENT_SYMPTOM_NER"
        ann_orig = "EXAM_OR_QA_BENCHMARK"
        nlp_tasks = ["EXCLUDED_FROM_DIRECT_SYMPTOM_NER"]
    elif did == "ddxplus":
        train_perm = "PERMITTED_TERM_AND_QUESTION_MAPPING_ONLY_TEST_VAL_LOCKED"
        suitability = ["SYNTHETIC_TRAINING", "QUESTION_TEMPLATE_SOURCE"]
        ann_avail = "223_STRUCTURED_EVIDENCES_QUESTIONS_49_PATHOLOGIES"
        ann_qual = "SYNTHETIC_PROBABILISTIC_BENCHMARK"
        ann_orig = "STRUCTURED_SYNTHETIC_SCHEMA"
        nlp_tasks = ["QUESTION_UNDERSTANDING", "ENTITY_LINKING", "SEMANTIC_MATCHING"]
    elif cat in ("Category H: Epidemiology", "Category G: Adverse Events & Medication", "Category I: Triage") or did in {"nhamcs", "ctcae_v5", "pro_ctcae", "semigran_45", "synapse_csympdata", "openfda_drug_labels", "sider", "pmc_patients", "phenopacket_store", "scin", "synthea"}:
        if did in {"pro_ctcae", "ctcae_v5", "semigran_45", "nhamcs", "synapse_csympdata", "scin"}:
            train_perm = "PERMITTED_RESEARCH_ONLY" if did == "scin" else "PERMITTED_UNRESTRICTED"
            suitability = ["QUESTION_TEMPLATE_SOURCE" if did in {"pro_ctcae", "scin"} else "TERMINOLOGY_ONLY"]
            if did in {"pmc_patients", "phenopacket_store"}:
                suitability = ["UNLABELED_CLINICAL_TEXT", "DISTANTLY_SUPERVISED"]
            ann_avail = "CLINICAL_LABELS_SEVERITY_OR_TRIAGE"
            ann_qual = "CURATED_OR_STRUCTURED"
            ann_orig = "CURATED_RESOURCE"
            nlp_tasks = ["SAFETY_SCREENING", "CLINICAL_ATTRIBUTES", "QUESTION_UNDERSTANDING"]
        else:
            train_perm = "PERMITTED_AUXILIARY_CONTEXT"
            suitability = ["UNLABELED_CLINICAL_TEXT" if "pmc" in did or "mtsamples" in did else "TERMINOLOGY_ONLY"]
            ann_avail = "AUXILIARY_METADATA_OR_PROSE"
            ann_qual = "NON_SPAN_CLINICAL_OR_EPIDEMIOLOGIC"
            ann_orig = "SOURCE_METADATA"
            nlp_tasks = ["DOMAIN_CORPUS" if "pmc" in did or "mtsamples" in did else "NOT_PRIMARY_NLP"]
    else:
        train_perm = "NOT_SUITABLE_OR_NON_TEXT"
        suitability = ["UNSUITABLE"]
        ann_avail = "NONE"
        ann_qual = "TABULAR_OR_NON_NLP"
        ann_orig = "NONE"
        nlp_tasks = ["NONE"]

    return {
        "dataset_id": did,
        "canonical_name": r["canonical_dataset_name"],
        "source": r["official_repository"] or r["institution"],
        "version": r["dataset_version"],
        "physical_availability": "YES" if phys_avail else f"NO ({dl_status})",
        "language": langs,
        "license": lic,
        "commercial_use_status": comm,
        "research_use_status": res_status,
        "redistribution_status": r["redistribution_status"],
        "training_permission": train_perm,
        "annotation_availability": ann_avail,
        "annotation_quality": ann_qual,
        "annotation_origin": ann_orig,
        "clinical_data_origin": data_orig,
        "text_type": r["category"],
        "record_count": r["number_of_records"],
        "has_patient_or_conv_ids": "YES" if (r["number_of_patients"] not in ("NULL", "NOT_REPORTED", "0", "") or r["number_of_conversations"] not in ("NULL", "NOT_REPORTED", "0", "")) else "NO",
        "potential_nlp_tasks": ";".join(nlp_tasks),
        "suitability": ";".join(suitability),
        "limitations": r["limitations"],
    }


def main() -> None:
    OUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    OUT_STATS.parent.mkdir(parents=True, exist_ok=True)

    with REG_PATH.open("r", encoding="utf-8") as f:
        reg_rows = list(csv.DictReader(f))

    classified = [classify_row(r) for r in reg_rows]
    cols = list(classified[0].keys())
    with OUT_CSV.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(classified)

    suit_c = Counter()
    perm_c = Counter()
    for row in classified:
        for s in row["suitability"].split(";"):
            suit_c[s] += 1
        perm_c[row["training_permission"]] += 1

    summary = {
        "total_sources_inspected": len(classified),
        "physically_available_count": sum(1 for r in classified if r["physical_availability"] == "YES"),
        "nlp_compatible_sources_count": sum(1 for r in classified if not any(x in r["suitability"] for x in ("RESTRICTED", "UNSUITABLE", "QUARANTINED"))),
        "accepted_for_nlp_training_count": sum(1 for r in classified if r["training_permission"].startswith("PERMITTED")),
        "restricted_or_quarantined_or_rejected_count": sum(1 for r in classified if not r["training_permission"].startswith("PERMITTED")),
        "suitability_counts": dict(suit_c),
        "training_permission_counts": dict(perm_c),
    }
    OUT_STATS.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
