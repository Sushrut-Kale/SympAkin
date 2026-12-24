"""Stage 15 Comprehensive Automated Tests for SYMPAKIN V4.0-A NLP Data & Annotation Pipeline."""

from __future__ import annotations

import csv
import hashlib
import json
import socket
from pathlib import Path

import pyarrow.parquet as pq
import pytest

from nlp.annotation.annotation_validator import validate_annotated_record
from nlp.annotation.labeling_functions import (
    analyze_span_context,
    build_phrase_automaton,
    extract_attributes_and_link,
    lf_dictionary_match,
)
from nlp.annotation.weak_supervision import annotate_text_locally
from nlp.preprocessing.cleaning_and_privacy import (
    clean_clinical_text,
    detect_language,
    process_text_record,
    scan_and_redact_pii,
)

ROOT = Path(r"S:\SympAkin")
NLP_DATA = ROOT / "nlp" / "data"


def test_source_registry_and_manifest_existence() -> None:
    reg_p = NLP_DATA / "manifests" / "NLP_SOURCE_REGISTRY.csv"
    assert reg_p.is_file()
    with reg_p.open("r", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 147
    q_ids = {r["dataset_id"] for r in rows if "QUARANTINED" in r["suitability"]}
    assert "healthcaremagic_100k" in q_ids and "notechat" in q_ids
    assert all(r["training_permission"].startswith("QUARANTINED") for r in rows if r["dataset_id"] in q_ids)


def test_gold_and_weak_ner_schema_and_span_offsets() -> None:
    for fn, expected_origin in [("ner_gold.jsonl", "HUMAN_EXPERT_ANNOTATED"), ("ner_weak.jsonl", "LOCAL_WEAK_SUPERVISION")]:
        p = NLP_DATA / "standardized" / fn
        assert p.is_file()
        checked = 0
        with p.open("r", encoding="utf-8") as f:
            for ln in f:
                rec = json.loads(ln)
                assert expected_origin in rec["annotation_origin"]
                errs = validate_annotated_record(rec)
                assert errs == [], f"{fn} record {rec['record_id']} failed: {errs}"
                if "tokens" in rec:
                    assert len(rec["tokens"]) == len(rec["bio_tags"]) == len(rec["bioes_tags"])
                checked += 1
                if checked >= 300:
                    break
        assert checked > 0


def test_split_isolation_and_no_cross_split_group_overlap() -> None:
    tbl = pq.read_table(NLP_DATA / "manifests" / "NLP_SPLIT_ASSIGNMENTS.parquet").to_pylist()
    by_task: dict[str, dict[str, set[str]]] = {}
    for r in tbl:
        by_task.setdefault(r["task"], {}).setdefault(r["split"], set()).add(str(r["group_id"]))

    for task, sp_map in by_task.items():
        tr = sp_map.get("train", set())
        va = sp_map.get("validation", set())
        ev = sp_map.get("evaluation", set())
        assert len(tr & va) == 0, f"{task}: train vs validation overlap!"
        assert len(tr & ev) == 0, f"{task}: train vs evaluation overlap!"
        assert len(va & ev) == 0, f"{task}: validation vs evaluation overlap!"

    iso = json.loads((NLP_DATA / "manifests" / "NLP_EVALUATION_ISOLATION.json").read_text(encoding="utf-8"))
    assert iso["ddxplus_test_excluded_from_nlp"] is True
    assert iso["unverified_quarantine_excluded_from_training"] is True
    assert iso["english_isolated_from_chinese_training"] is True


def test_terminology_lexicons_and_semantic_pairs_consistency() -> None:
    man = json.loads((NLP_DATA / "terminology" / "terminology_manifest.json").read_text(encoding="utf-8"))
    assert man["counts"]["symptom_lexicon"] > 50000
    assert man["counts"]["disease_lexicon"] > 150000
    assert man["counts"]["consumer_health_terms"] > 160000

    pos = pq.read_table(NLP_DATA / "semantic_pairs" / "positive_pairs.parquet", columns=["text_a", "text_b", "split"]).to_pylist()
    hneg = pq.read_table(NLP_DATA / "semantic_pairs" / "hard_negative_pairs.parquet", columns=["text_a", "text_b"]).to_pylist()
    pos_set = {(r["text_a"].lower(), r["text_b"].lower()) for r in pos}
    hneg_set = {(r["text_a"].lower(), r["text_b"].lower()) for r in hneg}
    assert len(pos_set & hneg_set) == 0
    assert ("dizziness", "vertigo") in hneg_set
    assert ("nausea", "vomiting") in hneg_set
    assert ("chest pain", "chest tightness") in hneg_set


def test_negation_historical_family_hypothetical_and_attribute_binding() -> None:
    idx = build_phrase_automaton([
        ("fever", "HP:0001945", "SYMPTOM"),
        ("chills", "HP:0025143", "SYMPTOM"),
        ("headache", "HP:0002315", "SYMPTOM"),
        ("cough", "HP:0012735", "SYMPTOM"),
        ("diabetes", "MONDO:0005015", "DISEASE"),
    ])

    # Contrastive clause: "I have no fever, but I do have chills."
    rec_c, _ = annotate_text_locally("I have no fever, but I do have chills.", idx, "t1", "test", "1", None, None, "unrestricted", "TEST", "LF", "evaluation")
    by_txt = {e["text"].lower(): e for e in rec_c["entities"]}
    assert by_txt["fever"]["assertion"] == "ABSENT"
    assert by_txt["chills"]["assertion"] == "PRESENT"

    # Historical symptom must NOT become CURRENT positive
    rec_h, _ = annotate_text_locally("I had a fever last year.", idx, "t2", "test", "2", None, None, "unrestricted", "TEST", "LF", "evaluation")
    assert rec_h["entities"][0]["temporality"] == "HISTORICAL"

    # Family history must stay FAMILY_MEMBER
    rec_f, _ = annotate_text_locally("My father has diabetes.", idx, "t3", "test", "3", None, None, "unrestricted", "TEST", "LF", "evaluation")
    assert rec_f["entities"][0]["experiencer"] == "FAMILY_MEMBER"

    # Hypothetical must NOT become PRESENT
    rec_hyp, _ = annotate_text_locally("If I develop a fever, what should I do?", idx, "t4", "test", "4", None, None, "unrestricted", "TEST", "LF", "evaluation")
    assert rec_hyp["entities"][0]["temporality"] == "HYPOTHETICAL"
    assert rec_hyp["entities"][0]["assertion"] == "UNKNOWN"

    # Attribute binding isolation across multi-symptom coordination
    txt_attr = "I have had a headache for 3 days and a cough since yesterday."
    rec_a, _ = annotate_text_locally(txt_attr, idx, "t5", "test", "5", None, None, "unrestricted", "TEST", "LF", "evaluation")
    head_id = next(e["entity_id"] for e in rec_a["entities"] if e["text"] == "headache")
    cough_id = next(e["entity_id"] for e in rec_a["entities"] if e["text"] == "cough")
    attr_by_id = {a["attribute_id"]: a["text"] for a in rec_a["attributes"]}
    rel_map = {attr_by_id[r["tail_attribute_id"]]: r["head_entity_id"] for r in rec_a["relations"] if r["relation_type"] == "HAS_ATTRIBUTE"}
    assert rel_map["for 3 days"] == head_id
    assert rel_map["since yesterday"] == cough_id


def test_pii_redaction_cleaning_and_language_separation() -> None:
    res = process_text_record("<b>My name is John Doe</b>, MRN: 123456, phone 555-234-5678, I don't have a fever.")
    assert res.is_valid and res.pii_detected and res.language == "en"
    assert "555-234-5678" not in res.redacted_text
    assert "don't have a fever" in res.redacted_text
    assert detect_language("你好，咳嗽有几天了？") == "zh"

    # Question bank language isolation & DDXPlus mapping
    q_en = pq.read_table(NLP_DATA / "training" / "question_understanding" / "questions_en_unrestricted.parquet").to_pylist()
    assert all(r["language"] == "en" for r in q_en)
    ddx_q = pq.read_table(NLP_DATA / "standardized" / "ddxplus_question_mapping.parquet").to_pylist()
    assert len(ddx_q) == 223


def test_frozen_nlp_manifest_checksums_and_offline_execution(monkeypatch) -> None:
    orig_connect = socket.socket.connect

    def guard(self_s, addr):
        host = addr[0] if isinstance(addr, (tuple, list)) and addr else str(addr)
        if host not in ("127.0.0.1", "localhost", "::1", ""):
            raise RuntimeError(f"Offline violation: {addr}")
        return orig_connect(self_s, addr)

    monkeypatch.setattr(socket.socket, "connect", guard)
    idx = build_phrase_automaton([("headache", "HP:0002315", "SYMPTOM")])
    assert len(lf_dictionary_match("I have headache", idx)) == 1

    man = json.loads((NLP_DATA / "manifests" / "NLP_DATASET_VERSION_MANIFEST.json").read_text(encoding="utf-8"))
    assert man["snapshot_id"] == "SYMPAKIN_NLP_DATA_V4_0_A"
    # Verify spot + manifest count + checksum match
    for entry in man["checksum_verified_files"][:20]:
        fp = ROOT / entry["path"]
        assert fp.is_file()
        assert fp.stat().st_size == entry["size_bytes"]
        h = hashlib.sha256(fp.read_bytes()).hexdigest()
        assert h == entry["sha256"]
