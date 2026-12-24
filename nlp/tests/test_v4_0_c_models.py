"""Automated V4.0-C Tests: Leakage, Human Review Guard, Offset Alignment, Registry Tamper, Calibration, Offline & Faults."""
from __future__ import annotations

import json
import os
import shutil
import socket
import sys
from pathlib import Path

PROJECT_ROOT = Path("S:/SympAkin")
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from nlp.training.utilities.wdac_compat import disable_runtime_hub_kernels, ensure_regex_compat

ensure_regex_compat()
os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"

import numpy as np
import pytest
import torch

disable_runtime_hub_kernels()

from nlp.annotation.human_review_workflow import validate_imported_human_review
from nlp.models.local_inference import LocalMedicalNLPEngine
from nlp.models.registry.nlp_registry import (
    REQUIRED_NLP_MODEL_FIELDS,
    NLPModelRegistryError,
    register_nlp_model,
    verify_nlp_model_artifact,
)
from nlp.models.semantic_matching.retrieval_index import LocalDenseRetrievalIndex
from nlp.training.datasets.ner_dataset import align_char_spans_to_subwords, ID_TO_TAG
from nlp.training.metrics.nlp_metrics import spans_from_bio
from nlp.training.utilities.reproducibility import LocalTrainingLogger

SELECTED_ROOT = PROJECT_ROOT / "artifacts" / "nlp_v4_0_c" / "selected_models"


def test_remediated_splits_zero_cross_split_leakage() -> None:
    # 1. NER Gold zero cross-split document/text leakage
    ner_path = PROJECT_ROOT / "nlp" / "data" / "standardized" / "ner_gold_remediated_v4_0_c.jsonl"
    by_sp: dict[str, set[str]] = {"train": set(), "validation": set(), "evaluation": set()}
    with ner_path.open("r", encoding="utf-8") as f:
        for ln in f:
            d = json.loads(ln)
            sp = d["split"]
            if sp in by_sp:
                by_sp[sp].add(d["text"].strip().lower()[:200])
    assert len(by_sp["train"] & by_sp["evaluation"]) == 0
    assert len(by_sp["validation"] & by_sp["evaluation"]) == 0

    # 2. Semantic pairs zero cross-split surface term leakage
    sem_path = PROJECT_ROOT / "nlp" / "data" / "semantic_pairs" / "semantic_pairs_remediated_v4_0_c.jsonl"
    sem_sp: dict[str, set[str]] = {"train": set(), "calibration": set(), "validation": set(), "evaluation": set()}
    with sem_path.open("r", encoding="utf-8") as f:
        for ln in f:
            r = json.loads(ln)
            sp = r["corrected_split"]
            if sp in sem_sp:
                sem_sp[sp].add(r["text_a"].strip().lower())
                sem_sp[sp].add(r["text_b"].strip().lower())
    assert len(sem_sp["train"] & sem_sp["evaluation"]) == 0
    assert len(sem_sp["calibration"] & sem_sp["evaluation"]) == 0
    assert len(sem_sp["validation"] & sem_sp["evaluation"]) == 0

    # 3. Weak NER filtered split train-only
    weak_path = PROJECT_ROOT / "nlp" / "data" / "standardized" / "ner_weak_filtered_train_v4_0_c.jsonl"
    with weak_path.open("r", encoding="utf-8") as f:
        for ln in f:
            assert json.loads(ln)["split"] == "train"


def test_human_review_workflow_rejects_unreviewed_and_eval_leaks(tmp_path: Path) -> None:
    orig_csv = PROJECT_ROOT / "nlp" / "data" / "annotations" / "human_review_queue_v4_0_b.csv"
    res = validate_imported_human_review(orig_csv)
    assert res["accepted_adjudicated"] == 0
    assert res["pending_human_review"] == 750

    bad_csv = tmp_path / "bad_review.csv"
    bad_csv.write_text(
        "review_id,stratum,text,candidate_entities_json,clarifications,corrected_entities_json,reviewer_id,reviewer_disagreement,review_status,source_dataset,license_tier,annotation_version\n"
        'r1,SYMPTOM,"patient has fever","[]","","[]","rev_1","FALSE","ADJUDICATED","meddialog","unrestricted","1.0"\n',
        encoding="utf-8",
    )
    leak_res = validate_imported_human_review(bad_csv, evaluation_group_texts={"patient has fever"})
    assert leak_res["accepted_adjudicated"] == 0
    assert any("EVAL_LEAK:r1" in e for e in leak_res["validation_errors"])


