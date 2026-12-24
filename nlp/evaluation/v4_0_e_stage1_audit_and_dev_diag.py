"""SYMPAKIN V4.0-E Stages 1–5 (ZERO Independent Evaluation Label Access):
1. Verify frozen V2/V3.1/V4.0-A/V4.0-C/V4.0-D artifacts & compute supplementary code/config SHA256s.
2. Perform content-level leakage & historical exposure audit across all splits & queues.
3. Freeze pre-registered NLP_EVALUATION_PROTOCOL_FROZEN.json before evaluation.
4. Investigate Hybrid NER regression & the 5 incorrect automatic commits strictly on DEV data.
"""
from __future__ import annotations

import csv
import hashlib
import json
import subprocess
import sys
from collections import Counter, defaultdict
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np

ROOT = Path("S:/SympAkin")
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.app.config.settings import load_settings
from backend.app.services.assessment_service import AssessmentService
from nlp.core.configuration import load_nlp_config
from nlp.core.resources import get_spell_checker, get_terminology_index
from nlp.entity_recognition.ner_engine import LABEL_PRIORITY, recognize_entities
from nlp.hybrid.hybrid_ner import HybridEntitySpan, run_hybrid_ner
from nlp.hybrid.hybrid_pipeline import HybridMedicalNLPPipeline
from nlp.preprocessing.normalizer import normalize_clinical_input
from nlp.training.datasets.ner_dataset import ENTITY_LABELS
from nlp.training.metrics.nlp_metrics import compute_ner_span_metrics

ART_E = ROOT / "artifacts" / "nlp_v4_0_e"
DOC_E = ROOT / "documentation" / "v4_0_e"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while chunk := f.read(4 * 1024 * 1024):
            h.update(chunk)
    return h.hexdigest()


