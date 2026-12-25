"""Stage 14-15 Comprehensive Automated Tests for V4.0-B Offline Rule-Based Medical NLP Engine."""

from __future__ import annotations

import json
import socket
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from backend.app.config.settings import Settings
from backend.app.services.assessment_service import AssessmentService
from nlp.core.configuration import NLPConfig
from nlp.core.exceptions import InvalidInputTextError, TerminologyIndexUnavailableError
from nlp.core.pipeline import MedicalNLPPipeline
from nlp.core.resources import clear_resource_caches
from nlp.entity_recognition.trie_matcher import LocalTerminologyIndex
from nlp.integration.backend_adapter import BackendNLPAdapter
from nlp.preprocessing.normalizer import normalize_clinical_input
from nlp.safety.language_safety_bridge import MedicalLanguageSafetyBridge


@pytest.fixture(scope="module")
def nlp_pipeline() -> MedicalNLPPipeline:
    return MedicalNLPPipeline()


def test_normalization_offset_preservation_and_negation_retention() -> None:
    raw = "i   hv  <b>headaaache</b>  and dont have   fever,  temp 102°F!"
    norm = normalize_clinical_input(raw)
    assert "do not" in norm.normalized_text or "don't" in norm.normalized_text
    assert "fever" in norm.normalized_text
    assert "102°F" in norm.normalized_text

    pos_f = norm.normalized_text.find("fever")
    orig_s, orig_e = norm.map_span_to_original(pos_f, pos_f + 5)
    assert raw[orig_s:orig_e] == "fever"


def test_ner_spelling_stopword_protection_and_disambiguation(nlp_pipeline: MedicalNLPPipeline) -> None:
    # Spelling recovery on real typos while protecting English modal verbs & medications
    out_sp = nlp_pipeline.analyze("I have hedache and nausia, and take metformin.")
    texts = {o.normalized_text.lower(): o for o in out_sp.observations}
    assert any(o.canonical_name == "Headache" for o in out_sp.observations)
    assert any("nausea" in (o.canonical_name or "").lower() for o in out_sp.observations)
    assert "metformin" in texts and texts["metformin"].entity_type == "MEDICATION"

    # Guard against "should" -> "shoulder" false fuzzy match
    out_hyp = nlp_pipeline.analyze("If I develop a fever, what should I do?")
    assert not any(o.original_text.lower() == "should" for o in out_hyp.observations)
    assert out_hyp.observations[0].temporality == "HYPOTHETICAL"
    assert out_hyp.observations[0].assertion == "UNKNOWN"


def test_negation_uncertainty_historical_family_contrastive_suite(nlp_pipeline: MedicalNLPPipeline) -> None:
    # Case 1: Coordinated negation + contrastive positive symptom
    out1 = nlp_pipeline.analyze("No fever or vomiting, but I have cough.")
    by_n1 = {o.normalized_text.lower(): o for o in out1.observations}
    assert by_n1["fever"].assertion == "ABSENT"
    assert by_n1["vomiting"].assertion == "ABSENT"
    assert by_n1["cough"].assertion == "PRESENT"

    # Case 2: Historical symptom resolved now
    out2 = nlp_pipeline.analyze("I had a cough last week, but it is gone now.")
    assert out2.observations[0].temporality == "HISTORICAL"
    assert out2.observations[0].assertion == "ABSENT"

    # Case 3: Family history with self-negated follow-up + NO bogus "father" symptom entity
    out3 = nlp_pipeline.analyze("My father has diabetes, but I do not.")
    assert not any(o.original_text.lower() == "father" for o in out3.observations)
    fam = [o for o in out3.observations if o.experiencer == "FAMILY_MEMBER"]
    pat = [o for o in out3.observations if o.experiencer == "PATIENT"]
    assert len(fam) == 1 and fam[0].assertion == "PRESENT"
    assert len(pat) == 1 and pat[0].assertion == "ABSENT"

    # Case 4: Family mother + patient separate symptom clause
    out4 = nlp_pipeline.analyze("My mother has asthma and I have a cough.")
    by_n4 = {o.normalized_text.lower(): o for o in out4.observations}
    assert by_n4["asthma"].experiencer == "FAMILY_MEMBER"
    assert by_n4["cough"].experiencer == "PATIENT"

    # Case 5: Severity uncertainty ("don't think ... is severe") does not zero symptom presence
    out5 = nlp_pipeline.analyze("I don't think the headache is severe.")
    assert out5.observations[0].assertion == "PRESENT"


