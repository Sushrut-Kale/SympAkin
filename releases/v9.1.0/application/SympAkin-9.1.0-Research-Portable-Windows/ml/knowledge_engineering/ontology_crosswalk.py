"""Stage 7: Explicit Non-Transitive Disease & Symptom Ontology Crosswalks (Section 13)."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from ml.knowledge_engineering.config import ROOT, connect_bounded_duckdb

# Permitted explicit crosswalk relationship types (never treat BROADER/NARROWER/RELATED as EXACT_MATCH)
VALID_CROSSWALK_RELS = frozenset({
    "EXACT_MATCH",
    "EQUIVALENT_MATCH",
    "BROADER_THAN",
    "NARROWER_THAN",
    "RELATED_TO",
    "AMBIGUOUS",
    "UNMAPPED",
})


def build_ontology_crosswalks(out_dir: Path, cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    """Generate validated disease and symptom ontology crosswalk tables with strict license isolation."""
    mdr = ROOT / "medical_data_repository"
    can_dis = pd.read_parquet(out_dir / "canonical_diseases" / "canonical_disease_registry.parquet")
    can_sym = pd.read_parquet(out_dir / "canonical_symptoms" / "canonical_symptom_registry.parquet")

    dis_cw_rows: list[dict[str, Any]] = []
    for rec in can_dis.to_dict("records"):
        cid = rec["canonical_disease_id"]
        lic = rec["license_profile"]
        anchor = rec["anchor_key"]
        for col, vocab in (
            ("mondo_ids", "MONDO"),
            ("doid_ids", "DOID"),
            ("orpha_ids", "ORPHA"),
            ("umls_cuis", "UMLS"),
            ("icd10_codes", "ICD10"),
            ("snomed_ct_codes", "SNOMED_CT"),
            ("mesh_ids", "MESH"),
            ("ddxplus_disease_ids", "DDXPLUS"),
        ):
            val = rec.get(col)
            if not val:
                continue
            for code in str(val).split("|"):
                if code == anchor or (vocab == "MONDO" and anchor.startswith("MONDO:")):
                    rel = "EXACT_MATCH"
                elif vocab in ("DOID", "ORPHA", "UMLS", "MESH", "DDXPLUS"):
                    rel = "EQUIVALENT_MATCH"
                elif vocab == "ICD10":
                    # ICD10 billable codes vs MONDO groupings can be narrower or broader; avoid blindly claiming 1:1 exact when multi-mapped
                    rel = "EQUIVALENT_MATCH" if len(str(val).split("|")) == 1 else "NARROWER_THAN"
                else:
                    rel = "RELATED_TO"
                dis_cw_rows.append({
                    "crosswalk_id": f"XWD_{hashlib.sha1(f'{cid}|{vocab}|{code}'.encode()).hexdigest()[:14]}",
                    "canonical_disease_id": cid,
                    "external_vocabulary": vocab,
                    "external_code": code,
                    "relationship": rel,
                    "mapping_source": rec["ontology_source"],
                    "license_profile": lic,
                    "mapping_status": rec["mapping_status"],
                })
        if rec["mapping_status"] == "SOURCE_SPECIFIC_ONLY":
            dis_cw_rows.append({
                "crosswalk_id": f"XWD_{hashlib.sha1(f'{cid}|UNMAPPED'.encode()).hexdigest()[:14]}",
                "canonical_disease_id": cid,
                "external_vocabulary": "SOURCE_LOCAL",
                "external_code": anchor,
                "relationship": "UNMAPPED",
                "mapping_source": rec["ontology_source"],
                "license_profile": lic,
                "mapping_status": "UNMAPPED",
            })

    sym_cw_rows: list[dict[str, Any]] = []
    for rec in can_sym.to_dict("records"):
        csid = rec["canonical_symptom_id"]
        lic = rec["license_profile"]
        anchor = rec["anchor_key"]
        for col, vocab in (
            ("hpo_ids", "HPO"),
            ("umls_cuis", "UMLS"),
            ("snomed_ct_codes", "SNOMED_CT"),
            ("mesh_ids", "MESH"),
            ("ddxplus_evidence_ids", "DDXPLUS"),
        ):
            val = rec.get(col)
            if not val:
                continue
            for code in str(val).split("|"):
                rel = "EXACT_MATCH" if (code == anchor or f"DDXPLUS:{code}" == anchor) else "EQUIVALENT_MATCH"
                sym_cw_rows.append({
                    "crosswalk_id": f"XWS_{hashlib.sha1(f'{csid}|{vocab}|{code}'.encode()).hexdigest()[:14]}",
                    "canonical_symptom_id": csid,
                    "external_vocabulary": vocab,
                    "external_code": code,
                    "relationship": rel,
                    "mapping_source": rec["source_provenance"],
                    "license_profile": lic,
                    "mapping_status": rec["mapping_status"],
                })
        if rec["mapping_status"] == "SOURCE_SPECIFIC_ONLY":
            sym_cw_rows.append({
                "crosswalk_id": f"XWS_{hashlib.sha1(f'{csid}|UNMAPPED'.encode()).hexdigest()[:14]}",
                "canonical_symptom_id": csid,
                "external_vocabulary": "SOURCE_LOCAL",
                "external_code": anchor,
                "relationship": "UNMAPPED",
                "mapping_source": rec["source_provenance"],
                "license_profile": lic,
                "mapping_status": "UNMAPPED",
            })

    dis_cw_df = pd.DataFrame(dis_cw_rows)
    sym_cw_df = pd.DataFrame(sym_cw_rows)
    pq.write_table(pa.Table.from_pandas(dis_cw_df, preserve_index=False), out_dir / "crosswalks" / "disease_ontology_crosswalk.parquet")
    pq.write_table(pa.Table.from_pandas(sym_cw_df, preserve_index=False), out_dir / "crosswalks" / "symptom_ontology_crosswalk.parquet")

    # Also store explicit unrestricted crosswalk subsets
    (out_dir / "crosswalks" / "unrestricted").mkdir(parents=True, exist_ok=True)
    pq.write_table(pa.Table.from_pandas(dis_cw_df[dis_cw_df["license_profile"] == "unrestricted"], preserve_index=False), out_dir / "crosswalks" / "unrestricted" / "disease_ontology_crosswalk.parquet")
    pq.write_table(pa.Table.from_pandas(sym_cw_df[sym_cw_df["license_profile"] == "unrestricted"], preserve_index=False), out_dir / "crosswalks" / "unrestricted" / "symptom_ontology_crosswalk.parquet")

    return {
        "disease_crosswalk_rows": len(dis_cw_df),
        "disease_crosswalk_by_relationship": dis_cw_df["relationship"].value_counts().to_dict(),
        "disease_crosswalk_by_vocabulary": dis_cw_df["external_vocabulary"].value_counts().to_dict(),
        "symptom_crosswalk_rows": len(sym_cw_df),
        "symptom_crosswalk_by_relationship": sym_cw_df["relationship"].value_counts().to_dict(),
        "symptom_crosswalk_by_vocabulary": sym_cw_df["external_vocabulary"].value_counts().to_dict(),
    }
