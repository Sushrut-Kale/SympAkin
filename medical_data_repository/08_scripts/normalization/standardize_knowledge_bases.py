"""Standardize disease-symptom KBs, ontologies, adverse events, and epidemiological resources into 04_standardized/."""

from __future__ import annotations

import ast
import bz2
import csv
import gzip
import json
import sys
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from typing import Any

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

sys.path.insert(0, str(Path(__file__).resolve().parent))
from schema_definitions import (  # noqa: E402
    DISEASE_PREVALENCE_SCHEMA,
    DISEASE_SYMPTOM_RELATIONS_SCHEMA,
    DISEASES_SCHEMA,
    MEDICAL_ENTITY_MAPPINGS_SCHEMA,
    RECORD_PROVENANCE_SCHEMA,
    RISK_FACTORS_SCHEMA,
    SYMPTOMS_SCHEMA,
    TRIAGE_EVIDENCE_SCHEMA,
)
from utils import EntityMapper, clean_text, hash_record, make_id, utc_now  # noqa: E402

REPO_ROOT = Path(r"S:\SympAkin\medical_data_repository")
RAW_DIR = REPO_ROOT / "02_raw"
EXT_DIR = REPO_ROOT / "03_extracted"
STD_DIR = REPO_ROOT / "04_standardized"
REG_PATH = REPO_ROOT / "01_registry" / "master_dataset_registry.csv"


