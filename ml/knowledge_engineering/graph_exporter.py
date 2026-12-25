"""Stage 16: Normalized Medical Knowledge Graph Export & DuckDB View Layer (Sections 37 & 38)."""

from __future__ import annotations

import hashlib
import time
from pathlib import Path
from typing import Any

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from ml.knowledge_engineering.config import ROOT, connect_bounded_duckdb


def export_knowledge_graph(out_dir: Path, cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    """Export normalized heterogeneous graph_nodes.parquet & graph_edges.parquet + local DuckDB views."""
    t0 = time.perf_counter()
    can_dis = pd.read_parquet(out_dir / "canonical_diseases" / "canonical_disease_registry.parquet")
    can_sym = pd.read_parquet(out_dir / "canonical_symptoms" / "canonical_symptom_registry.parquet")
    rel_df = pd.read_parquet(out_dir / "relationships" / "disease_symptom_relationships.parquet")
    q_df = pd.read_parquet(out_dir / "question_mappings" / "expanded_question_registry.parquet")
    mdr = ROOT / "medical_data_repository"

    # Build normalized node list
    node_rows: list[dict[str, Any]] = []
    # 1. Diseases & clinical concepts
    for r in can_dis.to_dict("records"):
        node_rows.append({
            "node_id": r["canonical_disease_id"],
            "node_type": "DISEASE" if r["is_valid_disease_target"] else "NON_DISEASE_CONCEPT",
            "label": r["preferred_name"],
            "sub_category": r["clinical_category"],
            "external_anchor": r["anchor_key"],
            "license_profile": r["license_profile"],
            "source_provenance": r["source_provenance"],
        })

    # 2. Symptoms / Signs / Risk factors / Labs / History
    sym_type_to_node = {
        "SUBJECTIVE_SYMPTOM": "SYMPTOM",
        "CLINICAL_SIGN": "CLINICAL_SIGN",
        "RISK_FACTOR": "RISK_FACTOR",
        "LAB_OR_MEASUREMENT": "CLINICAL_MEASUREMENT",
        "IMAGING_FINDING": "CLINICAL_SIGN",
        "MEDICATION_EXPOSURE": "MEDICATION",
    }
    for r in can_sym.to_dict("records"):
        node_rows.append({
            "node_id": r["canonical_symptom_id"],
            "node_type": sym_type_to_node.get(str(r["evidence_type"]), "SYMPTOM"),
            "label": r["preferred_name"],
            "sub_category": r["evidence_type"],
            "external_anchor": r["anchor_key"],
            "license_profile": r["license_profile"],
            "source_provenance": r["source_provenance"],
        })

    # 3. Anatomy nodes from UBERON (unrestricted)
    anat_p = (mdr / "05_integrated" / "unrestricted" / "anatomy_uberon.parquet")
    con = connect_bounded_duckdb(cfg)
    anat_df = con.execute(f"SELECT DISTINCT anatomy_id, canonical_name FROM read_parquet('{anat_p.as_posix()}') LIMIT 20000").fetch_df()
    for r in anat_df.to_dict("records"):
        node_rows.append({
            "node_id": f"ANAT:{r['anatomy_id']}",
            "node_type": "ANATOMY",
            "label": str(r.get("canonical_name") or r["anatomy_id"]),
            "sub_category": "UBERON",
            "external_anchor": str(r["anatomy_id"]),
            "license_profile": "unrestricted",
            "source_provenance": "uberon",
        })

    # 4. Question nodes (DDXPlus + mapped patient-facing subset)
    for r in q_df[q_df["canonical_symptom_id"].notna()].to_dict("records"):
        node_rows.append({
            "node_id": f"QNODE:{r['question_id']}",
            "node_type": "QUESTION",
            "label": r["normalized_question"][:160],
            "sub_category": r["question_type"],
            "external_anchor": r["question_id"],
            "license_profile": r["license_profile"],
            "source_provenance": r["source_dataset"],
        })

    # 5. Disease Categories & Evidence Sources
    for cat in sorted(can_dis["clinical_category"].dropna().unique()):
        node_rows.append({
            "node_id": f"CAT:{hashlib.sha1(str(cat).encode()).hexdigest()[:10]}",
            "node_type": "DISEASE_CATEGORY",
            "label": str(cat),
            "sub_category": "CLINICAL_CATEGORY",
            "external_anchor": str(cat),
            "license_profile": "unrestricted",
            "source_provenance": "sympakin_v5_0_a",
        })
    cat_id_map = {str(cat): f"CAT:{hashlib.sha1(str(cat).encode()).hexdigest()[:10]}" for cat in can_dis["clinical_category"].dropna().unique()}

    nodes_df = pd.DataFrame(node_rows).drop_duplicates(subset=["node_id"])

    # Build directed normalized edges
    edge_frames: list[pd.DataFrame] = []
    # Disease -> Symptom/Sign/Finding edges
    ds_edges = rel_df[rel_df["canonical_disease_id"].notna() & rel_df["canonical_symptom_id"].notna()][[
        "relationship_id", "canonical_disease_id", "canonical_symptom_id", "relationship_type",
        "evidence_polarity", "quantitative_estimate", "source_dataset_id", "evidence_origin", "license_profile"
    ]].rename(columns={
        "relationship_id": "edge_id",
        "canonical_disease_id": "source_node_id",
        "canonical_symptom_id": "target_node_id",
        "relationship_type": "edge_type",
    })
    ds_edges["direction"] = "DISEASE_TO_EVIDENCE"
    edge_frames.append(ds_edges)

    # Disease -> Category edges
    dc_rows = [
        {
            "edge_id": f"EDG_DC_{hashlib.sha1(f'{r['canonical_disease_id']}|{r['clinical_category']}'.encode()).hexdigest()[:12]}",
            "source_node_id": r["canonical_disease_id"],
            "target_node_id": cat_id_map[str(r["clinical_category"])],
            "edge_type": "IN_CLINICAL_CATEGORY",
            "evidence_polarity": "PRESENT",
            "quantitative_estimate": None,
            "source_dataset_id": r["ontology_source"],
            "evidence_origin": "ONTOLOGY_RELATIONSHIP",
            "license_profile": r["license_profile"],
            "direction": "DISEASE_TO_CATEGORY",
        }
        for r in can_dis.to_dict("records")
        if r["clinical_category"] in cat_id_map
    ]
    edge_frames.append(pd.DataFrame(dc_rows))

    # Question -> Symptom edges
    qs_rows = [
        {
            "edge_id": f"EDG_QS_{hashlib.sha1(f'{r['question_id']}|{r['canonical_symptom_id']}'.encode()).hexdigest()[:12]}",
            "source_node_id": r["canonical_symptom_id"],
            "target_node_id": f"QNODE:{r['question_id']}",
            "edge_type": "ASKED_BY_QUESTION",
            "evidence_polarity": "PRESENT",
            "quantitative_estimate": None,
            "source_dataset_id": r["source_dataset"],
            "evidence_origin": "TERMINOLOGY_MAPPING",
            "license_profile": r["license_profile"],
            "direction": "EVIDENCE_TO_QUESTION",
        }
        for r in q_df[q_df["canonical_symptom_id"].notna()].to_dict("records")
    ]
    edge_frames.append(pd.DataFrame(qs_rows))

    edges_df = pd.concat(edge_frames, ignore_index=True)

    pq.write_table(pa.Table.from_pandas(nodes_df, preserve_index=False), out_dir / "graph_exports" / "graph_nodes.parquet")
    pq.write_table(pa.Table.from_pandas(edges_df, preserve_index=False), out_dir / "graph_exports" / "graph_edges.parquet")
    (out_dir / "graph_exports" / "unrestricted").mkdir(parents=True, exist_ok=True)
    pq.write_table(pa.Table.from_pandas(nodes_df[nodes_df["license_profile"] == "unrestricted"], preserve_index=False), out_dir / "graph_exports" / "unrestricted" / "graph_nodes.parquet")
    pq.write_table(pa.Table.from_pandas(edges_df[edges_df["license_profile"] == "unrestricted"], preserve_index=False), out_dir / "graph_exports" / "unrestricted" / "graph_edges.parquet")

    # Build local DuckDB database registering read-only SQL views over all V5.0-A Parquet layers
    kg_db_p = out_dir / "graph_exports" / "medical_reasoning_kg_v5_0_a.duckdb"
    if kg_db_p.exists():
        kg_db_p.unlink()
    kg_con = connect_bounded_duckdb(cfg, db_path=kg_db_p)
    views = {
        "v_diseases": out_dir / "canonical_diseases" / "canonical_disease_registry.parquet",
        "v_symptoms": out_dir / "canonical_symptoms" / "canonical_symptom_registry.parquet",
        "v_relationships": out_dir / "relationships" / "disease_symptom_relationships.parquet",
        "v_quantitative_evidence": out_dir / "quantitative_evidence" / "quantitative_medical_evidence.parquet",
        "v_disease_coverage": out_dir / "eligibility" / "disease_coverage_registry.parquet",
        "v_disease_eligibility": out_dir / "eligibility" / "disease_statistical_eligibility.parquet",
        "v_questions": out_dir / "question_mappings" / "expanded_question_registry.parquet",
        "v_graph_nodes": out_dir / "graph_exports" / "graph_nodes.parquet",
        "v_graph_edges": out_dir / "graph_exports" / "graph_edges.parquet",
        "v_cohort_0": out_dir / "cohorts" / "cohort_0_baseline.parquet",
        "v_cohort_1": out_dir / "cohorts" / "cohort_1_candidates.parquet",
        "v_cohort_4": out_dir / "cohorts" / "cohort_4_candidates.parquet",
    }
    for vname, vp in views.items():
        kg_con.execute(f"CREATE OR REPLACE VIEW {vname} AS SELECT * FROM read_parquet('{vp.as_posix()}');")
    kg_con.close()
    con.close()

    return {
        "graph_nodes": len(nodes_df),
        "graph_edges": len(edges_df),
        "node_type_counts": nodes_df["node_type"].value_counts().to_dict(),
        "edge_type_counts": edges_df["edge_type"].value_counts().to_dict(),
        "unrestricted_nodes": int((nodes_df["license_profile"] == "unrestricted").sum()),
        "unrestricted_edges": int((edges_df["license_profile"] == "unrestricted").sum()),
        "duckdb_path": str(kg_db_p),
        "export_duration_s": round(time.perf_counter() - t0, 2),
    }
