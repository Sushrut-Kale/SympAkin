"""True Upstream Lineage Grouping & Anti-Amplification Deduplicator (Sections 5.6, 23, 49)."""

from __future__ import annotations

from collections import defaultdict
from typing import Any

# Prevents KG aggregators (Monarch, PrimeKG, Hetionet) from counting HPO/Orphanet annotations
# as independent clinical corroboration! (Fixes V5.0-A Discrepancy #6.)
TRUE_UPSTREAM_FAMILY: dict[str, str] = {
    "orphadata_phenotypes": "UPSTREAM_ORPHANET_HPO_CURATED",
    "hoom": "UPSTREAM_ORPHANET_HPO_CURATED",
    "hpo_phenotype_hpoa": "UPSTREAM_ORPHANET_HPO_CURATED",
    "monarch_initiative": "UPSTREAM_ORPHANET_HPO_KG_DERIVED",
    "primekg": "UPSTREAM_ORPHANET_HPO_KG_DERIVED",
    "hetionet": "UPSTREAM_ORPHANET_HPO_KG_DERIVED",
    "ddxplus": "UPSTREAM_DDXPLUS_SYNTHETIC",
    "bodhi_s": "UPSTREAM_BODHI_CONSENSUS",
    "bodhi_m": "UPSTREAM_BODHI_CONSENSUS",
    "hsdn": "UPSTREAM_HSDN_LITERATURE",
    "bangla_disease_symptom": "UPSTREAM_BANGLA_CLINICAL",
}

# For independent corroboration counting, Monarch/PrimeKG/Hetionet phenotype edges Collapse onto
# the same rare-disease HPO/Orphanet upstream cluster!
CORROBORATION_INDEPENDENT_FAMILY: dict[str, str] = {
    "orphadata_phenotypes": "FAM_ORPHANET_HPO",
    "hoom": "FAM_ORPHANET_HPO",
    "hpo_phenotype_hpoa": "FAM_ORPHANET_HPO",
    "monarch_initiative": "FAM_ORPHANET_HPO",
    "primekg": "FAM_ORPHANET_HPO",
    "hetionet": "FAM_ORPHANET_HPO",
    "ddxplus": "FAM_DDXPLUS",
    "bodhi_s": "FAM_BODHI",
    "bodhi_m": "FAM_BODHI",
    "hsdn": "FAM_HSDN_LIT",
    "bangla_disease_symptom": "FAM_BANGLA",
}


def get_independent_upstream_family(source_dataset_id: str) -> str:
    s = str(source_dataset_id or "").strip().lower()
    return CORROBORATION_INDEPENDENT_FAMILY.get(s, f"FAM_{s.upper()}")


def deduplicate_edges_by_lineage(edges: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Collapse mirrored/duplicate/shared-lineage records per (disease, symptom, polarity, family) so score amplification is 0."""
    # Group by (disease_id, symptom_id, polarity, independent_family)
    grouped: dict[tuple[str, str, str, str], list[dict[str, Any]]] = defaultdict(list)
    for e in edges:
        did = str(e["canonical_disease_id"])
        sid = str(e["canonical_symptom_id"])
        pol = str(e["evidence_polarity"])
        fam = get_independent_upstream_family(e["source_dataset_id"])
        grouped[(did, sid, pol, fam)].append(e)

    deduped: list[dict[str, Any]] = []
    # Deterministic priority inside a shared upstream family (curated direct > empirical > KG aggregator)
    src_prio = {
        "ddxplus": 0,
        "hpo_phenotype_hpoa": 1,
        "orphadata_phenotypes": 2,
        "hoom": 3,
        "bodhi_s": 4,
        "hsdn": 5,
        "bangla_disease_symptom": 6,
        "monarch_initiative": 7,
        "primekg": 8,
        "hetionet": 9,
    }
    for (did, sid, pol, fam), grp in sorted(grouped.items()):
        grp_sorted = sorted(grp, key=lambda x: (src_prio.get(str(x["source_dataset_id"]).lower(), 99), str(x["relationship_id"])))
        rep = dict(grp_sorted[0])
        rep["independent_upstream_family"] = fam
        rep["mirrored_source_count_in_family"] = len({str(x["source_dataset_id"]).lower() for x in grp})
        rep["all_family_sources"] = "|".join(sorted({str(x["source_dataset_id"]).lower() for x in grp}))
        deduped.append(rep)
    return deduped