class KBBuilder:
    def __init__(self, mapper: EntityMapper, lic_by_id: dict[str, str], origin_by_id: dict[str, str]) -> None:
        self.mapper = mapper
        self.lic_by_id = lic_by_id
        self.origin_by_id = origin_by_id
        self.ts = utc_now()

        self.diseases: list[dict[str, Any]] = []
        self.symptoms: list[dict[str, Any]] = []
        self.relations: list[dict[str, Any]] = []
        self.risk_factors: list[dict[str, Any]] = []
        self.triage: list[dict[str, Any]] = []
        self.prevalence: list[dict[str, Any]] = []
        self.mappings: list[dict[str, Any]] = []
        self.provenance: list[dict[str, Any]] = []

        self._seen_diseases: set[str] = set()
        self._seen_symptoms: set[str] = set()

    def add_prov(self, cid: str, table: str, did: str, sfile: str, srid: str, row_num: int, rec: Any, flags: str = "OK") -> None:
        self.provenance.append(
            {
                "canonical_record_id": cid,
                "canonical_table": table,
                "source_dataset_id": did,
                "source_version": "LATEST_ACQUIRED",
                "source_file": sfile,
                "source_record_id": str(srid),
                "source_row_number": int(row_num),
                "transformation_id": "standardize_knowledge_bases_v1",
                "transformation_timestamp": self.ts,
                "original_record_hash": hash_record(rec),
                "license_id": self.lic_by_id.get(did, "UNKNOWN"),
                "data_origin": self.origin_by_id.get(did, "UNKNOWN"),
                "quality_flags": flags,
            }
        )

    def add_disease(
        self,
        did: str,
        name: str,
        srid: str,
        *,
        icd10: str | None = None,
        snomed: str | None = None,
        mondo: str | None = None,
        doid: str | None = None,
        orpha: str | None = None,
        synonyms: str | None = None,
        desc: str | None = None,
        cat: str | None = None,
        val_status: str = "UNVERIFIED",
        row_num: int = 0,
        sfile: str = "",
    ) -> str:
        cname = clean_text(name)
        if not cname:
            return ""
        mapped, conf, method = self.mapper.map_disease(cname, icd10=icd10)
        if mapped:
            ent_id = mapped["disease_id"]
            canon = mapped["canonical_name"]
            mondo = mondo or mapped.get("MONDO_id") or None
            doid = doid or mapped.get("DOID") or None
            icd10 = icd10 or mapped.get("ICD10_code") or None
            snomed = snomed or mapped.get("SNOMED_CT_code") or None
            orpha = orpha or mapped.get("ORPHA_code") or None
            umls = mapped.get("UMLS_CUI") or None
        else:
            ent_id = make_id("DIS", did, cname)
            canon = cname
            umls = None

        key = f"{did}::{ent_id}::{srid}"
        if key not in self._seen_diseases:
            self._seen_diseases.add(key)
            self.diseases.append(
                {
                    "disease_id": ent_id,
                    "canonical_name": canon,
                    "original_name": cname,
                    "synonyms": synonyms,
                    "description": desc,
                    "disease_category": cat,
                    "disease_subcategory": None,
                    "affected_body_system": None,
                    "ICD10_code": icd10,
                    "ICD11_code": None,
                    "SNOMED_CT_code": snomed,
                    "UMLS_CUI": umls,
                    "MONDO_id": mondo,
                    "DOID": doid,
                    "ORPHA_code": orpha,
                    "acute_or_chronic": None,
                    "severity_information": None,
                    "source_dataset_id": did,
                    "source_record_id": str(srid),
                    "mapping_confidence": float(conf),
                    "mapping_method": method,
                    "validation_status": val_status,
                }
            )
            self.mappings.append(
                {
                    "mapping_id": make_id("MAPD", did, cname, ent_id),
                    "entity_type": "disease",
                    "original_term": cname,
                    "normalized_term": canon,
                    "source_vocabulary": did,
                    "source_code": str(srid),
                    "target_vocabulary": "MONDO_DOID_ICD10" if mapped else "UNRESOLVED",
                    "target_code": ent_id if mapped else "UNRESOLVED",
                    "mapping_method": method,
                    "mapping_confidence": float(conf),
                    "mapping_status": "VERIFIED" if mapped else "UNRESOLVED",
                    "source_dataset_id": did,
                    "reviewer_status": "AUTOMATED_STAGED",
                }
            )
            if sfile:
                self.add_prov(key, "diseases", did, sfile, srid, row_num, {"name": cname})
        return ent_id

    def add_symptom(
        self,
        did: str,
        name: str,
        srid: str,
        *,
        hpo: str | None = None,
        snomed: str | None = None,
        mesh: str | None = None,
        synonyms: str | None = None,
        desc: str | None = None,
        cat: str | None = None,
        sev_scale: str | None = None,
        val_status: str = "UNVERIFIED",
        row_num: int = 0,
        sfile: str = "",
    ) -> str:
        cname = clean_text(name)
        if not cname:
            return ""
        mapped, conf, method = self.mapper.map_symptom(cname)
        if hpo and str(hpo).startswith("HP:"):
            ent_id = str(hpo)
            canon = mapped["canonical_name"] if mapped else cname
            conf = 1.0
            method = "EXISTING_HPO_ID"
        elif mapped:
            ent_id = mapped["symptom_id"]
            canon = mapped["canonical_name"]
            hpo = hpo or mapped.get("HPO_id") or None
            snomed = snomed or mapped.get("SNOMED_CT_code") or None
            mesh = mesh or mapped.get("MeSH_id") or None
            umls = mapped.get("UMLS_CUI") or None
        else:
            ent_id = make_id("SYM", did, cname)
            canon = cname
            umls = None

        if hpo and mapped:
            umls = mapped.get("UMLS_CUI") or None
        elif hpo:
            umls = None

        key = f"{did}::{ent_id}::{srid}"
        if key not in self._seen_symptoms:
            self._seen_symptoms.add(key)
            self.symptoms.append(
                {
                    "symptom_id": ent_id,
                    "canonical_name": canon,
                    "original_name": cname,
                    "synonyms": synonyms,
                    "layperson_description": None,
                    "medical_description": desc,
                    "symptom_category": cat,
                    "body_system": None,
                    "anatomical_location": None,
                    "HPO_id": hpo,
                    "SNOMED_CT_code": snomed,
                    "UMLS_CUI": umls,
                    "MeSH_id": mesh,
                    "severity_scale": sev_scale,
                    "duration_type": None,
                    "source_dataset_id": did,
                    "source_record_id": str(srid),
                    "mapping_confidence": float(conf),
                    "validation_status": val_status,
                }
            )
            self.mappings.append(
                {
                    "mapping_id": make_id("MAPS", did, cname, ent_id),
                    "entity_type": "symptom",
                    "original_term": cname,
                    "normalized_term": canon,
                    "source_vocabulary": did,
                    "source_code": str(srid),
                    "target_vocabulary": "HPO_SYMP" if (mapped or (hpo and str(hpo).startswith("HP:"))) else "UNRESOLVED",
                    "target_code": ent_id if (mapped or (hpo and str(hpo).startswith("HP:"))) else "UNRESOLVED",
                    "mapping_method": method,
                    "mapping_confidence": float(conf),
                    "mapping_status": "VERIFIED" if (mapped or (hpo and str(hpo).startswith("HP:"))) else "UNRESOLVED",
                    "source_dataset_id": did,
                    "reviewer_status": "AUTOMATED_STAGED",
                }
            )
            if sfile:
                self.add_prov(key, "symptoms", did, sfile, srid, row_num, {"name": cname})
        return ent_id

    def add_relation(
        self,
        did: str,
        disease_id: str,
        symptom_id: str,
        rel_type: str,
        presence_status: str,
        srid: str,
        *,
        p_s_given_d: float | None = None,
        p_d_given_s: float | None = None,
        orig_prob: float | None = None,
        prob_type: str = "NONE",
        freq_cat: str | None = None,
        freq_lo: float | None = None,
        freq_hi: float | None = None,
        num: float | None = None,
        den: float | None = None,
        ev_type: str = "UNKNOWN",
        val_status: str = "UNVERIFIED",
        calc_method: str = "REPORTED_IN_SOURCE",
        prov_ref: str | None = None,
        row_num: int = 0,
        sfile: str = "",
    ) -> None:
        if not disease_id or not symptom_id:
            return
        rid = make_id("REL", did, disease_id, symptom_id, rel_type, presence_status, srid)
        self.relations.append(
            {
                "relation_id": rid,
                "disease_id": disease_id,
                "symptom_id": symptom_id,
                "relationship_type": rel_type,
                "symptom_presence_status": presence_status,
                "probability_symptom_given_disease": p_s_given_d,
                "probability_disease_given_symptom": p_d_given_s,
                "original_probability": orig_prob,
                "probability_type": prob_type,
                "frequency_category": freq_cat,
                "frequency_lower_bound": freq_lo,
                "frequency_upper_bound": freq_hi,
                "likelihood_ratio_positive": None,
                "likelihood_ratio_negative": None,
                "numerator": num,
                "denominator": den,
                "sample_size": None,
                "confidence_interval_lower": None,
                "confidence_interval_upper": None,
                "age_group": None,
                "sex": None,
                "geographic_region": None,
                "population_definition": None,
                "symptom_severity": None,
                "symptom_duration": None,
                "symptom_onset": None,
                "source_dataset_id": did,
                "source_record_id": str(srid),
                "evidence_type": ev_type,
                "medical_validation_status": val_status,
                "calculation_method": calc_method,
                "provenance_reference": prov_ref,
            }
        )
        if sfile and len(self.provenance) < 250_000:
            self.add_prov(rid, "disease_symptom_relations", did, sfile, srid, row_num, {"d": disease_id, "s": symptom_id})