def test_subword_offset_alignment_roundtrip() -> None:
    text = "Patient has severe headache and dry cough."
    # Exact char spans: headache=[19,27], dry cough=[32,41]
    entities = [
        {"start": 19, "end": 27, "label": "SYMPTOM"},
        {"start": 32, "end": 41, "label": "SYMPTOM"},
    ]
    from transformers import AutoTokenizer
    tok = AutoTokenizer.from_pretrained(str(SELECTED_ROOT / "ner_medical"), local_files_only=True, trust_remote_code=False)
    enc = tok(text, return_offsets_mapping=True)
    offs = [tuple(x) for x in enc["offset_mapping"]]
    lbl_ids = align_char_spans_to_subwords(offs, entities)
    assert lbl_ids[0] == -100 and lbl_ids[-1] == -100
    tags = ["O" if lid == -100 else ID_TO_TAG[lid] for lid in lbl_ids]
    recovered = spans_from_bio(offs, tags)
    assert (19, 27, "SYMPTOM") in recovered
    assert (32, 41, "SYMPTOM") in recovered


def test_nan_training_logger_aborts(tmp_path: Path) -> None:
    logger = LocalTrainingLogger(tmp_path, "nan_check")
    logger.log({"epoch": 1, "loss": 0.5})
    with pytest.raises(RuntimeError, match="Non-finite"):
        logger.log({"epoch": 2, "loss": float("nan")})


def test_registry_verification_checksum_tamper_and_pickle_guard(tmp_path: Path) -> None:
    for sub in ("ner_medical", "semantic_encoder", "clinical_context_assertion", "dialogue_answer"):
        mdir = SELECTED_ROOT / sub
        man = verify_nlp_model_artifact(mdir)
        assert REQUIRED_NLP_MODEL_FIELDS.issubset(set(man.keys()))
        assert man["independent_evaluation_status"] == "NOT_RUN_RESERVED_FOR_V4_0_E"

    # Tamper detection on copied artifact
    copy_dir = tmp_path / "tamper_model"
    shutil.copytree(SELECTED_ROOT / "dialogue_answer", copy_dir)
    mp = copy_dir / "model_manifest.json"
    man = json.loads(mp.read_text(encoding="utf-8"))
    man["model_checksum"] = "0" * 64
    mp.write_text(json.dumps(man), encoding="utf-8")
    with pytest.raises(NLPModelRegistryError, match="checksum mismatch"):
        verify_nlp_model_artifact(copy_dir)

    # Reject unsafe pickle artifact registration
    pkl_dir = tmp_path / "unsafe_pkl"
    pkl_dir.mkdir(parents=True, exist_ok=True)
    (pkl_dir / "bad.pkl").write_bytes(b"pickle")
    (pkl_dir / "model.safetensors").write_bytes(b"safe")
    with pytest.raises(NLPModelRegistryError, match="pickle"):
        register_nlp_model(pkl_dir, {k: "x" for k in REQUIRED_NLP_MODEL_FIELDS})


def test_license_isolation_unrestricted_retrieval_index() -> None:
    idx = LocalDenseRetrievalIndex.load(SELECTED_ROOT / "retrieval_index_unrestricted")
    assert len(idx.metadata) > 0
    for item in idx.metadata:
        assert item["license_tier"] == "unrestricted"


def test_local_inference_calibration_abstention_faults_and_offline() -> None:
    orig_connect = socket.socket.connect

    def _block_net(self, address):
        host = str(address[0]) if isinstance(address, tuple) and address else str(address)
        if host not in ("127.0.0.1", "::1", "localhost"):
            raise RuntimeError(f"OFFLINE_VIOLATION:{address}")
        return orig_connect(self, address)

    socket.socket.connect = _block_net
    try:
        eng = LocalMedicalNLPEngine(device="cpu", quantize_int8_cpu=False, license_tier="unrestricted")
        # 1. Clinical sentence
        res = eng.analyze_text("Patient has fever and nausea, denies chest pain.", doctor_question="Do you have chest pain?")
        assert res["latency_ms"] >= 0.0
        assert res["dialogue_answer"] is not None
        assert res["dialogue_answer"]["category"] in ("POSITIVE_OR_INFORMATIVE", "NEGATIVE_ANSWER", "UNCERTAIN")

        # 2. Ambiguous single term triggers clarification or abstention cleanly
        q_amb = eng.retrieval_index.query(["pain", "xyzzyqwertnonexistentterm999"], top_k=5)
        assert q_amb[0]["abstain"] or q_amb[0]["needs_clarification"] or len(q_amb[0]["top_k"]) > 0
        assert q_amb[1]["abstain"] is True

        # 3. Empty & extreme malformed inputs never crash
        empty_res = eng.analyze_text("")
        assert empty_res["status"] == "EMPTY_INPUT"
        long_res = eng.analyze_text("fever and cough. " * 120)
        assert isinstance(long_res["entities"], list)
    finally:
        socket.socket.connect = orig_connect
