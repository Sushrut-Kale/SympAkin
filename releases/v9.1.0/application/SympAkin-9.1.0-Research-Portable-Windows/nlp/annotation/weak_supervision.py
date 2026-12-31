"""Stage 8 & 10 Local Weak Supervision Orchestrator (Separates Weak vs Gold vs Synthetic Units)."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from typing import Any

import pyarrow.parquet as pq

from nlp.annotation.annotation_validator import validate_annotated_record
from nlp.annotation.labeling_functions import (
    LF_VERSION,
    analyze_span_context,
    build_phrase_automaton,
    extract_attributes_and_link,
    lf_dictionary_match,
)

ROOT = Path(r"S:\SympAkin")


def load_permitted_lexicon_automaton(max_terms: int = 35000) -> dict[str, list[tuple[str, str, str]]]:
    term_dir = ROOT / "nlp" / "data" / "terminology"
    phrases: list[tuple[str, str, str]] = []

    sym_tbl = pq.read_table(term_dir / "symptom_lexicon.parquet", columns=["symptom_id", "canonical_name", "license_tier"])
    for r in sym_tbl.to_pylist():
        if r["canonical_name"]:
            phrases.append((str(r["canonical_name"]), str(r["symptom_id"]), "SYMPTOM"))
            if len(phrases) >= 18000:
                break

    cons_tbl = pq.read_table(term_dir / "consumer_health_terms.parquet", columns=["consumer_term", "target_code", "entity_type"])
    for r in cons_tbl.to_pylist():
        et = str(r.get("entity_type") or "SYMPTOM").upper()
        lbl = "MEDICATION" if et == "DRUG" else ("DISEASE" if et == "DISEASE" else "SYMPTOM")
        if r["consumer_term"]:
            phrases.append((str(r["consumer_term"]), str(r.get("target_code") or ""), lbl))
            if len(phrases) >= max_terms:
                break

    # Essential clinical core lay terms guaranteed included
    core = [
        ("headache", "HP:0002315", "SYMPTOM"), ("fever", "HP:0001945", "SYMPTOM"),
        ("cough", "HP:0012735", "SYMPTOM"), ("chills", "HP:0025143", "SYMPTOM"),
        ("nausea", "HP:0002018", "SYMPTOM"), ("vomiting", "HP:0002013", "SYMPTOM"),
        ("chest pain", "HP:0100749", "SYMPTOM"), ("shortness of breath", "HP:0002094", "SYMPTOM"),
        ("difficulty breathing", "HP:0002094", "SYMPTOM"), ("dizziness", "HP:0002321", "SYMPTOM"),
        ("diarrhea", "HP:0002014", "SYMPTOM"), ("fatigue", "HP:0012378", "SYMPTOM"),
        ("sore throat", "HP:0033050", "SYMPTOM"), ("rash", "HP:0000988", "SYMPTOM"),
        ("asthma", "MONDO:0004979", "DISEASE"), ("diabetes", "MONDO:0005015", "DISEASE"),
        ("hypertension", "MONDO:0005044", "DISEASE"), ("pneumonia", "MONDO:0005249", "DISEASE"),
    ]
    phrases = core + phrases
    return build_phrase_automaton(phrases)


def annotate_text_locally(
    text: str,
    word_index: dict[str, list[tuple[str, str, str]]],
    record_id: str,
    source_dataset: str,
    source_record_id: str,
    conversation_id: str | None,
    patient_group_id: str | None,
    license_tier: str,
    data_origin: str,
    annotation_origin: str,
    split: str,
) -> tuple[dict[str, Any], dict[str, Any]]:
    spans = lf_dictionary_match(text, word_index)
    entities: list[dict[str, Any]] = []
    ctx_details: list[dict[str, Any]] = []
    conflicts = 0
    for idx, sp in enumerate(spans, start=1):
        ctx = analyze_span_context(text, sp.start, sp.end)
        if ctx["lf_conflict"]:
            conflicts += 1
        eid = f"e{idx}"
        entities.append({
            "entity_id": eid,
            "start": sp.start,
            "end": sp.end,
            "text": sp.text,
            "label": sp.label,
            "canonical_id": sp.canonical_id,
            "assertion": ctx["assertion"],
            "temporality": ctx["temporality"],
            "experiencer": ctx["experiencer"],
        })
        ctx_details.append({"entity_id": eid, **ctx})

    attrs, rels = extract_attributes_and_link(text, entities)
    rec = {
        "record_id": record_id,
        "source_dataset": source_dataset,
        "source_version": f"weak_lf_{LF_VERSION}",
        "source_record_id": source_record_id,
        "conversation_id": conversation_id,
        "patient_group_id": patient_group_id,
        "language": "en",
        "text": text,
        "entities": entities,
        "attributes": attrs,
        "relations": rels,
        "context_cues": ctx_details,
        "annotation_origin": annotation_origin,
        "annotation_confidence": round(spans[0].confidence, 2) if spans else None,
        "review_status": "UNREVIEWED_WEAK",
        "data_origin": data_origin,
        "license_tier": license_tier,
        "split": split,
    }
    stats = {"n_entities": len(entities), "n_attrs": len(attrs), "n_rels": len(rels), "conflicts": conflicts}
    return rec, stats