def process_ddxplus_kb(b: KBBuilder) -> None:
    p_cond = RAW_DIR / "adaptive_questioning/ddxplus/figshare/release_conditions.json"
    p_evid = RAW_DIR / "adaptive_questioning/ddxplus/figshare/release_evidences.json"
    if not p_cond.exists() or not p_evid.exists():
        return
    conds = json.loads(p_cond.read_text(encoding="utf-8"))
    evids = json.loads(p_evid.read_text(encoding="utf-8"))

    ev_id_map: dict[str, str] = {}
    for eid, obj in evids.items():
        q = obj.get("question_en") or eid
        sym_id = b.add_symptom(
            "ddxplus",
            q,
            eid,
            cat="ANTECEDENT" if obj.get("is_antecedent") else "SYMPTOM",
            val_status="SYNTHETIC_PROBABILISTIC",
            sfile="release_evidences.json",
        )
        ev_id_map[eid] = sym_id

    for idx, (cname, obj) in enumerate(conds.items()):
        dname = obj.get("cond-name-eng") or cname
        icd10 = obj.get("icd10-id")
        dis_id = b.add_disease(
            "ddxplus",
            dname,
            cname,
            icd10=icd10,
            synonyms=obj.get("cond-name-fr"),
            cat=f"DDXPLUS_SEVERITY_{obj.get('severity', '')}",
            val_status="SYNTHETIC_PROBABILISTIC",
            row_num=idx,
            sfile="release_conditions.json",
        )
        b.triage.append(
            {
                "triage_id": make_id("TRI", "ddxplus", cname),
                "disease_id": dis_id,
                "symptom_id": None,
                "evidence_combination": None,
                "original_triage_label": str(obj.get("severity")),
                "standardized_triage_label": f"DDXPLUS_SEVERITY_{obj.get('severity')}",
                "source_guideline": "DDXPlus Synthetic KB",
                "source_version": "release_2022",
                "population_scope": "Synthetic respiratory/general pathologies",
                "clinical_context": "Severity integer 1..5 in DDXPlus",
                "medical_validation_status": "SYNTHETIC_PROBABILISTIC",
                "source_dataset_id": "ddxplus",
                "source_record_id": cname,
            }
        )
        for s_key in obj.get("symptoms", {}):
            sym_id = ev_id_map.get(s_key) or b.add_symptom(
                "ddxplus",
                s_key.replace("_", " "),
                s_key,
                cat="DDXPLUS_INTERNAL_SYMPTOM_KEY",
                val_status="SYNTHETIC_PROBABILISTIC",
            )
            b.add_relation(
                "ddxplus",
                dis_id,
                sym_id,
                "SYMPTOM_OF",
                "PRESENT",
                f"{cname}::{s_key}",
                ev_type="SYNTHETIC_PROBABILISTIC",
                val_status="GENERATED_FROM_PROPRIETARY_KB_NOT_CLINICAL",
                row_num=idx,
                sfile="release_conditions.json",
            )
        for a_key in obj.get("antecedents", {}):
            sym_id = ev_id_map.get(a_key) or b.add_symptom(
                "ddxplus",
                a_key.replace("_", " "),
                a_key,
                cat="DDXPLUS_INTERNAL_ANTECEDENT_KEY",
                val_status="SYNTHETIC_PROBABILISTIC",
            )
            b.add_relation(
                "ddxplus",
                dis_id,
                sym_id,
                "ANTECEDENT_OF",
                "PRESENT",
                f"{cname}::{a_key}",
                ev_type="SYNTHETIC_PROBABILISTIC",
                val_status="GENERATED_FROM_PROPRIETARY_KB_NOT_CLINICAL",
                row_num=idx,
                sfile="release_conditions.json",
            )


