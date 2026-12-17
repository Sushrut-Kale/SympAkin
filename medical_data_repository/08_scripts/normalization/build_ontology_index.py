"""Parse downloaded official ontologies (MONDO, HPO, DOID, SYMP, UBERON, ICD-10-CM, MedGen) into standardized terminology tables and fast lookup index."""

from __future__ import annotations

import csv
import gzip
import json
import re
from pathlib import Path
from typing import Any

import obonet
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from schema_definitions import DISEASES_SCHEMA, MEDICAL_ENTITY_MAPPINGS_SCHEMA, SYMPTOMS_SCHEMA

REPO_ROOT = Path(r"S:\SympAkin\medical_data_repository")
RAW_ONT = REPO_ROOT / "02_raw" / "ontologies"
EXT_DIR = REPO_ROOT / "03_extracted"
STD_DIR = REPO_ROOT / "04_standardized"


def norm_text(s: str) -> str:
    s = s.lower().strip()
    s = re.sub(r"[^a-z0-9\s]", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def parse_obo_synonyms(syn_list: list[str] | None) -> list[str]:
    out = []
    for raw in syn_list or []:
        m = re.match(r'^"([^"]+)"', raw)
        if m:
            out.append(m.group(1))
    return out


def parse_xrefs(xref_list: list[str] | None) -> dict[str, list[str]]:
    res: dict[str, list[str]] = {}
    for x in xref_list or []:
        if ":" in x:
            k, v = x.split(":", 1)
            k = k.strip().upper()
            v = v.strip().split(" ")[0]
            res.setdefault(k, []).append(v)
    return res


def load_obo(path: Path) -> Any:
    return obonet.read_obo(str(path))


def main() -> None:
    (STD_DIR / "medical_terminology").mkdir(parents=True, exist_ok=True)
    (STD_DIR / "anatomy").mkdir(parents=True, exist_ok=True)

    disease_rows: list[dict[str, Any]] = []
    symptom_rows: list[dict[str, Any]] = []
    anatomy_rows: list[dict[str, Any]] = []
    mapping_rows: list[dict[str, Any]] = []

    disease_lookup: dict[str, dict[str, str]] = {}
    symptom_lookup: dict[str, dict[str, str]] = {}
    icd10_lookup: dict[str, str] = {}

    # 1. MONDO (Diseases)
    mondo_obo = RAW_ONT / "mondo" / "direct" / "mondo.obo"
    if mondo_obo.exists():
        print("Parsing MONDO OBO...")
        g = load_obo(mondo_obo)
        for node_id, data in g.nodes(data=True):
            if not str(node_id).startswith("MONDO:"):
                continue
            name = data.get("name")
            if not name:
                continue
            syns = parse_obo_synonyms(data.get("synonym"))
            xrefs = parse_xrefs(data.get("xref"))
            icd10 = next(iter(xrefs.get("ICD10CM", []) or xrefs.get("ICD10", [])), None)
            icd11 = next(iter(xrefs.get("ICD11", [])), None)
            snomed = next(iter(xrefs.get("SCTID", [])), None)
            umls = next(iter(xrefs.get("UMLS", [])), None)
            doid = next(iter(xrefs.get("DOID", [])), None)
            orpha = next(iter(xrefs.get("ORPHANET", []) or xrefs.get("ORPHA", [])), None)

            disease_rows.append(
                {
                    "disease_id": node_id,
                    "canonical_name": name,
                    "original_name": name,
                    "synonyms": " | ".join(syns),
                    "description": str(data.get("def", "")).strip('"'),
                    "disease_category": None,
                    "disease_subcategory": None,
                    "affected_body_system": None,
                    "ICD10_code": icd10,
                    "ICD11_code": icd11,
                    "SNOMED_CT_code": snomed,
                    "UMLS_CUI": umls,
                    "MONDO_id": node_id,
                    "DOID": f"DOID:{doid}" if doid and not doid.startswith("DOID:") else doid,
                    "ORPHA_code": f"ORPHA:{orpha}" if orpha and not orpha.startswith("ORPHA") else orpha,
                    "acute_or_chronic": None,
                    "severity_information": None,
                    "source_dataset_id": "mondo",
                    "source_record_id": node_id,
                    "mapping_confidence": 1.0,
                    "mapping_method": "OFFICIAL_ONTOLOGY_SOURCE",
                    "validation_status": "CLINICIAN_CURATED_KNOWLEDGE",
                }
            )
            entry = {
                "disease_id": node_id,
                "canonical_name": name,
                "MONDO_id": node_id,
                "ICD10_code": icd10 or "",
                "SNOMED_CT_code": snomed or "",
                "UMLS_CUI": umls or "",
                "DOID": f"DOID:{doid}" if doid and not doid.startswith("DOID:") else (doid or ""),
                "ORPHA_code": orpha or "",
            }
            disease_lookup.setdefault(norm_text(name), entry)
            for s in syns:
                disease_lookup.setdefault(norm_text(s), entry)

            for voc, vals in xrefs.items():
                for val in vals[:2]:
                    mapping_rows.append(
                        {
                            "mapping_id": f"MAP-MONDO-{node_id}-{voc}-{val}",
                            "entity_type": "disease",
                            "original_term": name,
                            "normalized_term": name,
                            "source_vocabulary": "MONDO",
                            "source_code": node_id,
                            "target_vocabulary": voc,
                            "target_code": val,
                            "mapping_method": "ONTOLOGY_XREF",
                            "mapping_confidence": 1.0,
                            "mapping_status": "VERIFIED",
                            "source_dataset_id": "mondo",
                            "reviewer_status": "CURATED_ONTOLOGY",
                        }
                    )

    # 2. Disease Ontology (DOID)
    doid_obo = RAW_ONT / "disease_ontology" / "direct" / "doid.obo"
    if doid_obo.exists():
        print("Parsing DOID OBO...")
        g = load_obo(doid_obo)
        for node_id, data in g.nodes(data=True):
            if not str(node_id).startswith("DOID:"):
                continue
            name = data.get("name")
            if not name:
                continue
            syns = parse_obo_synonyms(data.get("synonym"))
            xrefs = parse_xrefs(data.get("xref"))
            entry = {
                "disease_id": node_id,
                "canonical_name": name,
                "MONDO_id": "",
                "ICD10_code": next(iter(xrefs.get("ICD10CM", [])), ""),
                "SNOMED_CT_code": next(iter(xrefs.get("SNOMEDCT_US_2023_03_01", []) or xrefs.get("SCTID", [])), ""),
                "UMLS_CUI": next(iter(xrefs.get("UMLS_CUI", [])), ""),
                "DOID": node_id,
                "ORPHA_code": next(iter(xrefs.get("ORDO", [])), ""),
            }
            disease_lookup.setdefault(norm_text(name), entry)
            for s in syns:
                disease_lookup.setdefault(norm_text(s), entry)

    # 3. HPO (Symptoms / Phenotypes)
    hp_obo = RAW_ONT / "hpo" / "direct" / "hp.obo"
    if hp_obo.exists():
        print("Parsing HPO OBO...")
        g = load_obo(hp_obo)
        for node_id, data in g.nodes(data=True):
            if not str(node_id).startswith("HP:"):
                continue
            name = data.get("name")
            if not name:
                continue
            syns = parse_obo_synonyms(data.get("synonym"))
            xrefs = parse_xrefs(data.get("xref"))
            umls = next(iter(xrefs.get("UMLS", [])), None)
            snomed = next(iter(xrefs.get("SNOMEDCT_US", []) or xrefs.get("SCTID", [])), None)
            mesh = next(iter(xrefs.get("MSH", [])), None)

            symptom_rows.append(
                {
                    "symptom_id": node_id,
                    "canonical_name": name,
                    "original_name": name,
                    "synonyms": " | ".join(syns),
                    "layperson_description": None,
                    "medical_description": str(data.get("def", "")).strip('"'),
                    "symptom_category": "HPO_PHENOTYPE",
                    "body_system": None,
                    "anatomical_location": None,
                    "HPO_id": node_id,
                    "SNOMED_CT_code": snomed,
                    "UMLS_CUI": umls,
                    "MeSH_id": mesh,
                    "severity_scale": None,
                    "duration_type": None,
                    "source_dataset_id": "hpo",
                    "source_record_id": node_id,
                    "mapping_confidence": 1.0,
                    "validation_status": "CLINICIAN_CURATED_KNOWLEDGE",
                }
            )
            entry = {
                "symptom_id": node_id,
                "canonical_name": name,
                "HPO_id": node_id,
                "SNOMED_CT_code": snomed or "",
                "UMLS_CUI": umls or "",
                "MeSH_id": mesh or "",
            }
            symptom_lookup.setdefault(norm_text(name), entry)
            for s in syns:
                symptom_lookup.setdefault(norm_text(s), entry)

    # 4. Symptom Ontology (SYMP)
    symp_obo = RAW_ONT / "symptom_ontology" / "direct" / "symp.obo"
    if symp_obo.exists():
        print("Parsing Symptom Ontology OBO...")
        g = load_obo(symp_obo)
        for node_id, data in g.nodes(data=True):
            if not str(node_id).startswith("SYMP:"):
                continue
            name = data.get("name")
            if not name:
                continue
            syns = parse_obo_synonyms(data.get("synonym"))
            xrefs = parse_xrefs(data.get("xref"))
            umls = next(iter(xrefs.get("UMLS_CUI", []) or xrefs.get("UMLS", [])), None)
            symptom_rows.append(
                {
                    "symptom_id": node_id,
                    "canonical_name": name,
                    "original_name": name,
                    "synonyms": " | ".join(syns),
                    "layperson_description": None,
                    "medical_description": str(data.get("def", "")).strip('"'),
                    "symptom_category": "SYMPTOM_ONTOLOGY",
                    "body_system": None,
                    "anatomical_location": None,
                    "HPO_id": None,
                    "SNOMED_CT_code": None,
                    "UMLS_CUI": umls,
                    "MeSH_id": None,
                    "severity_scale": None,
                    "duration_type": None,
                    "source_dataset_id": "symptom_ontology",
                    "source_record_id": node_id,
                    "mapping_confidence": 1.0,
                    "validation_status": "CLINICIAN_CURATED_KNOWLEDGE",
                }
            )
            entry = {
                "symptom_id": node_id,
                "canonical_name": name,
                "HPO_id": "",
                "SNOMED_CT_code": "",
                "UMLS_CUI": umls or "",
                "MeSH_id": "",
            }
            symptom_lookup.setdefault(norm_text(name), entry)
            for s in syns:
                symptom_lookup.setdefault(norm_text(s), entry)

    # 5. UBERON (Anatomy)
    uberon_obo = RAW_ONT / "uberon" / "direct" / "basic.obo"
    if uberon_obo.exists():
        print("Parsing UBERON OBO...")
        g = load_obo(uberon_obo)
        for node_id, data in g.nodes(data=True):
            if not str(node_id).startswith("UBERON:"):
                continue
            name = data.get("name")
            if not name:
                continue
            anatomy_rows.append(
                {
                    "anatomy_id": node_id,
                    "canonical_name": name,
                    "synonyms": " | ".join(parse_obo_synonyms(data.get("synonym"))),
                    "definition": str(data.get("def", "")).strip('"'),
                    "source_dataset_id": "uberon",
                }
            )

    # 6. ICD-10-CM 2026
    icd_dir = EXT_DIR / "icd10_cm"
    if icd_dir.exists():
        for txt in icd_dir.rglob("*.txt"):
            if "order" in txt.name.lower() or "codes" in txt.name.lower():
                print(f"Parsing ICD-10-CM from {txt.name}...")
                with txt.open("r", encoding="utf-8", errors="replace") as f:
                    for line in f:
                        parts = line.rstrip("\r\n").split(None, 1)
                        if len(parts) == 2:
                            code, desc = parts[0].strip(), parts[1].strip()
                            if len(code) >= 3 and code[0].isalpha():
                                icd10_lookup[code] = desc
                                disease_lookup.setdefault(
                                    norm_text(desc),
                                    {
                                        "disease_id": f"ICD10CM:{code}",
                                        "canonical_name": desc,
                                        "MONDO_id": "",
                                        "ICD10_code": code,
                                        "SNOMED_CT_code": "",
                                        "UMLS_CUI": "",
                                        "DOID": "",
                                        "ORPHA_code": "",
                                    },
                                )

    # Write standardized terminology outputs
    if disease_rows:
        df_d = pd.DataFrame(disease_rows)
        pq.write_table(pa.Table.from_pandas(df_d, schema=DISEASES_SCHEMA, preserve_index=False), STD_DIR / "medical_terminology" / "ontology_diseases.parquet")
    if symptom_rows:
        df_s = pd.DataFrame(symptom_rows)
        pq.write_table(pa.Table.from_pandas(df_s, schema=SYMPTOMS_SCHEMA, preserve_index=False), STD_DIR / "medical_terminology" / "ontology_symptoms.parquet")
    if anatomy_rows:
        df_a = pd.DataFrame(anatomy_rows)
        df_a.to_parquet(STD_DIR / "anatomy" / "anatomy_uberon.parquet", index=False)
    if mapping_rows:
        df_m = pd.DataFrame(mapping_rows)
        pq.write_table(pa.Table.from_pandas(df_m, schema=MEDICAL_ENTITY_MAPPINGS_SCHEMA, preserve_index=False), STD_DIR / "medical_terminology" / "ontology_xref_mappings.parquet")

    index_payload = {
        "disease_by_norm_name": disease_lookup,
        "symptom_by_norm_name": symptom_lookup,
        "icd10_descriptions": icd10_lookup,
    }
    (STD_DIR / "medical_terminology" / "terminology_lookup.json").write_text(
        json.dumps(index_payload), encoding="utf-8"
    )
    print(
        f"Terminology index built: {len(disease_rows)} MONDO diseases, {len(symptom_rows)} HPO+SYMP symptoms, "
        f"{len(anatomy_rows)} UBERON anatomy terms, {len(icd10_lookup)} ICD-10-CM codes, "
        f"{len(disease_lookup)} disease lookup keys, {len(symptom_lookup)} symptom lookup keys."
    )


if __name__ == "__main__":
    main()