def test_attributes_relations_ambiguity_and_answer_parsing(nlp_pipeline: MedicalNLPPipeline) -> None:
    # Multi-symptom attribute boundary isolation
    out = nlp_pipeline.analyze("I have had a severe headache for two days but no fever.")
    h = next(o for o in out.observations if "headache" in o.original_text.lower())
    f = next(o for o in out.observations if "fever" in o.original_text.lower())
    assert h.attributes["severity"] == "severe"
    assert h.attributes["duration"]["value"] == 2.0 and h.attributes["duration"]["unit"] == "day"
    assert f.assertion == "ABSENT" and "duration" not in f.attributes
    assert h.backend_evidence_id == "E_53" and f.backend_evidence_id == "E_91"

    # "I don't know." must NEVER become ABSENT
    idk = nlp_pipeline.analyze("I don't know.")
    assert idk.answer_parse is not None
    assert idk.answer_parse.presence_status == "UNKNOWN"

    # "I would rather not answer." must stay UNKNOWN (skipped)
    sk = nlp_pipeline.analyze("I would rather not answer.")
    assert sk.answer_parse is not None
    assert sk.answer_parse.parsed_type == "SKIPPED" and sk.answer_parse.presence_status == "UNKNOWN"

    # Chest tightness ambiguity & clarification
    amb = nlp_pipeline.analyze("My chest feels tight, but I don't know if it is pain.")
    assert len(amb.clarifications) >= 1
    assert any("CHEST_PAIN_VS_TIGHTNESS" in c.reason for c in amb.clarifications)

    # Active question categorical validation against DDXPlus E_55 value_meaning
    cat_q = {
        "evidence_id": "E_55", "data_type": "M",
        "possible_values": ["V_101", "V_21"],
        "value_meaning": {"V_101": {"en": "upper chest"}, "V_21": {"en": "ankle"}},
    }
    ans_cat = nlp_pipeline.analyze("It hurts in my upper chest", active_question=cat_q)
    assert ans_cat.answer_parse is not None and ans_cat.answer_parse.value == "V_101"