def process_bodhi(b: KBBuilder) -> None:
    csv_dir = RAW_DIR / "disease_symptom/bodhi_s/github_repo/bodhi-s/csv"
    if not csv_dir.exists():
        return
    cond_df = pd.read_csv(csv_dir / "nodes_condition.csv")
    sym_df = pd.read_csv(csv_dir / "nodes_symptom.csv")
    edge_df = pd.read_csv(csv_dir / "edges_present_in.csv")

    cond_map: dict[str, str] = {}
    for idx, r in cond_df.iterrows():
        snomed = str(r["snomed_id"]) if pd.notna(r["snomed_id"]) else None
        did_ent = b.add_disease(
            "bodhi_s",
            str(r["name"]),
            str(r["snomed_id"]),
            snomed=snomed,
            cat=clean_text(r.get("type_condition")),
            val_status="PUBLISHER_CLAIMS_CLINICIAN_VALIDATED",
            row_num=int(idx),
            sfile="nodes_condition.csv",
        )
        cond_map[str(r["snomed_id"])] = did_ent
        if pd.notna(r.get("triage_level")):
            b.triage.append(
                {
                    "triage_id": make_id("TRI", "bodhi_s", str(r["snomed_id"])),
                    "disease_id": did_ent,
                    "symptom_id": None,
                    "evidence_combination": None,
                    "original_triage_label": str(r["triage_level"]),
                    "standardized_triage_label": str(r["triage_level"]).upper(),
                    "source_guideline": "BODHI-S (Eka Care)",
                    "source_version": "1.0",
                    "population_scope": "India primary/secondary care consensus",
                    "clinical_context": str(r.get("concept_type") or ""),
                    "medical_validation_status": "CLINICIAN_CURATED_KNOWLEDGE",
                    "source_dataset_id": "bodhi_s",
                    "source_record_id": str(r["snomed_id"]),
                }
            )

    sym_map: dict[str, str] = {}
    for idx, r in sym_df.iterrows():
        snomed = str(int(r["snomed_id"])) if pd.notna(r["snomed_id"]) else (str(int(r["root_snomed_id"])) if pd.notna(r.get("root_snomed_id")) else None)
        sym_ent = b.add_symptom(
            "bodhi_s",
            str(r["name"]),
            str(r["uuid"]),
            snomed=snomed,
            cat=clean_text(r.get("root_snomed_name")),
            val_status="PUBLISHER_CLAIMS_CLINICIAN_VALIDATED",
            row_num=int(idx),
            sfile="nodes_symptom.csv",
        )
        sym_map[str(r["uuid"])] = sym_ent

    for idx, r in edge_df.iterrows():
        c_id = cond_map.get(str(r["condition_snomed_id"]))
        s_id = sym_map.get(str(r["symptom_uuid"]))
        if c_id and s_id:
            freq_cat = clean_text(r.get("likelihood_symptom_given_condition"))
            b.add_relation(
                "bodhi_s",
                c_id,
                s_id,
                "PRESENT_IN",
                "PRESENT",
                f"{r['symptom_uuid']}::{r['condition_snomed_id']}",
                prob_type="CONSENSUS_LIKELIHOOD_CATEGORY",
                freq_cat=freq_cat,
                ev_type="CLINICIAN_CURATED_KNOWLEDGE",
                val_status="PUBLISHER_CLAIMS_CLINICIAN_VALIDATED",
                prov_ref="https://github.com/eka-care/BODHI",
                row_num=int(idx),
                sfile="edges_present_in.csv",
            )


def process_hpoa(b: KBBuilder) -> None:
    hp = RAW_DIR / "ontologies/hpo_phenotype_hpoa/direct/phenotype.hpoa"
    if not hp.exists():
        return
    df = pd.read_csv(hp, sep="\t", comment="#", low_memory=False)
    for idx, r in df.iterrows():
        dname = clean_text(r.get("disease_name"))
        hpo_id = clean_text(r.get("hpo_id"))
        db_id = clean_text(r.get("database_id"))
        if not dname or not hpo_id:
            continue
        orpha = db_id if (db_id and db_id.startswith("ORPHA:")) else None
        dis_id = b.add_disease(
            "hpo_phenotype_hpoa",
            dname,
            db_id or dname,
            orpha=orpha,
            val_status="CLINICIAN_CURATED_KNOWLEDGE",
            row_num=int(idx),
            sfile="phenotype.hpoa",
        )
        sym_id = b.add_symptom(
            "hpo_phenotype_hpoa",
            hpo_id,
            hpo_id,
            hpo=hpo_id,
            val_status="CLINICIAN_CURATED_KNOWLEDGE",
        )
        qual = clean_text(r.get("qualifier"))
        pres = "ABSENT" if qual == "NOT" else "PRESENT"
        freq_raw = clean_text(r.get("frequency"))
        num, den, p_val = None, None, None
        freq_cat = freq_raw
        if freq_raw and "/" in freq_raw:
            parts = freq_raw.split("/")
            if len(parts) == 2 and parts[0].isdigit() and parts[1].isdigit() and int(parts[1]) > 0:
                num = float(parts[0])
                den = float(parts[1])
                p_val = round(num / den, 6)
        b.add_relation(
            "hpo_phenotype_hpoa",
            dis_id,
            sym_id,
            "EXCLUDES_PHENOTYPE" if pres == "ABSENT" else "HAS_PHENOTYPE",
            pres,
            f"{db_id}::{hpo_id}::{idx}",
            p_s_given_d=p_val,
            orig_prob=p_val,
            prob_type="EMPIRICAL_CASE_SERIES_RATIO" if p_val is not None else "HPO_FREQUENCY_TERM",
            freq_cat=freq_cat,
            num=num,
            den=den,
            ev_type="CLINICIAN_CURATED_KNOWLEDGE",
            val_status="CLINICIAN_CURATED_KNOWLEDGE",
            prov_ref=clean_text(r.get("reference")),
            row_num=int(idx),
            sfile="phenotype.hpoa",
        )


