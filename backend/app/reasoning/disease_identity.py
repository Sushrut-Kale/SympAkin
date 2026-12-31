"""Stage 5: Authoritative Multi-Engine Disease Identity Reconciliation & Comparator Guards (Section 8)."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

import pandas as pd

import os as _os_root
ROOT = Path(_os_root.environ.get("SYMPAKIN_ROOT", Path(__file__).resolve().parents[3])).resolve()

SUSCEPTIBILITY_LOCUS_EXCLUSIONS = frozenset({"CANDIS_a5a6aaa1fa839e"})
OTHER_COMPARATOR_CLASSES = frozenset({"OTHER_ED_DIAGNOSIS", "OTHER_AMB_DIAGNOSIS"})


@lru_cache(maxsize=1)
def _load_identity_maps() -> dict[str, Any]:
    bridge_p = ROOT / "artifacts" / "probabilistic_v5_0_c" / "bridges" / "ddxplus_49_disease_identity_bridge.parquet"
    v5a_dis_p = ROOT / "medical_data_repository" / "12_reasoning_v5_0_a" / "canonical_diseases" / "canonical_disease_registry.parquet"

    ddx_to_canon: dict[str, str] = {}
    ddx_names: dict[str, str] = {}
    if bridge_p.is_file():
        df = pd.read_parquet(bridge_p)
        for r in df.to_dict("records"):
            did = str(r["v3_disease_id"])
            ddx_to_canon[did] = str(r["corrected_canonical_id"])
            ddx_names[did] = str(r["v3_canonical_name"])

    icd_to_canon: dict[str, str] = {}
    canon_names: dict[str, str] = {}
    canon_class: dict[str, str] = {}
    if v5a_dis_p.is_file():
        ddf = pd.read_parquet(
            v5a_dis_p,
            columns=["canonical_disease_id", "preferred_name", "icd10_codes", "disease_concept_class", "is_valid_disease_target"],
        )
        for cid, nm, icds, cls, val in zip(
            ddf["canonical_disease_id"], ddf["preferred_name"], ddf["icd10_codes"], ddf["disease_concept_class"], ddf["is_valid_disease_target"]
        ):
            scid = str(cid)
            canon_names[scid] = str(nm or scid)
            canon_class[scid] = str(cls or "DISTINCT_DISEASE") if val else f"NON_TARGET:{cls}"
            if icds and pd.notna(icds):
                for ic in str(icds).split("|"):
                    icc = ic.strip()
                    if icc and icc not in icd_to_canon:
                        icd_to_canon[icc] = scid

    return {
        "ddx_to_canon": ddx_to_canon,
        "ddx_names": ddx_names,
        "icd_to_canon": icd_to_canon,
        "canon_names": canon_names,
        "canon_class": canon_class,
    }


def resolve_disease_identity(raw_id: str, engine_id: str, display_name: str | None = None) -> dict[str, str]:
    """Map raw engine disease/comparator/phenotype ID to honest canonical identity & semantic disease_type."""
    maps = _load_identity_maps()
    rid = str(raw_id)
    if rid in OTHER_COMPARATOR_CLASSES:
        return {
            "canonical_disease_id": f"COMPARATOR::{rid}",
            "display_name": display_name or rid,
            "disease_type": "OTHER_COMPARATOR_POOL_NOT_INDIVIDUAL_DISEASE",
        }
    if rid in SUSCEPTIBILITY_LOCUS_EXCLUSIONS:
        return {
            "canonical_disease_id": rid,
            "display_name": display_name or "sarcoidosis, susceptibility to, 1",
            "disease_type": "GENETIC_SUSCEPTIBILITY_LOCUS_EXCLUDED",
        }
    if rid.startswith("OMIM:"):
        return {
            "canonical_disease_id": f"RARE_OMIM::{rid}",
            "display_name": display_name or rid,
            "disease_type": "CURATED_CASE_SERIES_OMIM_CONCEPT",
        }
    if "ddxplus" in engine_id or rid in maps["ddx_to_canon"]:
        cid = maps["ddx_to_canon"].get(rid, f"DDX_RAW::{rid}")
        dname = display_name or maps["ddx_names"].get(rid) or maps["canon_names"].get(cid, rid)
        dtype = maps["canon_class"].get(cid, "CONFIRMED_DISEASE_ENTITY")
        if rid == "MONDO:0008399":
            # Explicitly corrected to CANDIS_6449c372dfbf5d Sarcoidosis (not susceptibility locus!)
            cid = "CANDIS_6449c372dfbf5d"
            dname = "Sarcoidosis"
            dtype = "CONFIRMED_DISEASE_ENTITY"
        elif rid == "MONDO:0008259":
            dtype = "SPONTANEOUS_PNEUMOTHORAX_CLINICAL_ENTITY"
        return {"canonical_disease_id": cid, "display_name": dname, "disease_type": dtype}
    if "nhamcs" in engine_id or "namcs" in engine_id:
        short = rid.replace("ICD10CM:", "ICD10:")
        cid = maps["icd_to_canon"].get(rid) or maps["icd_to_canon"].get(short) or f"BILLING_ICD::{rid}"
        return {
            "canonical_disease_id": cid,
            "display_name": display_name or maps["canon_names"].get(cid, rid),
            "disease_type": "BILLING_DIAGNOSIS_ICD10_UNCONFIRMED",
        }
    if rid in maps["canon_names"]:
        return {
            "canonical_disease_id": rid,
            "display_name": display_name or maps["canon_names"][rid],
            "disease_type": maps["canon_class"].get(rid, "DISTINCT_DISEASE"),
        }
    return {"canonical_disease_id": rid, "display_name": display_name or rid, "disease_type": "UNRESOLVED_CONCEPT"}
