"""DDXPlus Authoritative Crosswalk Loader & Parent-Child Dependency Graph (Sections 7, 12, 23)."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

import pandas as pd

import os as _os_root
ROOT = Path(_os_root.environ.get("SYMPAKIN_ROOT", Path(__file__).resolve().parents[3])).resolve()


@lru_cache(maxsize=1)
def load_ddxplus_crosswalk_lookup() -> dict[str, Any]:
    cw_p = ROOT / "artifacts" / "probabilistic_v5_0_c" / "bridges" / "ddxplus_223_evidence_crosswalk.parquet"
    val_p = ROOT / "artifacts" / "probabilistic_v5_0_c" / "bridges" / "ddxplus_value_token_mappings.parquet"
    cw_df = pd.read_parquet(cw_p)
    val_df = pd.read_parquet(val_p)

    by_eid: dict[str, dict[str, Any]] = {}
    by_csid: dict[str, list[dict[str, Any]]] = {}
    parent_to_children: dict[str, list[str]] = {}
    child_to_parent: dict[str, str] = {}

    for rec in cw_df.to_dict("records"):
        for arr_k in ("canonical_symptom_ids", "canonical_concept_ids", "possible_values"):
            raw_v = rec.get(arr_k)
            if raw_v is None or (isinstance(raw_v, float) and pd.isna(raw_v)):
                rec[arr_k] = []
            else:
                rec[arr_k] = [x for x in list(raw_v)]
        eid = str(rec["ddxplus_evidence_id"])
        by_eid[eid] = rec
        par = rec.get("parent_evidence")
        if par is not None and pd.notna(par):
            pstr = str(par)
            child_to_parent[eid] = pstr
            parent_to_children.setdefault(pstr, []).append(eid)
        csids = rec["canonical_symptom_ids"]
        for cs in csids:
            by_csid.setdefault(str(cs), []).append(rec)

    tokens = set(val_df["token"].astype(str).tolist())
    return {
        "by_eid": by_eid,
        "by_csid": by_csid,
        "parent_to_children": parent_to_children,
        "child_to_parent": child_to_parent,
        "valid_tokens": tokens,
    }


def check_parent_dependency(evidence_id: str, active_present_eids: set[str], explicit_absent_eids: set[str]) -> tuple[bool, str | None]:
    """Verify parent evidence satisfaction before projecting child qualifiers."""
    lk = load_ddxplus_crosswalk_lookup()
    par = lk["child_to_parent"].get(evidence_id)
    if not par:
        return True, None
    if par in explicit_absent_eids:
        return False, f"PARENT_EXPLICITLY_ABSENT:{par}"
    if par not in active_present_eids:
        return False, f"PARENT_NOT_CONFIRMED_PRESENT:{par}"
    return True, None


def find_dependent_child_ids(parent_evidence_id: str) -> list[str]:
    lk = load_ddxplus_crosswalk_lookup()
    return list(lk["parent_to_children"].get(parent_evidence_id, []))