def process_orphadata(b: KBBuilder) -> None:
    xml_path = RAW_DIR / "ontologies/orphadata_phenotypes/direct/en_product4.xml"
    if not xml_path.exists():
        return
    freq_bounds = {
        "Obligate (100%)": (1.0, 1.0),
        "Very frequent (99-80%)": (0.80, 0.99),
        "Frequent (79-30%)": (0.30, 0.79),
        "Occasional (29-5%)": (0.05, 0.29),
        "Very rare (<4-1%)": (0.01, 0.04),
        "Excluded (0%)": (0.0, 0.0),
    }
    tree = ET.parse(xml_path)
    root = tree.getroot()
    row_i = 0
    for dis_el in root.findall(".//Disorder"):
        orpha_code = clean_text(dis_el.findtext("OrphaCode")) or clean_text(dis_el.attrib.get("id", "").lstrip(":"))
        name = clean_text(dis_el.findtext("Name"))
        if not orpha_code or not name:
            continue
        dis_id = b.add_disease(
            "orphadata_phenotypes",
            name,
            f"ORPHA:{orpha_code}",
            orpha=f"ORPHA:{orpha_code}",
            val_status="CLINICIAN_CURATED_KNOWLEDGE",
            row_num=row_i,
            sfile="en_product4.xml",
        )
        for assoc in dis_el.findall(".//HpoDisorderAssociation") + dis_el.findall(".//HPODisorderAssociation"):
            hpo_id = clean_text(assoc.findtext("./Hpo/HpoId")) or clean_text(assoc.findtext("./HPO/HPOId"))
            hpo_term = clean_text(assoc.findtext("./Hpo/HpoTerm")) or clean_text(assoc.findtext("./HPO/HPOTerm"))
            freq_label = clean_text(assoc.findtext("./HpoFrequency/Name")) or clean_text(assoc.findtext("./HPOFrequency/Name"))
            if not hpo_id:
                continue
            sym_id = b.add_symptom(
                "orphadata_phenotypes",
                hpo_term or hpo_id,
                hpo_id,
                hpo=hpo_id,
                val_status="CLINICIAN_CURATED_KNOWLEDGE",
            )
            lo, hi = freq_bounds.get(freq_label or "", (None, None))
            pres = "ABSENT" if freq_label == "Excluded (0%)" else "PRESENT"
            b.add_relation(
                "orphadata_phenotypes",
                dis_id,
                sym_id,
                "EXCLUDES_PHENOTYPE" if pres == "ABSENT" else "HAS_PHENOTYPE",
                pres,
                f"ORPHA:{orpha_code}::{hpo_id}",
                prob_type="FREQUENCY_BAND",
                freq_cat=freq_label,
                freq_lo=lo,
                freq_hi=hi,
                ev_type="CLINICIAN_CURATED_KNOWLEDGE",
                val_status="CLINICIAN_CURATED_KNOWLEDGE",
                prov_ref="https://sciences.orphadata.com/phenotypes/",
                row_num=row_i,
                sfile="en_product4.xml",
            )
            row_i += 1


def process_symcat(b: KBBuilder) -> None:
    p = RAW_DIR / "adaptive_questioning/symcat/github_repo"
    dis_files = list(p.rglob("symcat-801-diseases.csv"))
    if not dis_files:
        return
    df = pd.read_csv(dis_files[0], low_memory=False)
    for idx, r in df.iterrows():
        dname = clean_text(r.get("selection1_disorder_name")) or clean_text(r.get("selection1_name"))
        sname = clean_text(r.get("selection1_symptoms_name"))
        prob_raw = r.get("selection1_symptoms_probability")
        if not dname or not sname:
            continue
        dis_id = b.add_disease(
            "symcat",
            dname,
            dname,
            synonyms=clean_text(r.get("selection1_synonyms")),
            desc=clean_text(r.get("selection1_description")),
            val_status="DERIVED_KNOWLEDGE_BASE",
            row_num=int(idx),
            sfile="symcat-801-diseases.csv",
        )
        sym_id = b.add_symptom(
            "symcat",
            sname,
            sname,
            val_status="DERIVED_KNOWLEDGE_BASE",
        )
        p_val = None
        if pd.notna(prob_raw):
            s_prob = str(prob_raw).replace("%", "").strip()
            try:
                val = float(s_prob)
                p_val = val / 100.0 if val > 1.0 else val
            except ValueError:
                p_val = None
        b.add_relation(
            "symcat",
            dis_id,
            sym_id,
            "SYMPTOM_PROBABILITY",
            "PRESENT",
            f"{dname}::{sname}::{idx}",
            p_s_given_d=p_val,
            orig_prob=p_val,
            prob_type="P_SYMPTOM_GIVEN_DISEASE",
            ev_type="CLINICIAN_CURATED_KNOWLEDGE",
            val_status="SYMCAT_ESTIMATED_PRIORS",
            row_num=int(idx),
            sfile="symcat-801-diseases.csv",
        )


def process_hsdn(b: KBBuilder) -> None:
    p = RAW_DIR / "disease_symptom/hsdn/github_repo/data/symptoms-DO.tsv"
    if not p.exists():
        hits = list((RAW_DIR / "disease_symptom/hsdn").rglob("symptoms-DO.tsv"))
        if not hits:
            return
        p = hits[0]
    df = pd.read_csv(p, sep="\t", low_memory=False)
    for idx, r in df.iterrows():
        dname = clean_text(r.get("disease_name"))
        sname = clean_text(r.get("symptom_name"))
        if not dname or not sname:
            continue
        dis_id = b.add_disease(
            "hsdn",
            dname,
            clean_text(r.get("disease_id")) or dname,
            doid=clean_text(r.get("doid_code")),
            val_status="LITERATURE_MINED",
            row_num=int(idx),
            sfile="symptoms-DO.tsv",
        )
        sym_id = b.add_symptom(
            "hsdn",
            sname,
            clean_text(r.get("symptom_id")) or sname,
            mesh=clean_text(r.get("symptom_id")),
            val_status="LITERATURE_MINED",
        )
        tfidf = float(r["tfidf_score"]) if pd.notna(r.get("tfidf_score")) else None
        coocc = float(r["cooccurs"]) if pd.notna(r.get("cooccurs")) else None
        b.add_relation(
            "hsdn",
            dis_id,
            sym_id,
            "LITERATURE_COOCCURRENCE",
            "PRESENT",
            f"{idx}",
            orig_prob=tfidf,
            prob_type="LITERATURE_COOCCURRENCE_TFIDF",
            num=coocc,
            ev_type="LITERATURE_MINED",
            val_status="NOT_CLINICAL_PROBABILITY",
            prov_ref="DOI:10.1038/ncomms5212",
            row_num=int(idx),
            sfile="symptoms-DO.tsv",
        )


