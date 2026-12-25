"""SYMPAKIN V5.0-B Comprehensive Unit, Safety, License, Invariance & Integrity Tests."""

from __future__ import annotations

import json
import shutil
import socket
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pytest

ROOT = Path("S:/SympAkin")
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ml.association_reasoning.candidate_index import load_verified_cohort_bundle
from ml.association_reasoning.configuration import load_v5_0_b_config
from ml.association_reasoning.explanation_generator import validate_explanation_provenance
from ml.association_reasoning.knowledge_loader import reconcile_v5_0_a_discrepancies, verify_v5_0_a_snapshot
from ml.association_reasoning.license_policy import validate_license_profile
from ml.association_reasoning.lineage_deduplicator import deduplicate_edges_by_lineage
from ml.association_reasoning.reasoning_engine import AssociationReasoningEngine
from ml.association_reasoning.schemas import OpenSetStatus


def test_license_isolation_and_quarantine_exclusion() -> None:
    with pytest.raises(ValueError):
        validate_license_profile("unverified_quarantine")
    b_unres = load_verified_cohort_bundle("unrestricted", 1)
    b_res = load_verified_cohort_bundle("research_only", 1)
    assert len(b_unres.disease_ids) <= len(b_res.disease_ids)
    for edges in b_unres.dis_to_edges.values():
        assert all(e["license_profile"] == "unrestricted" for e in edges)
    for edges in b_res.dis_to_edges.values():
        assert all(e["license_profile"] in ("unrestricted", "research_only") for e in edges)


def test_tamper_detection_and_no_pickle_serialization(tmp_path: Path) -> None:
    cfg = load_v5_0_b_config()
    src = Path(cfg["artifacts_dir"]) / "indexes" / "unrestricted_cohort_0"
    dst = tmp_path / "indexes" / "unrestricted_cohort_0"
    shutil.copytree(src, dst)
    # Verify allow_pickle=False loads CSR cleanly
    with np.load(dst / "pos_assoc_csr.npz", allow_pickle=False) as z:
        assert "data" in z and "indices" in z and "indptr" in z
    # Tamper manifest -> fail closed
    m = json.loads((dst / "bundle_manifest.json").read_text(encoding="utf-8"))
    m["files"]["indexed_diseases.parquet"]["sha256"] = "deadbeef" * 8
    (dst / "bundle_manifest.json").write_text(json.dumps(m), encoding="utf-8")
    with pytest.raises(ValueError):
        load_verified_cohort_bundle("unrestricted", 0, artifacts_dir=tmp_path, verify_checksums=True)


def test_confirmation_first_channel_separation_and_abstention() -> None:
    eng = AssociationReasoningEngine.load_engine("unrestricted", 1)
    s_fever = eng.bundle.ddx_eid_to_symptom_id.get("E_91", eng.bundle.symptom_ids[0])

    # Unconfirmed hypothesis MUST be rejected cleanly and never rank candidates
    r_unc = eng.rank_candidates([{"canonical_evidence_id": s_fever, "evidence_state": "PRESENT", "confirmation_status": "UNCONFIRMED"}])
    assert r_unc.abstained is True
    assert r_unc.open_set_status == OpenSetStatus.INSUFFICIENT_EVIDENCE
    assert r_unc.evidence_coverage.unconfirmed_rejected == 1

    # Historical & Family history MUST NOT trigger current patient symptom matches
    r_hist = eng.rank_candidates([{"canonical_evidence_id": s_fever, "evidence_state": "PRESENT", "confirmation_status": "CONFIRMED", "temporality": "HISTORICAL"}])
    assert r_hist.abstained is True
    assert r_hist.evidence_coverage.historical_or_family_excluded_from_active == 1

    # Unsupported observation abstains cleanly
    r_uns = eng.rank_candidates([{"canonical_evidence_id": "CANSYM_DOES_NOT_EXIST", "evidence_state": "PRESENT", "confirmation_status": "CONFIRMED"}])
    assert r_uns.abstained is True
    assert r_uns.open_set_status == OpenSetStatus.UNSUPPORTED_EVIDENCE