def test_safety_bridge_and_backend_manual_vs_nlp_parity(nlp_pipeline: MedicalNLPPipeline, tmp_path: Path) -> None:
    # Negated chest pain MUST NOT falsely escalate, whereas chest pain + SOB MUST escalate
    neg_chest = nlp_pipeline.analyze("I deny chest pain but feel short of breath.")
    assert neg_chest.safety_bridge["escalation_required"] is False

    pos_chest = nlp_pipeline.analyze("I have chest pain and difficulty breathing.")
    assert pos_chest.safety_bridge["escalation_required"] is True

    # Parity check: AssessmentService manual structured answer vs BackendNLPAdapter extracted answer
    settings = Settings(
        env="test",
        dataset_snapshot_version="V2_FROZEN_2026_12_24",
        model_dir=Path(r"S:\SympAkin\artifacts\models\ddxplus_bayesian_eig_v3"),
        session_db_path=tmp_path / "nlp_parity.db",
        session_ttl_seconds=3600,
        default_max_questions=5,
        min_eig_threshold=0.015,
        entropy_abstention_threshold=2.8,
        confidence_abstention_threshold=0.25,
        max_body_bytes=65536,
        rate_limit_per_minute=500,
        allowed_origins=("http://127.0.0.1:3000",),
        admin_key="adm",
    )
    svc = AssessmentService(settings)
    adapter = BackendNLPAdapter(nlp_pipeline)

    # Session A: Manual structured start + E_91 ABSENT -> correction E_91 PRESENT
    s_man = svc.start_assessment(age=35, sex="M", chief_complaint="headache", include_kg_context=False)
    r_man_1 = svc.submit_answer(s_man["session_id"], s_man["session_token"], "E_91", "ABSENT", expected_revision=s_man["revision"])
    r_man_2 = svc.submit_answer(s_man["session_id"], s_man["session_token"], "E_91", "PRESENT", expected_revision=r_man_1["revision"], is_correction=True)
    d_man = svc.get_differential(s_man["session_id"], s_man["session_token"], top_k=3)

    # Session B: Equivalent NLP free-text extraction & confirmation-first proposal confirmation + correction via BackendNLPAdapter
    s_nlp = svc.start_assessment(age=35, sex="M", chief_complaint="headache", include_kg_context=False)
    res_nlp_1 = adapter.apply_answer_turn(
        svc, s_nlp["session_id"], s_nlp["session_token"], "I do not have a fever",
        active_question=None,
        expected_revision=s_nlp["revision"], idempotency_key="turn1",
    )
    assert res_nlp_1["committed_count"] == 0  # Policy C never auto-commits!
    e91_p1 = next(p for p in res_nlp_1["backend_responses"][-1]["pending_proposals"] if p["evidence_id"] == "E_91")
    c1 = svc.confirm_evidence_batch(
        s_nlp["session_id"], s_nlp["session_token"],
        items=[{"proposal_id": e91_p1["proposal_id"], "action": "CONFIRM"}],
        expected_revision=res_nlp_1["backend_responses"][-1]["revision"],
    )
    res_nlp_2 = adapter.apply_answer_turn(
        svc, s_nlp["session_id"], s_nlp["session_token"], "Actually, I do have a fever",
        active_question={"evidence_id": "E_91", "data_type": "B"},
        expected_revision=c1["revision"], idempotency_key="turn2",
    )
    assert res_nlp_2["committed_count"] == 0
    e91_p2 = next(p for p in res_nlp_2["backend_responses"][-1]["pending_proposals"] if p["evidence_id"] == "E_91")
    _ = svc.confirm_evidence_batch(
        s_nlp["session_id"], s_nlp["session_token"],
        items=[{"proposal_id": e91_p2["proposal_id"], "action": "CONFIRM"}],
        expected_revision=res_nlp_2["backend_responses"][-1]["revision"],
    )
    d_nlp = svc.get_differential(s_nlp["session_id"], s_nlp["session_token"], top_k=3)
    assert d_nlp["candidates"][0]["disease_id"] == d_man["candidates"][0]["disease_id"]
    assert abs(d_nlp["candidates"][0]["calibrated_benchmark_score"] - d_man["candidates"][0]["calibrated_benchmark_score"]) < 1e-6


def test_security_fault_handling_concurrency_and_offline_guard(nlp_pipeline: MedicalNLPPipeline, tmp_path: Path, monkeypatch) -> None:
    # Empty & invalid inputs fail cleanly
    with pytest.raises(InvalidInputTextError):
        nlp_pipeline.analyze("   ")

    # Missing DDXPlus metadata raises TerminologyIndexUnavailableError cleanly
    bad_cfg = NLPConfig(ddxplus_metadata_path=tmp_path / "does_not_exist.json")
    with pytest.raises(TerminologyIndexUnavailableError):
        LocalTerminologyIndex.build_from_v4a_parquet(bad_cfg)

    # Concurrent multi-thread queries
    with ThreadPoolExecutor(max_workers=4) as ex:
        outs = list(ex.map(lambda s: nlp_pipeline.analyze(s).pipeline_version, ["headache and fever"] * 20))
    assert len(outs) == 20 and all(v == "4.0.0-b" for v in outs)

    # Offline socket guard
    orig_conn = socket.socket.connect

    def guard(self_s, addr):
        host = addr[0] if isinstance(addr, (tuple, list)) and addr else str(addr)
        if host not in ("127.0.0.1", "localhost", "::1", ""):
            raise RuntimeError(f"Offline network attempt blocked: {addr}")
        return orig_conn(self_s, addr)

    monkeypatch.setattr(socket.socket, "connect", guard)
    res = nlp_pipeline.analyze("I have a cough and fever for 3 days.")
    assert len(res.observations) >= 2