def process_hetionet(b: KBBuilder) -> None:
    nodes_p = RAW_DIR / "knowledge_graphs/hetionet/direct/hetionet-v1.0-nodes.tsv"
    edges_p = RAW_DIR / "knowledge_graphs/hetionet/direct/hetionet-v1.0-edges.sif.gz"
    if not nodes_p.exists() or not edges_p.exists():
        return
    nodes_df = pd.read_csv(nodes_p, sep="\t")
    node_name = dict(zip(nodes_df["id"], nodes_df["name"]))
    edges_df = pd.read_csv(edges_p, sep="\t", compression="gzip")
    dps = edges_df[edges_df["metaedge"] == "DpS"]
    for idx, r in dps.iterrows():
        src, tgt = str(r["source"]), str(r["target"])
        dname = node_name.get(src, src)
        sname = node_name.get(tgt, tgt)
        doid = src.split("::")[-1] if "DOID:" in src else None
        mesh = tgt.split("::")[-1] if "Symptom::" in tgt else None
        dis_id = b.add_disease("hetionet", dname, src, doid=doid, val_status="DERIVED", row_num=int(idx), sfile="hetionet-v1.0-edges.sif.gz")
        sym_id = b.add_symptom("hetionet", sname, tgt, mesh=mesh, val_status="DERIVED")
        b.add_relation(
            "hetionet",
            dis_id,
            sym_id,
            "PRESENTS_SYMPTOM",
            "PRESENT",
            f"{src}::{tgt}",
            prob_type="GRAPH_EDGE_BINARY",
            ev_type="LITERATURE_MINED",
            val_status="INTEGRATED_FROM_HSDN_LITERATURE",
            row_num=int(idx),
            sfile="hetionet-v1.0-edges.sif.gz",
        )


def process_primekg(b: KBBuilder) -> None:
    kg_p = RAW_DIR / "knowledge_graphs/primekg/dataverse/kg.csv"
    if not kg_p.exists():
        return
    for chunk in pd.read_csv(kg_p, chunksize=250_000, low_memory=False):
        sub = chunk[chunk["display_relation"].isin(["phenotype present", "phenotype absent"])]
        for idx, r in sub.iterrows():
            if r["x_type"] == "disease" and r["y_type"] == "effect/phenotype":
                dx_name, dx_id, sy_name, sy_id_raw = str(r["x_name"]), str(r["x_id"]), str(r["y_name"]), str(r["y_id"])
            elif r["y_type"] == "disease" and r["x_type"] == "effect/phenotype":
                dx_name, dx_id, sy_name, sy_id_raw = str(r["y_name"]), str(r["y_id"]), str(r["x_name"]), str(r["x_id"])
            else:
                continue
            mondo = f"MONDO:{dx_id.zfill(7)}" if dx_id.isdigit() else None
            hpo = f"HP:{sy_id_raw.zfill(7)}" if sy_id_raw.isdigit() else None
            dis_id = b.add_disease("primekg", dx_name, dx_id, mondo=mondo, val_status="DERIVED")
            sym_id = b.add_symptom("primekg", sy_name, sy_id_raw, hpo=hpo, val_status="DERIVED")
            pres = "ABSENT" if r["display_relation"] == "phenotype absent" else "PRESENT"
            b.add_relation(
                "primekg",
                dis_id,
                sym_id,
                "PHENOTYPE_ABSENT" if pres == "ABSENT" else "PHENOTYPE_PRESENT",
                pres,
                f"{dx_id}::{sy_id_raw}::{idx}",
                prob_type="GRAPH_EDGE_BINARY",
                ev_type="DERIVED",
                val_status="PRECISION_MEDICINE_KG_SOURCE_MIXED",
                prov_ref="DOI:10.7910/DVN/IXA7BM",
            )


def process_sider(b: KBBuilder) -> None:
    se_p = RAW_DIR / "adverse_events/sider/github_repo/data/side-effects.tsv"
    if not se_p.exists():
        hits = list((RAW_DIR / "adverse_events/sider").rglob("side-effects.tsv"))
        if not hits:
            return
        se_p = hits[0]
    df = pd.read_csv(se_p, sep="\t", low_memory=False)
    for idx, r in df.iterrows():
        drug = clean_text(r.get("drugbank_name")) or clean_text(r.get("stitch_id"))
        se = clean_text(r.get("side_effect_name"))
        umls = clean_text(r.get("umls_cui_from_meddra"))
        if not drug or not se:
            continue
        b.risk_factors.append(
            {
                "risk_factor_id": make_id("RF", "sider", idx, drug, se),
                "disease_id": umls or se,
                "risk_factor_name": drug,
                "risk_factor_type": "MEDICATION_INDUCED_ADVERSE_EVENT",
                "demographic_group": None,
                "exposure_definition": f"Drug label side effect ({r.get('drugbank_id', '')})",
                "relative_risk": None,
                "odds_ratio": None,
                "confidence_interval": None,
                "population": "FDA/EMA Drug Label Corpus",
                "source_dataset_id": "sider",
                "evidence_quality": "LITERATURE_AND_LABEL_MINED",
                "provenance_reference": "SIDER 4.1",
            }
        )