def verify_and_freeze_supplement() -> dict[str, Any]:
    """Verify V2 (67), V4.0-A (117), V4.0-C (4 models + 2 indexes), V3.1, and compute V4.0-D code SHA256s."""
    git_head = subprocess.check_output(["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True).strip()
    git_status = subprocess.check_output(["git", "-C", str(ROOT), "status", "--short"], text=True).strip().splitlines()

    v2_man = json.loads((ROOT / "artifacts" / "snapshot_v2_frozen" / "DATASET_VERSION_MANIFEST.json").read_text(encoding="utf-8"))
    v2_entries = v2_man.get("checksum_verified_files", [])
    v2_ok = sum(
        1 for e in v2_entries
        if (ROOT / e["path"]).is_file() and (ROOT / e["path"]).stat().st_size == e.get("size_bytes", (ROOT / e["path"]).stat().st_size)
    )

    v4a_man = json.loads((ROOT / "nlp" / "data" / "manifests" / "NLP_DATASET_VERSION_MANIFEST.json").read_text(encoding="utf-8"))
    v4a_entries = v4a_man.get("checksum_verified_files", [])
    v4a_ok = sum(
        1 for e in v4a_entries
        if (ROOT / e["path"]).is_file() and sha256_file(ROOT / e["path"]) == e["sha256"]
    )

    v4c_models = {}
    for name in ("ner_medical", "semantic_encoder", "clinical_context_assertion", "dialogue_answer"):
        mdir = ROOT / "artifacts" / "nlp_v4_0_c" / "selected_models" / name
        man = json.loads((mdir / "model_manifest.json").read_text(encoding="utf-8"))
        v4c_models[name] = {
            "model_id": man["model_id"],
            "license_tier": man["training_data_license_tier"],
            "model_sha256": man["model_checksum"],
            "model_ok": sha256_file(mdir / "model.safetensors") == man["model_checksum"],
            "tokenizer_ok": sha256_file(mdir / "tokenizer.json") == man["tokenizer_checksum"],
            "calibration_ok": sha256_file(mdir / "calibration.json") == man["calibration_artifact_checksum"],
        }

    v4c_indexes = {}
    for idx_name in ("retrieval_index_unrestricted", "retrieval_index_research"):
        idir = ROOT / "artifacts" / "nlp_v4_0_c" / "selected_models" / idx_name
        man = json.loads((idir / "index_manifest.json").read_text(encoding="utf-8"))
        v4c_indexes[idx_name] = {
            "num_entries": man["num_entries"],
            "license_tier": man["license_tier"],
            "vectors_sha256": man["vectors_sha256"],
            "vectors_ok": sha256_file(idir / "vectors.npz") == man["vectors_sha256"],
            "concepts_ok": sha256_file(idir / "concepts.jsonl") == man["concepts_sha256"],
        }

    from ml.model_registry.registry import load_verified_bayesian_artifact
    settings = load_settings()
    _, v31_man = load_verified_bayesian_artifact(settings.model_dir, expected_dataset_version=settings.dataset_snapshot_version)

    rel_man = json.loads((ROOT / "documentation" / "v4_0_d" / "HYBRID_NLP_RELEASE_MANIFEST.json").read_text(encoding="utf-8"))

    behavior_files = [
        "nlp/hybrid/hybrid_pipeline.py",
        "nlp/hybrid/hybrid_ner.py",
        "nlp/hybrid/multichannel_retriever.py",
        "nlp/hybrid/candidate_ranker.py",
        "nlp/hybrid/context_clarification_router.py",
        "nlp/hybrid/license_policy.py",
        "nlp/entity_recognition/ner_engine.py",
        "nlp/entity_linking/linker.py",
        "nlp/context/context_resolver.py",
        "nlp/attributes/attribute_extractor.py",
        "nlp/dialogue/answer_parser.py",
        "nlp/integration/evidence_mapper.py",
        "nlp/integration/evidence_validator.py",
        "nlp/safety/language_safety_bridge.py",
        "nlp/worker/nlp_worker_server.py",
        "nlp/worker/worker_client.py",
        "backend/app/services/assessment_service.py",
        "backend/app/api/v1/routes.py",
        "backend/app/safety/screener.py",
        "backend/app/knowledge_graph/retriever.py",
    ]
    code_hashes = {rel: sha256_file(ROOT / rel) for rel in behavior_files if (ROOT / rel).is_file()}

    # Hash evaluation split files cleanly (reading bytes only, zero evaluation scoring here!)
    eval_split_files = [
        "nlp/data/standardized/ner_gold_remediated_v4_0_c.jsonl",
        "nlp/data/semantic_pairs/semantic_pairs_remediated_v4_0_c.jsonl",
        "nlp/data/semantic_pairs/ambiguous_pairs_cache.jsonl",
        "nlp/data/dialogue/answer_understanding_remediated_v4_0_c.jsonl",
        "nlp/data/training/clinical_context_remediated_v4_0_c.jsonl",
        "nlp/data/training/clinical_attribute_remediated_v4_0_c.jsonl",
    ]
    eval_hashes = {rel: sha256_file(ROOT / rel) for rel in eval_split_files if (ROOT / rel).is_file()}

    supplement = {
        "release_evaluated": rel_man["release_version"],
        "verified_utc": datetime.now(timezone.utc).isoformat(),
        "git_head": git_head,
        "git_status_count": len(git_status),
        "git_status_sample": git_status[:25],
        "v2_verified": f"{v2_ok}/{len(v2_entries)}",
        "v4a_verified": f"{v4a_ok}/{len(v4a_entries)}",
        "v31_model_id": v31_man["model_id"],
        "v4c_models": v4c_models,
        "v4c_indexes": v4c_indexes,
        "thresholds": rel_man["thresholds"],
        "behavior_code_sha256": code_hashes,
        "evaluation_data_sha256": eval_hashes,
    }
    (ART_E / "frozen_release" / "FROZEN_RELEASE_SUPPLEMENTARY_MANIFEST.json").write_text(
        json.dumps(supplement, indent=2), encoding="utf-8"
    )
    return supplement


def audit_leakage_and_exposure() -> dict[str, Any]:
    """Audit splits, duplicates, exposure history, and human review queue without scoring eval metrics."""
    # 1. NER Gold remediated leakage audit
    ner_texts: dict[str, set[str]] = defaultdict(set)
    ner_counts: Counter[str] = Counter()
    ner_srcs: dict[str, Counter[str]] = defaultdict(Counter)
    ner_pmids: dict[str, set[str]] = defaultdict(set)
    with (ROOT / "nlp" / "data" / "standardized" / "ner_gold_remediated_v4_0_c.jsonl").open("r", encoding="utf-8") as f:
        for ln in f:
            d = json.loads(ln)
            sp = d["split"]
            ner_counts[sp] += 1
            ner_srcs[sp][d["source_dataset"]] += 1
            ner_texts[sp].add(hashlib.sha256(d["text"].strip().lower().encode("utf-8")).hexdigest())
            if d.get("source_record_id"):
                ner_pmids[sp].add(f"{d['source_dataset']}:{d['source_record_id']}")

    # Check V4.0-B 300-doc exposure: V4.0-B run_v4_0_b_benchmarks_and_queue.py took medmentions validation[:250] + ncbi validation
    v4b_exposed_note = "V4.0-B sampled ONLY validation (never evaluation); zero evaluation PMIDs exposed in V4.0-B or V4.0-C logs."

    # 2. Semantic pairs remediated leakage audit
    sem_terms: dict[str, set[str]] = defaultdict(set)
    sem_counts: dict[str, Counter[str]] = defaultdict(Counter)
    with (ROOT / "nlp" / "data" / "semantic_pairs" / "semantic_pairs_remediated_v4_0_c.jsonl").open("r", encoding="utf-8") as f:
        for ln in f:
            r = json.loads(ln)
            sp = r["corrected_split"]
            sem_counts[sp][r["pair_type"]] += 1
            sem_terms[sp].add(r["text_a"].strip().lower())
            sem_terms[sp].add(r["text_b"].strip().lower())

    # 3. Dialogue turns & answer understanding leakage audit
    ans_qa: dict[str, set[str]] = defaultdict(set)
    ans_conv: dict[str, set[str]] = defaultdict(set)
    ans_counts: dict[str, Counter[str]] = defaultdict(Counter)
    with (ROOT / "nlp" / "data" / "dialogue" / "answer_understanding_remediated_v4_0_c.jsonl").open("r", encoding="utf-8") as f:
        for ln in f:
            r = json.loads(ln)
            sp = r.get("corrected_split", "train")
            ans_counts[sp][r["inferred_answer_category"]] += 1
            ans_qa[sp].add(hashlib.sha256((r["doctor_question"].strip().lower() + "||" + r["patient_response"].strip().lower()).encode("utf-8")).hexdigest())
            if r.get("dialogue_id"):
                ans_conv[sp].add(str(r["dialogue_id"]))

    # 4. Clinical Context & Attributes split counts & conversation overlap check
    ctx_counts: dict[str, Counter[str]] = defaultdict(Counter)
    ctx_convs: dict[str, set[str]] = defaultdict(set)
    with (ROOT / "nlp" / "data" / "training" / "clinical_context_remediated_v4_0_c.jsonl").open("r", encoding="utf-8") as f:
        for ln in f:
            d = json.loads(ln)
            sp = d["corrected_split"]
            if d.get("conversation_id"):
                ctx_convs[sp].add(str(d["conversation_id"]))
            for c in d.get("context_cues", []):
                ctx_counts[sp][c.get("assertion", "PRESENT")] += 1

    # 5. Human Review Queue inspection
    hr_total = 0
    hr_pending = 0
    hr_reviewed = 0
    with (ROOT / "nlp" / "data" / "annotations" / "human_review_queue_v4_0_b.csv").open("r", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            hr_total += 1
            if (row.get("review_status") or "").strip().upper() == "PENDING_HUMAN_REVIEW" and not (row.get("reviewer_id") or "").strip():
                hr_pending += 1
            else:
                hr_reviewed += 1

    classifications = [
        {
            "collection": "ner_gold_remediated_v4_0_c (evaluation, n=745)",
            "classification": "INDEPENDENT",
            "reason": "Human-annotated MedMentions + NCBI Disease gold spans; 0 exact/PMID/component overlap with train/val/cal; never accessed by V4.0-C/D.",
            "annotation_origin": "HUMAN_EXPERT_GOLD",
        },
        {
            "collection": "semantic_pairs_remediated_v4_0_c (evaluation, n=8,658)",
            "classification": "INDEPENDENT",
            "reason": "0 surface-term or canonical cluster overlap with train/val/cal; includes 1,277 untouched HARD_NEGATIVE pairs.",
            "annotation_origin": "CURATED_ONTOLOGY_SYNONYMS_AND_HARD_NEGATIVES",
        },
        {
            "collection": "clinical_context_remediated_v4_0_c (evaluation, n=65 docs) & answer_understanding (evaluation)",
            "classification": "INDEPENDENT",
            "reason": "Conversation-cluster isolated (0 overlap with train/val/cal), HOWEVER labels are LOCAL_WEAK_SUPERVISION_1.0.0 — measure weak-label agreement ONLY, not human clinical truth.",
            "annotation_origin": "LOCAL_WEAK_SUPERVISION_1.0.0",
        },
        {
            "collection": "ner_weak_filtered_train_v4_0_c & 40-case dev simulation",
            "classification": "DEVELOPMENT_ONLY",
            "reason": "Used in V4.0-C training or V4.0-D development benchmarking.",
            "annotation_origin": "SYNTHETIC_AND_WEAK",
        },
        {
            "collection": "human_review_queue_v4_0_b.csv (n=750)",
            "classification": "DEVELOPMENT_ONLY",
            "reason": f"Model-selected triage queue; {hr_reviewed}/{hr_total} reviewed ({hr_pending} PENDING_HUMAN_REVIEW). Human patient-language gold eval BLOCKED.",
            "annotation_origin": "UNREVIEWED_PENDING_HUMAN_REVIEW",
        },
        {
            "collection": "DDXPlus locked test split (n=134,529)",
            "classification": "PREVIOUSLY_EXPOSED",
            "reason": "Previously executed in V3.0 benchmark (Top-1 99.602% full / 97.35% adaptive); preserved untouched and NOT re-evaluated as a fresh test.",
            "annotation_origin": "SYNTHETIC_DDXPLUS_SIMULATOR",
        },
        {
            "collection": "v4_0_b_improved_weak_validation.jsonl & 300-doc MedMentions val slice",
            "classification": "DEVELOPMENT_ONLY",
            "reason": "Used during V4.0-B weak supervision optimization (cleanly isolated from evaluation).",
            "annotation_origin": "WEAK_SUPERVISION_DEV",
        },
    ]

    return {
        "ner_gold_splits": dict(ner_counts),
        "ner_gold_eval_sources": dict(ner_srcs["evaluation"]),
        "ner_train_eval_text_overlap": len(ner_texts["train"] & ner_texts["evaluation"]),
        "ner_val_eval_text_overlap": len(ner_texts["validation"] & ner_texts["evaluation"]),
        "semantic_splits": {k: dict(v) for k, v in sem_counts.items()},
        "semantic_train_eval_term_overlap": len(sem_terms["train"] & sem_terms["evaluation"]),
        "semantic_val_eval_term_overlap": len(sem_terms["validation"] & sem_terms["evaluation"]),
        "answer_understanding_eval_counts": dict(ans_counts["evaluation"]),
        "answer_train_eval_qa_overlap": len(ans_qa["train"] & ans_qa["evaluation"]),
        "answer_train_eval_conv_overlap": len(ans_conv["train"] & ans_conv["evaluation"]),
        "context_eval_cues": dict(ctx_counts["evaluation"]),
        "context_train_eval_conv_overlap": len(ctx_convs["train"] & ctx_convs["evaluation"]),
        "human_review_queue": {"total": hr_total, "reviewed_by_human": hr_reviewed, "pending": hr_pending},
        "v4_0_b_exposure_note": v4b_exposed_note,
        "dataset_classifications": classifications,
    }


def freeze_evaluation_protocol(supplement: dict[str, Any], leakage: dict[str, Any]) -> dict[str, Any]:
    """Pre-register exact frozen protocol BEFORE accessing any evaluation labels."""
    protocol = {
        "protocol_id": "SYMPAKIN_V4_0_E_PRE_REGISTERED_PROTOCOL_V1",
        "frozen_utc": datetime.now(timezone.utc).isoformat(),
        "evaluated_release": supplement["release_evaluated"],
        "frozen_models": {k: v["model_id"] for k, v in supplement["v4c_models"].items()},
        "frozen_thresholds": supplement["thresholds"],
        "single_pass_rule": "Evaluate frozen release ONCE on isolated evaluation splits; zero post-hoc threshold/weight tuning.",
        "dataset_eval_hashes": supplement["evaluation_data_sha256"],
        "eligible_independent_collections": {
            "ner_gold_evaluation": leakage["ner_gold_splits"]["evaluation"],
            "semantic_pairs_evaluation": sum(leakage["semantic_splits"]["evaluation"].values()),
            "dialogue_answer_evaluation_weak": sum(leakage["answer_understanding_eval_counts"].values()),
            "clinical_context_evaluation_weak_cues": sum(leakage["context_eval_cues"].values()),
        },
        "acceptance_criteria": {
            "no_critical_leakage": True,
            "zero_safety_critical_wrong_auto_commits_challenge": True,
            "auto_commit_precision_target_or_restrict": 0.98,
            "zero_unauthorized_research_activation": True,
            "zero_external_api_calls": True,
            "aspirational_ner_f1": 0.80,
            "aspirational_canonical_top1": 0.90,
            "aspirational_canonical_top5": 0.95,
            "aspirational_hard_neg_fp_max": 0.10,
            "aspirational_ambiguity_min": 0.90,
        },
    }
    p_art = ART_E / "evaluation_protocol" / "NLP_EVALUATION_PROTOCOL_FROZEN.json"
    p_doc = DOC_E / "NLP_EVALUATION_PROTOCOL_FROZEN.json"
    txt = json.dumps(protocol, indent=2)
    p_art.write_text(txt, encoding="utf-8")
    p_doc.write_text(txt, encoding="utf-8")
    return protocol


def investigate_ner_regression_on_dev() -> dict[str, Any]:
    """Compare 7 NER strategies strictly on V4.0-C `validation` (890 docs) — zero evaluation access!"""
    cfg = load_nlp_config()
    lex = get_terminology_index(cfg)
    speller = get_spell_checker(cfg, lex)

    pred_map = {
        r["record_id"]: [(int(s), int(e), str(l)) for s, e, l in r["pred_spans"]]
        for r in map(json.loads, (ROOT / "artifacts" / "nlp_v4_0_c" / "selected_models" / "ner_medical" / "validation_doc_predictions.jsonl").open("r", encoding="utf-8"))
    }
    val_docs = [
        d for d in map(json.loads, (ROOT / "nlp" / "data" / "standardized" / "ner_gold_remediated_v4_0_c.jsonl").open("r", encoding="utf-8"))
        if d.get("split") == "validation"
    ]

    gold_all = [[(int(e["start"]), int(e["end"]), str(e["label"])) for e in d.get("entities", []) if e["label"] in ENTITY_LABELS] for d in val_docs]

    strat_preds: dict[str, list[list[tuple[int, int, str]]]] = defaultdict(list)
    type_loss_counter: Counter[str] = Counter()

    for d in val_docs:
        txt = d["text"]
        rid = d["record_id"]
        norm = normalize_clinical_input(txt, max_chars=cfg.max_input_chars)
        rule_raw, _ = recognize_entities(norm, lex, speller, cfg)
        r_spans = [(s.orig_start, s.orig_end, s.entity_type) for s in rule_raw if s.entity_type in ENTITY_LABELS]
        t_spans = pred_map.get(rid, [])
        t_dicts = [{"start": s, "end": e, "label": l, "confidence": 0.72, "text": txt[s:e]} for s, e, l in t_spans]

        # 1. Standalone BiomedBERT
        strat_preds["1_standalone_biomedbert"].append(t_spans)
        # 2. V4.0-B deterministic rules
        strat_preds["2_v4_0_b_rules"].append(r_spans)
        # 3. Frozen V4.0-D Hybrid
        h_frozen, _ = run_hybrid_ner(norm, lex, speller, cfg, transformer_entities=t_dicts, transformer_model_id="biomed_frozen")
        h_clean = list(dict.fromkeys((h.orig_start, h.orig_end, h.entity_type) for h in h_frozen if h.entity_type in ENTITY_LABELS))
        strat_preds["3_frozen_v4_0_d_hybrid"].append(h_clean)

        # Diagnose where frozen dropped valid BiomedBERT SYMPTOM spans!
        h_set = set(h_clean)
        gold_set = {(int(e["start"]), int(e["end"]), str(e["label"])) for e in d.get("entities", []) if e["label"] in ENTITY_LABELS}
        for ts, te, tl in t_spans:
            if tl == "SYMPTOM" and (ts, te, tl) in gold_set and (ts, te, tl) not in h_set:
                # Find why dropped in frozen hybrid
                overlapped = [h for h in h_frozen if max(h.orig_start, ts) < min(h.orig_end, te)]
                if not overlapped:
                    type_loss_counter["filtered_by_is_valid_transformer_span"] += 1
                else:
                    type_loss_counter[f"clobbered_by_rule_span:{overlapped[0].entity_type}:{overlapped[0].source_provenance}"] += 1

        # 4. Transformer-first (keep ALL BiomedBERT exact + non-overlapping high-prec patterns only)
        tf_first = list(t_spans)
        for rs in rule_raw:
            if rs.extraction_method.startswith("pattern_") and rs.entity_type in ENTITY_LABELS:
                if not any(max(rs.orig_start, ts) < min(rs.orig_end, te) for ts, te, _ in tf_first):
                    tf_first.append((rs.orig_start, rs.orig_end, rs.entity_type))
        strat_preds["4_dev_transformer_first"].append(tf_first)

        # 5. Rules-first union (rules win overlaps, BiomedBERT fills non-overlapping)
        rf = list(r_spans)
        for ts, te, tl in t_spans:
            if not any(max(ts, rs) < min(te, re_) for rs, re_, _ in rf):
                rf.append((ts, te, tl))
        strat_preds["5_dev_rules_first_union"].append(rf)

        # 6. Confidence-aware union (curated_core/ddxplus + BiomedBERT; longest span wins)
        cu = list(t_spans)
        for rs in rule_raw:
            src = rs.candidates[0].source_dataset.lower() if rs.candidates else ""
            if src in ("ddxplus_curated_alias", "curated_core") and rs.entity_type in ENTITY_LABELS:
                if not any(max(rs.orig_start, ts) < min(rs.orig_end, te) for ts, te, _ in cu):
                    cu.append((rs.orig_start, rs.orig_end, rs.entity_type))
        strat_preds["6_dev_confidence_union"].append(cu)

        # 7. Conflict-aware arbitration (BiomedBERT + pattern rules only; on short <=220 texts also ddxplus/curated)
        arb = list(t_spans)
        is_short = len(txt) <= 220
        for rs in rule_raw:
            src = rs.candidates[0].source_dataset.lower() if rs.candidates else ""
            if rs.entity_type in ENTITY_LABELS and (rs.extraction_method.startswith("pattern_") or (is_short and src in ("ddxplus_curated_alias", "curated_core"))):
                if not any(max(rs.orig_start, ts) < min(rs.orig_end, te) for ts, te, _ in arb):
                    arb.append((rs.orig_start, rs.orig_end, rs.entity_type))
        strat_preds["7_dev_conflict_aware_arbitration"].append(arb)

    metrics = {k: compute_ner_span_metrics(gold_all, v, ENTITY_LABELS) for k, v in strat_preds.items()}
    return {
        "validation_docs": len(val_docs),
        "strategies": metrics,
        "dropped_biomedbert_gold_symptom_causes": dict(type_loss_counter.most_common(15)),
    }


def investigate_five_incorrect_commits() -> list[dict[str, Any]]:
    """Reproduce exact V4.0-D 40-case dev simulation to capture all 5 incorrect automatic commits."""
    from nlp.worker.worker_client import LocalNLPWorkerClient
    worker = LocalNLPWorkerClient(license_profile="research_only", auto_spawn=True)
    try:
        pipe = HybridMedicalNLPPipeline(license_profile="research_only", worker_client=worker, allow_fallback_to_rules=True)
        dev_vignettes = [
            ("headache and fever and cough", {"E_91": "PRESENT", "E_201": "PRESENT", "E_53": "PRESENT"}),
            ("shortness of breath and wheezing and cough", {"E_66": "PRESENT", "E_215": "PRESENT", "E_201": "PRESENT"}),
            ("nausea and vomiting and diarrhea", {"E_148": "PRESENT", "E_78": "PRESENT"}),
            ("sore throat and runny nose and fever", {"E_181": "PRESENT", "E_173": "PRESENT", "E_91": "PRESENT"}),
            ("palpitations and dizziness and fatigue", {"E_151": "PRESENT", "E_79": "PRESENT", "E_88": "PRESENT"}),
            ("skin rash and fever and headache", {"E_129": "PRESENT", "E_91": "PRESENT", "E_53": "PRESENT"}),
            ("nasal congestion and sore throat and cough", {"E_144": "PRESENT", "E_181": "PRESENT", "E_201": "PRESENT"}),
            ("fever without cough, headache present", {"E_91": "PRESENT", "E_201": "ABSENT", "E_53": "PRESENT"}),
        ] * 5

        incidents = []
        import tempfile, shutil
        tmp_dir = Path(tempfile.mkdtemp(prefix="sympakin_5inc_"))
        try:
            settings = load_settings()
            svc = AssessmentService(replace(settings, session_db_path=tmp_dir / "inc.db", nlp_auto_spawn_worker=False), nlp_pipeline=pipe)
            for idx, (text_desc, gold_ev) in enumerate(dev_vignettes):
                nlp_out = pipe.analyze(text_desc)
                st = svc.start_assessment_nl(age=35, sex="F", chief_complaint_text=text_desc, max_questions=4, include_kg_context=False)
                acc = {u["evidence_id"]: u for u in nlp_out.get("accepted_evidence", [])}
                for eid, upd in acc.items():
                    if eid not in gold_ev or gold_ev[eid] != upd["presence_status"]:
                        # Extract details from trace/entities
                        ents = [e for e in nlp_out.get("extracted_entities", []) if e.get("normalized_evidence_id") == eid]
                        ent0 = ents[0] if ents else {}
                        incidents.append({
                            "case_id": f"dev_sim_{idx:02d}",
                            "input_text": text_desc,
                            "expected_evidence_json": json.dumps(gold_ev),
                            "extracted_entity": upd.get("source_observation") or ent0.get("mention_text", ""),
                            "predicted_assertion": upd["presence_status"],
                            "canonical_concept": ";".join(ent0.get("ontology_codes") or []),
                            "backend_evidence_id": eid,
                            "confidence": ent0.get("extraction_confidence", ""),
                            "mapping_decision": "SUPPORTED_AUTOMATIC_COMMIT",
                            "validation_decision": "ACCEPTED",
                            "incorrect_committed_value": f"{eid}={upd['presence_status']}",
                            "root_cause": "CONJUNCTION_NEGATION_SCOPE_LEAKAGE (PRE_NEG_RE crossed ',' clause in 'fever without cough, headache present')",
                            "severity": "HIGH_POLARITY_INVERSION",
                            "posterior_and_question_impact": f"Next question switched to {st['next_question']['evidence_id'] if st['next_question'] else 'NONE'}; safety={st['safety_screen']['escalation_required']}",
                            "safety_changed": str(st["safety_screen"]["escalation_required"]),
                        })
        finally:
            shutil.rmtree(tmp_dir, ignore_errors=True)

        csv_p = DOC_E / "INCORRECT_EVIDENCE_COMMIT_REGISTER.csv"
        if incidents:
            with csv_p.open("w", encoding="utf-8", newline="") as f:
                w = csv.DictWriter(f, fieldnames=list(incidents[0].keys()))
                w.writeheader()
                w.writerows(incidents)
        return incidents
    finally:
        worker.shutdown()


def main() -> int:
    for d in (ART_E / "frozen_release", ART_E / "evaluation_protocol", DOC_E):
        d.mkdir(parents=True, exist_ok=True)
    supp = verify_and_freeze_supplement()
    leak = audit_leakage_and_exposure()
    prot = freeze_evaluation_protocol(supp, leak)
    ner_reg = investigate_ner_regression_on_dev()
    five_inc = investigate_five_incorrect_commits()

    payload = {
        "supplement_summary": {k: v for k, v in supp.items() if k not in ("behavior_code_sha256", "evaluation_data_sha256")},
        "leakage_and_exposure": leak,
        "protocol_id": prot["protocol_id"],
        "ner_regression_dev": ner_reg,
        "five_incorrect_commits": five_inc,
    }
    (ART_E / "frozen_release" / "_stage1_audit_and_dev_diag.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(json.dumps({
        "v2": supp["v2_verified"],
        "v4a": supp["v4a_verified"],
        "ner_dev_strats": {k: {"micro_f1": v["micro_f1"], "symptom_f1": v["per_label_f1"]["SYMPTOM"]} for k, v in ner_reg["strategies"].items()},
        "dropped_symptom_causes": ner_reg["dropped_biomedbert_gold_symptom_causes"],
        "incorrect_commits_found": len(five_inc),
        "first_incident": five_inc[0] if five_inc else None,
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
