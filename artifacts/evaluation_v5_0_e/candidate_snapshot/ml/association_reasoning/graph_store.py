"""Bounded Medical Knowledge Graph Traversal & Hierarchy Safety Guard (Sections 32 & 33)."""

from __future__ import annotations

from collections import deque
from typing import Any

from ml.association_reasoning.candidate_index import CohortBundle


def bounded_traverse_disease_neighborhood(
    bundle: CohortBundle,
    seed_disease_id: str,
    max_depth: int = 2,
    max_nodes: int = 200,
) -> dict[str, Any]:
    """Traverse disease-symptom-category neighborhood cleanly within strict depth/node bounds without inferring unverified links."""
    max_d = min(max(1, int(max_depth)), 2)
    max_n = min(max(5, int(max_nodes)), 200)
    if seed_disease_id not in bundle.disease_to_idx:
        return {"seed": seed_disease_id, "found": False, "nodes": [], "edges": [], "truncated": False}

    visited_dis: set[str] = {seed_disease_id}
    visited_sym: set[str] = set()
    out_nodes: list[dict[str, Any]] = [{
        "node_id": seed_disease_id,
        "node_type": "DISEASE",
        "label": bundle.disease_meta[seed_disease_id]["disease_name"],
        "depth": 0,
    }]
    out_edges: list[dict[str, Any]] = []
    q: deque[tuple[str, int]] = deque([(seed_disease_id, 0)])
    truncated = False

    while q and len(out_nodes) < max_n:
        cur_d, depth = q.popleft()
        if depth >= max_d:
            continue
        for e in bundle.dis_to_edges.get(cur_d, [])[:40]:
            sid = str(e["canonical_symptom_id"])
            out_edges.append({
                "source": cur_d,
                "target": sid,
                "relationship_type": e["relationship_type"],
                "polarity": e["evidence_polarity"],
                "origin": e["evidence_origin"],
                "source_dataset": e["source_dataset_id"],
                "license_profile": e["license_profile"],
            })
            if sid not in visited_sym and len(out_nodes) < max_n:
                visited_sym.add(sid)
                smeta = bundle.symptom_meta.get(sid, {})
                out_nodes.append({"node_id": sid, "node_type": smeta.get("evidence_type", "SYMPTOM"), "label": smeta.get("preferred_name", sid), "depth": depth + 1})
            if depth + 1 < max_d and len(out_nodes) < max_n:
                for rel_e in bundle.sym_to_edges.get(sid, [])[:5]:
                    nd = str(rel_e["canonical_disease_id"])
                    if nd not in visited_dis and len(out_nodes) < max_n:
                        visited_dis.add(nd)
                        out_nodes.append({
                            "node_id": nd,
                            "node_type": "RELATED_DISEASE_VIA_SHARED_SYMPTOM_ONLY",
                            "label": bundle.disease_meta[nd]["disease_name"],
                            "depth": depth + 2,
                        })
        if len(out_nodes) >= max_n:
            truncated = True
            break

    return {
        "seed": seed_disease_id,
        "found": True,
        "depth_limit": max_d,
        "node_limit": max_n,
        "truncated": truncated,
        "nodes": out_nodes,
        "edges": out_edges,
        "semantic_warning": "Shared-symptom traversal does NOT imply causal hierarchy equivalence or disease likelihood.",
    }