def process_ctcae(b: KBBuilder) -> None:
    xp = RAW_DIR / "adverse_events/ctcae_v5/direct/ctcae-v5.0.xlsx"
    if not xp.exists():
        return
    df = pd.read_excel(xp)
    for idx, r in df.iterrows():
        term = clean_text(r.get("CTCAE Term/MedDRA LLT v20.1"))
        if not term:
            continue
        b.add_symptom(
            "ctcae_v5",
            term,
            str(r.get("MedDRA v20.1 Code") or idx),
            desc=clean_text(r.get("Definition")),
            cat=clean_text(r.get("MedDRA v20.1 SOC")),
            sev_scale="CTCAE_V5_GRADE_1_TO_5",
            val_status="CLINICIAN_CURATED_KNOWLEDGE",
            row_num=int(idx),
            sfile="ctcae-v5.0.xlsx",
        )


def process_unverified_kaggle_matrices(b: KBBuilder) -> None:
    # 1. itachi9604 / sibamsamanta07 / kaushil268 (41-disease sets) -> distinct provenance, quarantine-tagged
    it_zip = RAW_DIR / "disease_symptom/itachi9604_disease_symptom/kaggle/disease-symptom-description-dataset.zip"
    if it_zip.exists():
        with zipfile.ZipFile(it_zip) as zf:
            df = pd.read_csv(zf.open("dataset.csv"))
            sym_cols = [c for c in df.columns if c.startswith("Symptom_")]
            pairs: set[tuple[str, str]] = set()
            for idx, r in df.iterrows():
                dname = clean_text(r.get("Disease"))
                if not dname:
                    continue
                for c in sym_cols:
                    sname = clean_text(r.get(c))
                    if sname:
                        pairs.add((dname, sname.replace("_", " ")))
            for idx, (dname, sname) in enumerate(sorted(pairs)):
                dis_id = b.add_disease("itachi9604_disease_symptom", dname, dname, val_status="UNVERIFIED_KAGGLE", row_num=idx, sfile="dataset.csv")
                sym_id = b.add_symptom("itachi9604_disease_symptom", sname, sname, val_status="UNVERIFIED_KAGGLE")
                b.add_relation(
                    "itachi9604_disease_symptom",
                    dis_id,
                    sym_id,
                    "UNVERIFIED_SYMPTOM_ASSOCIATION",
                    "PRESENT",
                    f"{dname}::{sname}",
                    prob_type="UNVERIFIED_BINARY_LIST",
                    ev_type="UNKNOWN",
                    val_status="UNVERIFIED_KAGGLE_QUARANTINE",
                    row_num=idx,
                    sfile="dataset.csv",
                )

    # 2. Structured Bangla Disease-Symptom Dataset (Mendeley)
    bn_xp = RAW_DIR / "disease_symptom/bangla_disease_symptom/mendeley/cleaned_dataset_with_english_translation.xlsx"
    if bn_xp.exists():
        df = pd.read_excel(bn_xp)
        dcol = "prognosis" if "prognosis" in df.columns else df.columns[0]
        scols = [c for c in df.columns if c != dcol]
        # Aggregate unique disease-symptom positive pairs with empirical row counts
        grouped = df.groupby(dcol)[scols].agg(["sum", "count"])
        for dname_raw in grouped.index:
            dname = clean_text(dname_raw)
            if not dname:
                continue
            dis_id = b.add_disease("bangla_disease_symptom", dname, dname, val_status="LITERATURE_MINED_UNVERIFIED")
            for scol in scols:
                pos = float(grouped.loc[dname_raw, (scol, "sum")])
                tot = float(grouped.loc[dname_raw, (scol, "count")])
                if pos > 0:
                    sym_id = b.add_symptom("bangla_disease_symptom", str(scol), str(scol), val_status="LITERATURE_MINED_UNVERIFIED")
                    b.add_relation(
                        "bangla_disease_symptom",
                        dis_id,
                        sym_id,
                        "SYMPTOM_PRESENT_IN_RECORD",
                        "PRESENT",
                        f"{dname}::{scol}",
                        orig_prob=round(pos / tot, 4) if tot > 0 else None,
                        prob_type="DATASET_RECORD_FREQUENCY_NOT_POPULATION_PROBABILITY",
                        num=pos,
                        den=tot,
                        ev_type="LITERATURE_MINED",
                        val_status="UNVERIFIED_BANGLA_MENDELEY",
                    )

    # 3. Binary disease-symptom matrices (dhivyeshrk, sympscan, abhishekgodara, columbia_dskb) -> extract disease-symptom vocabulary & positive frequencies (zeroes NOT treated as confirmed absence unless explicit)
    matrix_configs = [
        ("columbia_dskb", RAW_DIR / "disease_symptom/columbia_dskb/kaggle/disease-symptom-knowledge-database-by-columbia-edu.zip", "main_cleaned_fix.csv"),
        ("sympscan", RAW_DIR / "disease_symptom/sympscan/kaggle/sympscan-symptomps-to-disease.zip", "Diseases_and_Symptoms_dataset.csv"),
        ("dhivyeshrk_disease_symptom", RAW_DIR / "disease_symptom/dhivyeshrk_disease_symptom/kaggle/diseases-and-symptoms-dataset.zip", "Final_Augmented_dataset_Diseases_and_Symptoms.csv"),
    ]
    for did, zp, inner in matrix_configs:
        if not zp.exists():
            continue
        with zipfile.ZipFile(zp) as zf:
            if inner not in zf.namelist():
                continue
            df = pd.read_csv(zf.open(inner), nrows=100_000)
            dcol = "diseases" if "diseases" in df.columns else df.columns[-1]
            scols = [c for c in df.columns if c != dcol]
            if dcol not in df.columns:
                continue
            # Convert numeric cleanly
            sub = df[[dcol] + scols].copy()
            for c in scols:
                sub[c] = pd.to_numeric(sub[c], errors="coerce").fillna(0)
            agg = sub.groupby(dcol)[scols].sum()
            counts = sub.groupby(dcol).size()
            for dname_raw, row_vals in agg.iterrows():
                dname = clean_text(dname_raw)
                if not dname:
                    continue
                tot = float(counts.loc[dname_raw])
                dis_id = b.add_disease(did, dname, dname, val_status="UNVERIFIED_QUARANTINE")
                for scol, pos in row_vals.items():
                    if pos > 0:
                        sym_id = b.add_symptom(did, str(scol).replace("_", " "), str(scol), val_status="UNVERIFIED_QUARANTINE")
                        b.add_relation(
                            did,
                            dis_id,
                            sym_id,
                            "UNVERIFIED_MATRIX_ASSOCIATION",
                            "PRESENT",
                            f"{dname}::{scol}",
                            orig_prob=round(float(pos) / tot, 4) if tot > 0 else None,
                            prob_type="SYNTHETIC_OR_KAGGLE_SAMPLE_PROPORTION",
                            num=float(pos),
                            den=tot,
                            ev_type="UNKNOWN",
                            val_status="UNVERIFIED_QUARANTINE",
                        )


