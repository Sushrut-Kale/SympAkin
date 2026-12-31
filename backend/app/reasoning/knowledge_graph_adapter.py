"""Read-Only Medical Knowledge Graph Adapter Preserving Exact Relation Semantics (Section 22)."""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any

from ml.probabilistic_expansion.configuration import connect_bounded_duckdb

from backend.app.reasoning.schemas import (
    CanonicalEvidenceObservation,
    EngineCandidateScore,
    EngineCoverageReport,
    EngineExecutionOutput,
    EvidenceState,
    ProjectedFeatureRecord,
    RoutingStatus,
    ScoreType,
)

import os as _os_root
ROOT = Path(_os_root.environ.get("SYMPAKIN_ROOT", Path(__file__).resolve().parents[3])).resolve()


def execute_knowledge_graph_adapter(
    assessment_service: Any,
    proj_records: list[ProjectedFeatureRecord],
    coverage: EngineCoverageReport,
    candidate_disease_ids: list[str] | None = None,
    license_profile: str = "research_only",
) -> dict[str, Any]:
    """Retrieve verified ontology relationships preserving HAS_PHENOTYPE / HAS_RISK_FACTOR / EXCLUDED / IS_A / ASSOCIATED_WITH."""
    t0 = time.perf_counter()
    sym_ids = sorted({str(r.target_feature) for r in proj_records if r.eligible and r.target_feature})
    rel_p = ROOT / "medical_data_repository" / "12_reasoning_v5_0_a" / "relationships" / "disease_symptom_relationships.parquet"
    dis_p = ROOT / "medical_data_repository" / "12_reasoning_v5_0_a" / "canonical_diseases" / "canonical_disease_registry.parquet"

    if not sym_ids or not rel_p.is_file():
        return {
            "output": EngineExecutionOutput(
                engine_id="knowledge_graph_v5",
                engine_version="5.0.0-d",
                eligibility_status=RoutingStatus.INELIGIBLE_FEATURES if not sym_ids else RoutingStatus.ARTIFACT_INVALID,
                execution_status="SKIPPED",
                score_type=ScoreType.GRAPH_RELATIONSHIP_SUPPORT,
                population_scope="Multi-ontology knowledge graph (226,782 nodes, 1,121,757 edges)",
                class_set_size=151849,
                license_profile=license_profile,
                coverage=coverage,
                abstained=True,
                abstention_reason="NO_PROJECTED_CANONICAL_SYMPTOMS",
                limitations=["Graph relationship edges are qualitative/statistical curation facts, not disease posterior probabilities."],
                model_evaluation_status="VERIFIED_READ_ONLY_PROVENANCE_RETRIEVAL",
                latency_ms=round((time.perf_counter() - t0) * 1000.0, 2),
            ),
            "question_proposal": None,
        }

    con = connect_bounded_duckdb()
    sym_sql = ",".join(f"'{s}'" for s in sym_ids[:25])
    lic_filter = "AND r.license_profile = 'unrestricted'" if license_profile == "unrestricted" else "AND r.license_profile IN ('unrestricted', 'research_only')"
    cand_filter = ""
    if candidate_disease_ids:
        clean_d = [d for d in candidate_disease_ids[:20] if d.startswith("CANDIS_")]
        if clean_d:
            cand_sql = ",".join(f"'{d}'" for d in clean_d)
            cand_filter = f"AND r.canonical_disease_id IN ({cand_sql})"

    rows = con.execute(
        f"""
        SELECT r.canonical_disease_id, MAX(d.preferred_name) AS dis_name, MAX(d.disease_concept_class) AS dclass,
               r.relationship_type, r.evidence_polarity, COUNT(DISTINCT r.canonical_symptom_id) AS matched_syms,
               LIST(DISTINCT r.canonical_symptom_id) AS syms, LIST(DISTINCT r.lineage_group) AS lineages
        FROM read_parquet('{rel_p.as_posix()}') r
        JOIN read_parquet('{dis_p.as_posix()}') d ON r.canonical_disease_id = d.canonical_disease_id
        WHERE r.canonical_symptom_id IN ({sym_sql}) {lic_filter} {cand_filter}
        GROUP BY 1, 4, 5
        ORDER BY matched_syms DESC
        LIMIT 15
        """
    ).fetchall()
    con.close()

    cands: list[EngineCandidateScore] = []
    for cdid, dname, dclass, rtype, pol, mcnt, syms, lins in rows:
        rel_label = str(rtype or "ASSOCIATED_WITH")
        if str(pol) == "ABSENT":
            rel_label = "EXCLUDED"
        cands.append(
            EngineCandidateScore(
                raw_class_id=str(cdid),
                canonical_disease_id=str(cdid),
                display_name=str(dname or cdid),
                disease_type=str(dclass or "DISTINCT_DISEASE"),
                score_value=float(mcnt),
                score_type=ScoreType.GRAPH_RELATIONSHIP_SUPPORT,
                supporting_observations=[str(s) for s in (syms or [])],
                provenance=[{"relationship_type": rel_label, "evidence_polarity": str(pol), "lineage_groups": [str(l) for l in (lins or [])]}],
                limitations=["Graph relationship edge support count is NOT a diagnostic probability."],
            )
        )

    return {
        "output": EngineExecutionOutput(
            engine_id="knowledge_graph_v5",
            engine_version="5.0.0-d",
            eligibility_status=RoutingStatus.ELIGIBLE,
            execution_status="EXECUTED",
            score_type=ScoreType.GRAPH_RELATIONSHIP_SUPPORT,
            population_scope="Multi-ontology knowledge graph (read-only Parquet + DuckDB)",
            class_set_size=151849,
            license_profile=license_profile,
            coverage=coverage,
            abstained=len(cands) == 0,
            candidates=cands,
            explanations=[{"summary": f"Retrieved {len(cands)} typed KG relationships ({', '.join({c.provenance[0]['relationship_type'] for c in cands}) or 'NONE'})."}],
            limitations=["KG provenance excludes unverified_quarantine and preserves relation types without inference fusion."],
            model_evaluation_status="VERIFIED_READ_ONLY_PROVENANCE_RETRIEVAL",
            latency_ms=round((time.perf_counter() - t0) * 1000.0, 2),
        ),
        "question_proposal": None,
    }