def test_source_duplication_duplicate_evidence_and_reordering_invariance() -> None:
    eng = AssociationReasoningEngine.load_engine("unrestricted", 1)
    s1 = eng.bundle.ddx_eid_to_symptom_id.get("E_91", eng.bundle.symptom_ids[0])
    s2 = eng.bundle.ddx_eid_to_symptom_id.get("E_201", eng.bundle.symptom_ids[1])

    ev1 = {"canonical_evidence_id": s1, "evidence_state": "PRESENT", "confirmation_status": "CONFIRMED"}
    ev2 = {"canonical_evidence_id": s2, "evidence_state": "PRESENT", "confirmation_status": "CONFIRMED"}

    r_base = eng.rank_candidates([ev1, ev2], top_k=5)
    r_dup = eng.rank_candidates([ev1, ev1, ev2], top_k=5)
    r_reord = eng.rank_candidates([ev2, ev1], top_k=5)

    assert [c.canonical_disease_id for c in r_base.candidates] == [c.canonical_disease_id for c in r_dup.candidates]
    assert [c.canonical_disease_id for c in r_base.candidates] == [c.canonical_disease_id for c in r_reord.candidates]
    assert abs(r_base.candidates[0].association_score - r_dup.candidates[0].association_score) < 1e-9

    # Mirror/Aggregator duplication invariance
    raw_edge = dict(eng.bundle.sym_to_edges[s1][0])
    mirror = dict(raw_edge, relationship_id="REL_MIRROR_KG", source_dataset_id="primekg")
    if raw_edge["source_dataset_id"] in ("hoom", "orphadata_phenotypes", "hpo_phenotype_hpoa", "monarch_initiative", "primekg", "hetionet"):
        assert len(deduplicate_edges_by_lineage([raw_edge, mirror])) == 1
    assert len(deduplicate_edges_by_lineage([raw_edge, dict(raw_edge, relationship_id="REL_DUP")])) == 1


def test_provenance_questions_concurrency_and_offline_isolation() -> None:
    orig_conn = socket.socket.connect
    outbound = []

    def _guard(self, addr):
        host = str(addr[0]) if isinstance(addr, tuple) and addr else str(addr)
        if host not in ("127.0.0.1", "::1", "localhost"):
            outbound.append(addr)
            raise RuntimeError(f"OUTBOUND_BLOCKED:{addr}")
        return orig_conn(self, addr)

    socket.socket.connect = _guard
    try:
        eng = AssociationReasoningEngine.load_engine("unrestricted", 1)
        s1 = eng.bundle.ddx_eid_to_symptom_id.get("E_91", eng.bundle.symptom_ids[0])
        ev = [{"canonical_evidence_id": s1, "evidence_state": "PRESENT", "confirmation_status": "CONFIRMED"}]
        res = eng.rank_candidates(ev, top_k=5)
        assert res.candidates
        for c in res.candidates:
            assert validate_explanation_provenance(c)["valid"] is True
        for q in res.suggested_questions:
            assert q.answerability_class == "PATIENT_ANSWERABLE"
            assert q.score_type == "ASSOCIATION_DISCRIMINATION_SCORE"

        # Verify discrepancy register checks & V5.0-A manifest intact
        assert verify_v5_0_a_snapshot()["all_frozen_ok"] is True
        assert len(reconcile_v5_0_a_discrepancies()) == 7

        # Concurrent determinism check
        with ThreadPoolExecutor(max_workers=10) as ex:
            outs = list(ex.map(lambda _: [c.canonical_disease_id for c in eng.rank_candidates(ev, top_k=5).candidates], range(10)))
        assert len({tuple(o) for o in outs}) == 1
        assert len(outbound) == 0
    finally:
        socket.socket.connect = orig_conn