def process_who_gho(b: KBBuilder) -> None:
    p = RAW_DIR / "epidemiology/who_gho/direct/Indicator"
    if not p.exists():
        return
    data = json.loads(p.read_text(encoding="utf-8", errors="replace"))
    for idx, item in enumerate(data.get("value", [])):
        code = clean_text(item.get("IndicatorCode"))
        name = clean_text(item.get("IndicatorName"))
        if not code or not name:
            continue
        b.prevalence.append(
            {
                "prevalence_id": make_id("PREV", "who_gho", code),
                "disease_id": code,
                "prevalence_value": None,
                "incidence_value": None,
                "measurement_type": "WHO_GHO_INDICATOR_DEFINITION",
                "denominator": None,
                "population": "WHO Member States",
                "age_group": None,
                "sex": None,
                "country": "Global",
                "region": "Global",
                "season": None,
                "observation_year": None,
                "source_dataset_id": "who_gho",
                "confidence_interval": None,
                "estimation_method": name,
            }
        )


def write_table(rows: list[dict[str, Any]], schema: pa.Schema, out_path: Path) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    if rows:
        df = pd.DataFrame(rows)
        for col in schema.names:
            if col not in df.columns:
                df[col] = None
        df = df[schema.names]
    else:
        df = pd.DataFrame({col: pd.Series(dtype="object") for col in schema.names})
    tbl = pa.Table.from_pandas(df, schema=schema, preserve_index=False)
    pq.write_table(tbl, out_path)


def main() -> None:
    with REG_PATH.open("r", encoding="utf-8") as f:
        reg_rows = list(csv.DictReader(f))
    lic_by_id = {r["dataset_id"]: r["license"] for r in reg_rows}
    origin_by_id = {r["dataset_id"]: r["data_origin"] for r in reg_rows}

    mapper = EntityMapper()
    b = KBBuilder(mapper, lic_by_id, origin_by_id)

    for fn_name, fn in [
        ("DDXPlus KB", process_ddxplus_kb),
        ("BODHI-S", process_bodhi),
        ("HPO phenotype.hpoa", process_hpoa),
        ("Orphadata en_product4", process_orphadata),
        ("SymCAT", process_symcat),
        ("HSDN", process_hsdn),
        ("Hetionet", process_hetionet),
        ("PrimeKG", process_primekg),
        ("SIDER", process_sider),
        ("CTCAE v5", process_ctcae),
        ("Kaggle/Mendeley Matrices", process_unverified_kaggle_matrices),
        ("WHO GHO", process_who_gho),
    ]:
        print(f"Standardizing {fn_name} ...", flush=True)
        fn(b)

    write_table(b.diseases, DISEASES_SCHEMA, STD_DIR / "diseases" / "kb_diseases.parquet")
    write_table(b.symptoms, SYMPTOMS_SCHEMA, STD_DIR / "symptoms" / "kb_symptoms.parquet")
    write_table(b.relations, DISEASE_SYMPTOM_RELATIONS_SCHEMA, STD_DIR / "disease_symptom_relations" / "kb_relations.parquet")
    write_table(b.risk_factors, RISK_FACTORS_SCHEMA, STD_DIR / "risk_factors" / "kb_risk_factors.parquet")
    write_table(b.triage, TRIAGE_EVIDENCE_SCHEMA, STD_DIR / "triage" / "kb_triage.parquet")
    write_table(b.prevalence, DISEASE_PREVALENCE_SCHEMA, STD_DIR / "prevalence" / "kb_prevalence.parquet")
    write_table(b.mappings, MEDICAL_ENTITY_MAPPINGS_SCHEMA, STD_DIR / "medical_terminology" / "kb_entity_mappings.parquet")
    write_table(b.provenance, RECORD_PROVENANCE_SCHEMA, STD_DIR / "record_provenance_kb.parquet")

    print(
        f"KB standardization complete: diseases={len(b.diseases)}, symptoms={len(b.symptoms)}, "
        f"relations={len(b.relations)}, risk_factors={len(b.risk_factors)}, triage={len(b.triage)}, "
        f"prevalence={len(b.prevalence)}, mappings={len(b.mappings)}"
    )


if __name__ == "__main__":
    main()
