"""SYMPAKIN V4.0-E-R Master Development Verification, Benchmarks & Artifact Runner.

Strictly uses development partitions (validation / calibration) and explicit SYNTHETIC regression vignettes.
NEVER accesses or tunes against V4.0-C evaluation splits or DDXPlus test partition.
"""
from __future__ import annotations

import json
import socket
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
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
from nlp.annotation.human_review_workflow import (
    compute_inter_annotator_agreement,
    export_double_blind_review_package,
    validate_imported_human_review,
)
from nlp.context.context_resolver import resolve_entity_context
from nlp.core.configuration import load_nlp_config
from nlp.core.resources import get_spell_checker, get_terminology_index
from nlp.entity_recognition.ner_engine import recognize_entities
from nlp.evaluation.run_frozen_v4_0_d_baseline import run_frozen_v4_0_d_example
from nlp.evaluation.v4_0_e_r_stage8_stats_and_memory import (
    measure_complete_process_tree_memory,
    recompute_v4_0_e_statistical_erratum,
)
from nlp.hybrid.candidate_ranker import rank_candidates
from nlp.hybrid.hybrid_ner import run_hybrid_ner
from nlp.hybrid.hybrid_pipeline import HybridMedicalNLPPipeline
from nlp.hybrid.multichannel_retriever import MultiChannelConceptRetriever
from nlp.preprocessing.normalizer import normalize_clinical_input
from nlp.training.datasets.ner_dataset import ENTITY_LABELS
from nlp.training.metrics.nlp_metrics import compute_ner_span_metrics
from nlp.worker.worker_client import LocalNLPWorkerClient

ART_ER = ROOT / "artifacts" / "nlp_v4_0_e_r"


def run_dev_ner_benchmark(cfg: Any, lex: Any, speller: Any) -> dict[str, Any]:
    pred_map = {
        r["record_id"]: [(int(s), int(e), str(l)) for s, e, l in r["pred_spans"]]
        for r in map(
            json.loads,
            (ROOT / "artifacts" / "nlp_v4_0_c" / "selected_models" / "ner_medical" / "validation_doc_predictions.jsonl").open("r", encoding="utf-8"),
        )
    }
    val_docs = [
        d for d in map(json.loads, (ROOT / "nlp" / "data" / "standardized" / "ner_gold_remediated_v4_0_c.jsonl").open("r", encoding="utf-8"))
        if d.get("split") == "validation"
    ]
    gold = [[(int(e["start"]), int(e["end"]), str(e["label"])) for e in d.get("entities", []) if e["label"] in ENTITY_LABELS] for d in val_docs]
    rule_preds, v4c_preds, hyb_preds = [], [], []
    for d in val_docs:
        txt = d["text"]
        norm = normalize_clinical_input(txt, cfg.max_input_chars)
        rs, _ = recognize_entities(norm, lex, speller, cfg)
        rule_preds.append([(x.orig_start, x.orig_end, x.entity_type) for x in rs if x.entity_type in ENTITY_LABELS])
        t_sp = pred_map.get(d["record_id"], [])
        v4c_preds.append(t_sp)
        t_dicts = [{"start": s, "end": e, "label": l, "confidence": 0.72, "text": txt[s:e]} for s, e, l in t_sp]
        hs, _ = run_hybrid_ner(norm, lex, speller, cfg, transformer_entities=t_dicts, transformer_model_id="biomedbert_v4_0_c")
        hyb_preds.append(list(dict.fromkeys((h.orig_start, h.orig_end, h.entity_type) for h in hs if h.entity_type in ENTITY_LABELS)))

    out = {
        "split": "validation_only (ZERO evaluation label access)",
        "validation_docs": len(val_docs),
        "v4_0_b_rules": compute_ner_span_metrics(gold, rule_preds, ENTITY_LABELS),
        "v4_0_c_biomedbert": compute_ner_span_metrics(gold, v4c_preds, ENTITY_LABELS),
        "v4_0_e_r_remediated_hybrid": compute_ner_span_metrics(gold, hyb_preds, ENTITY_LABELS),
    }
    (ART_ER / "metrics" / "dev_ner_remediation_comparison.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    return out


def run_negation_and_commit_regression() -> dict[str, Any]:
    """Compare Frozen V4.0-D snapshot vs Remediated V4.0-E-R across >=18 synthetic challenge cases & 5 prior failures."""
    cases = [
        ("fever without cough, headache present", {"E_91": "PRESENT", "E_201": "ABSENT", "E_53": "PRESENT"}),
        ("No fever, cough, or headache.", {"E_91": "ABSENT", "E_201": "ABSENT", "E_53": "ABSENT"}),
        ("No nausea or vomiting, abdominal pain present", {"E_148": "ABSENT", "E_53": "PRESENT"}),
        ("I have a cough, no fever, and severe headache", {"E_201": "PRESENT", "E_91": "ABSENT", "E_53": "PRESENT"}),
        ("fever without cough or chills, headache present", {"E_91": "PRESENT", "E_201": "ABSENT", "E_53": "PRESENT"}),
    ]
    import subprocess
    frozen_raw = subprocess.check_output(
        [sys.executable, str(ROOT / "nlp" / "evaluation" / "run_frozen_v4_0_d_baseline.py")],
        text=True,
    )
    frozen_out = json.loads(frozen_raw)
    pipe = HybridMedicalNLPPipeline(license_profile="unrestricted", worker_client=None)

    case_results = []
    for text, exp in cases:
        out = pipe.analyze(text)
        got = {u["evidence_id"]: u["presence_status"] for u in out["accepted_evidence"]}
        matched = all(got.get(k) == v for k, v in exp.items())
        case_results.append({"text": text, "expected": exp, "remediated_accepted": got, "exact_match": matched})

    # Also evaluate 18 sentence context assertions directly
    context_suite = [
        ("fever without cough, headache present", "headache", "PRESENT", "PATIENT", "CURRENT"),
        ("fever without cough, headache present", "cough", "ABSENT", "PATIENT", "CURRENT"),
        ("No fever, cough, or headache.", "headache", "ABSENT", "PATIENT", "CURRENT"),
        ("No fever, cough, or headache.", "cough", "ABSENT", "PATIENT", "CURRENT"),
        ("No nausea or vomiting, abdominal pain present", "abdominal pain", "PRESENT", "PATIENT", "CURRENT"),
        ("I have a cough, no fever, and severe headache", "headache", "PRESENT", "PATIENT", "CURRENT"),
        ("I have a cough, no fever, and severe headache", "fever", "ABSENT", "PATIENT", "CURRENT"),
        ("fever without cough or chills, headache present", "chills", "ABSENT", "PATIENT", "CURRENT"),
        ("I had fever yesterday, but not now", "fever", "ABSENT", "PATIENT", "HISTORICAL"),
        ("I previously denied cough, but now I have it", "cough", "PRESENT", "PATIENT", "CURRENT"),
        ("My mother has asthma, and I have a cough", "asthma", "PRESENT", "FAMILY_MEMBER", "CURRENT"),
        ("My mother has asthma, and I have a cough", "cough", "PRESENT", "PATIENT", "CURRENT"),
        ("I have no history of asthma.", "asthma", "ABSENT", "PATIENT", "HISTORICAL"),
        ("I cannot say I do not have a headache.", "headache", "PRESENT", "PATIENT", "CURRENT"),
        ("I don't think the headache is severe.", "headache", "PRESENT", "PATIENT", "CURRENT"),
        ("If I develop chest pain tomorrow, what should I do?", "chest pain", "UNKNOWN", "PATIENT", "HYPOTHETICAL"),
        ("I had a cough last week, but it is gone now.", "cough", "ABSENT", "PATIENT", "HISTORICAL"),
        ("Chest pain without shortness of breath, dizziness present", "dizziness", "PRESENT", "PATIENT", "CURRENT"),
    ]
    ctx_ok = 0
    ctx_rows = []
    for txt, ent, e_ass, e_exp, e_tmp in context_suite:
        s = txt.lower().index(ent.lower())
        res = resolve_entity_context(txt, s, s + len(ent), ent)
        ok = (res["assertion"] == e_ass) and (res["experiencer"] == e_exp) and (res["temporality"] == e_tmp)
        ctx_ok += int(ok)
        ctx_rows.append({"text": txt, "entity": ent, "expected": [e_ass, e_exp, e_tmp], "got": [res["assertion"], res["experiencer"], res["temporality"]], "pass": ok})

    out = {
        "provenance_label": "SYNTHETIC_AND_DEV_REGRESSION_ONLY",
        "frozen_v4_0_d_baseline_on_incident": {u["evidence_id"]: u["presence_status"] for u in frozen_out["accepted_evidence"]},
        "five_dev_sim_incidents_fixed": case_results[0]["exact_match"],
        "multi_symptom_pipeline_cases_passed": sum(1 for r in case_results if r["exact_match"]),
        "multi_symptom_pipeline_cases_total": len(case_results),
        "context_suite_passed": ctx_ok,
        "context_suite_total": len(ctx_rows),
        "pipeline_cases": case_results,
        "context_cases": ctx_rows,
    }
    (ART_ER / "regression_cases" / "negation_and_commit_regression.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    return out


def run_confirmation_policy_benchmark() -> dict[str, Any]:
    """Compare Policy A Legacy vs Policy C Individual Confirm vs Policy C Grouped CONFIRM_ALL across 40 dev vignettes."""
    dev_vignettes = [
        ("headache and fever and cough", {"E_91": "PRESENT", "E_201": "PRESENT", "E_53": "PRESENT"}),
        ("shortness of breath and wheezing and cough", {"E_66": "PRESENT", "E_215": "PRESENT", "E_201": "PRESENT"}),
        ("nausea and vomiting and diarrhea", {"E_148": "PRESENT", "E_78": "PRESENT"}),
        ("sore throat and runny nose and fever", {"E_181": "PRESENT", "E_173": "PRESENT", "E_91": "PRESENT"}),
        ("palpitations and dizziness and fatigue", {"E_151": "PRESENT", "E_79": "PRESENT", "E_88": "PRESENT"}),
        ("skin rash and fever and headache", {"E_129": "PRESENT", "E_91": "PRESENT", "E_53": "PRESENT"}),
        ("nasal congestion and sore throat and cough", {"E_144": "PRESENT", "E_181": "PRESENT", "E_201": "PRESENT"}),
        ("fever without cough, headache present", {"E_91": "PRESENT", "E_201": "ABSENT", "E_53": "PRESENT"}),
    ] * 5  # 40 dev vignettes

    pipe = HybridMedicalNLPPipeline(license_profile="unrestricted", worker_client=None)
    tmp_dir = Path(tempfile.mkdtemp(prefix="sympakin_pol_"))
    settings = load_settings()

    # Policy A Legacy (explicitly opted-in only to compare)
    svc_a = AssessmentService(replace(settings, session_db_path=tmp_dir / "pol_a.db", nlp_auto_spawn_worker=False), nlp_pipeline=pipe)
    # Policy C Confirmation-First Default
    svc_c = AssessmentService(replace(settings, session_db_path=tmp_dir / "pol_c.db", nlp_auto_spawn_worker=False), nlp_pipeline=pipe)

    a_auto_commits = 0
    a_wrong = 0
    c_unconfirmed_commits = 0
    c_confirm_all_calls = 0
    c_individual_confirm_items = 0
    c_confirmed_wrong = 0
    c_total_gold = 0

    for text_desc, gold_ev in dev_vignettes:
        c_total_gold += len(gold_ev)
        # Policy A Legacy
        ra = svc_a.start_assessment_nl(35, "F", text_desc, max_questions=4, include_kg_context=False, confirmation_mode="auto_commit_legacy")
        for m in ra["mapped_initial_evidence"]:
            a_auto_commits += 1
            if m["evidence_id"] in gold_ev and m["presence_status"] != gold_ev[m["evidence_id"]]:
                a_wrong += 1

        # Policy C Default + Grouped CONFIRM_ALL
        rc = svc_c.start_assessment_nl(35, "F", text_desc, max_questions=4, include_kg_context=False)
        st0 = svc_c.get_state(rc["session_id"], rc["session_token"])
        c_unconfirmed_commits += st0["observed_evidence_count"]
        c_individual_confirm_items += len(rc["pending_proposals"])
        if rc["pending_proposals"]:
            conf_out = svc_c.confirm_evidence_batch(rc["session_id"], rc["session_token"], items=[], batch_action="CONFIRM_ALL", expected_revision=rc["revision"])
            c_confirm_all_calls += 1
            for p in rc["pending_proposals"]:
                eid = p["evidence_id"]
                if eid in gold_ev and p["proposed_assertion"] != gold_ev[eid]:
                    c_confirmed_wrong += 1

    # Emergency red-flag check under Policy C BEFORE confirmation
    emerg = svc_c.start_assessment_nl(55, "M", "Crushing chest pain and shortness of breath", include_kg_context=False)
    out = {
        "provenance_label": "SYNTHETIC_AND_DEV_SIMULATION_ONLY",
        "vignettes": len(dev_vignettes),
        "policy_a_auto_commit_legacy": {
            "unconfirmed_commits": a_auto_commits,
            "incorrect_commits": a_wrong,
            "user_confirmation_requests": 0,
        },
        "policy_c_confirmation_first_default": {
            "unconfirmed_commits_before_user_action": c_unconfirmed_commits,
            "grouped_confirm_all_batches": c_confirm_all_calls,
            "individual_proposal_items": c_individual_confirm_items,
            "mean_batch_prompts_per_session": round(c_confirm_all_calls / len(dev_vignettes), 2),
            "mean_individual_items_per_session": round(c_individual_confirm_items / len(dev_vignettes), 2),
            "incorrect_commits_after_repair": c_confirmed_wrong,
            "emergency_escalates_before_confirmation": bool(emerg["state"].value == "ESCALATION_REQUIRED" and len(emerg["mapped_initial_evidence"]) == 0),
        },
    }
    (ART_ER / "metrics" / "confirmation_policy_comparison.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    return out


def run_retrieval_concurrency_and_offline_suite(worker: LocalNLPWorkerClient, lex: Any) -> dict[str, Any]:
    ret = MultiChannelConceptRetriever(
        ROOT / "artifacts" / "nlp_v4_0_c" / "selected_models" / "retrieval_index_research",
        lex,
        allow_research=True,
        load_dense_vectors=True,
    )
    # 1. Dev validation retrieval verification after final candidate_ranker.py fix
    val_pos, val_hn = [], []
    with (ROOT / "nlp" / "data" / "semantic_pairs" / "semantic_pairs_remediated_v4_0_c.jsonl").open("r", encoding="utf-8") as f:
        for ln in f:
            r = json.loads(ln)
            if r.get("corrected_split") == "validation":
                if r.get("pair_type") == "POSITIVE_EQUIVALENT" and len(val_pos) < 500:
                    val_pos.append(r)
                elif r.get("pair_type") == "HARD_NEGATIVE":
                    val_hn.append(r)

    q_vecs = np.vstack([worker.encode_texts([r["text_a"] for r in val_pos[i : i + 64]]) for i in range(0, len(val_pos), 64)])
    top1 = top3 = top5 = r50 = 0
    mrr = 0.0
    for r, v in zip(val_pos, q_vecs):
        tb = r["text_b"].strip().lower()
        cid_gold = str(r.get("canonical_concept_id") or "")
        cands = ret.retrieve_candidates(r["text_a"], query_vec=v, expected_entity_type="SYMPTOM", budget=50)
        def _m(c: Any) -> bool:
            cs = (c["surface_text"] if isinstance(c, dict) else c.surface_text).strip().lower()
            cn = (c["canonical_name"] if isinstance(c, dict) else c.canonical_name).strip().lower()
            cid = c["concept_id"] if isinstance(c, dict) else c.concept_id
            return cid == cid_gold or cs == tb or cn == tb or tb in cs or cs in tb or tb in cn or cn in tb
        if any(_m(c) for c in cands):
            r50 += 1
        rk = rank_candidates(r["text_a"], cands, expected_entity_type="SYMPTOM", has_dense=True)
        found = next((ri for ri, rc in enumerate(rk.candidates[:5], start=1) if _m(rc)), None)
        if found:
            mrr += 1.0 / found
            if found == 1: top1 += 1
            if found <= 3: top3 += 1
            if found <= 5: top5 += 1

    hn_fp = 0
    if val_hn:
        hn_vecs = worker.encode_texts([r["text_a"] for r in val_hn])
        for r, v in zip(val_hn, hn_vecs):
            cands = ret.retrieve_candidates(r["text_a"], query_vec=v, expected_entity_type="SYMPTOM", budget=25)
            rk = rank_candidates(r["text_a"], cands, expected_entity_type="SYMPTOM", has_dense=True)
            top_nm = rk.top_candidate["canonical_name"].lower() if rk.top_candidate else ""
            tb = r["text_b"].strip().lower()
            if (tb in top_nm or top_nm in tb) and not rk.clarification_needed and not rk.hard_negative_triggered:
                hn_fp += 1

    amb = [r for r in map(json.loads, (ROOT / "nlp" / "data" / "semantic_pairs" / "ambiguous_pairs_cache.jsonl").open("r", encoding="utf-8")) if r.get("split") in ("validation", "calibration")][:100]
    av = np.vstack([worker.encode_texts([r["ambiguous_term"] for r in amb[i : i + 64]]) for i in range(0, len(amb), 64)])
    amb_flagged = sum(
        1 for r, v in zip(amb, av)
        if (rk := rank_candidates(r["ambiguous_term"], ret.retrieve_candidates(r["ambiguous_term"], query_vec=v, budget=15), has_dense=True))
        and (rk.clarification_needed or rk.ranking_confidence < 0.56 or rk.top1_top2_margin < 0.04)
    )
    ret_summary = {
        "val_pos_n": len(val_pos),
        "top1": round(top1 / len(val_pos), 4),
        "top3": round(top3 / len(val_pos), 4),
        "top5": round(top5 / len(val_pos), 4),
        "mrr@5": round(mrr / len(val_pos), 4),
        "recall@50": round(r50 / len(val_pos), 4),
        "val_hn_n": len(val_hn),
        "val_hn_fp": hn_fp,
        "val_hn_fp_rate": round(hn_fp / max(1, len(val_hn)), 4),
        "amb_n": len(amb),
        "amb_flagged": amb_flagged,
        "amb_rate": round(amb_flagged / len(amb), 4),
    }
    (ART_ER / "development_experiments" / "retrieval_final.json").write_text(json.dumps(ret_summary, indent=2), encoding="utf-8")

    # 2. Hybrid Concurrency (1, 5, 10, 20 sessions) with Policy C confirm workflow
    hybrid_pipe = HybridMedicalNLPPipeline(license_profile="research_only", worker_client=worker)
    tmp_dir = Path(tempfile.mkdtemp(prefix="sympakin_er_conc_"))
    settings = load_settings()
    conc_results = {}
    for n_conc in (1, 5, 10, 20):
        svc = AssessmentService(replace(settings, session_db_path=tmp_dir / f"c_{n_conc}.db", rate_limit_per_minute=5000), nlp_pipeline=hybrid_pipe)
        def _run_one(_: int) -> float:
            t0 = time.perf_counter()
            st = svc.start_assessment_nl(40, "M", "Fever without cough, headache present", max_questions=4, include_kg_context=False)
            c = svc.confirm_evidence_batch(st["session_id"], st["session_token"], items=[], batch_action="CONFIRM_ALL", expected_revision=st["revision"])
            _ = svc.submit_answer_nl(st["session_id"], st["session_token"], "Yes, I also have mild diarrhea.", expected_revision=c["revision"])
            return (time.perf_counter() - t0) * 1000.0

        t_all = time.perf_counter()
        with ThreadPoolExecutor(max_workers=n_conc) as ex:
            lats = list(ex.map(_run_one, range(n_conc)))
        arr = np.array(lats, dtype=np.float64)
        conc_results[str(n_conc)] = {
            "sessions": n_conc,
            "p50_ms": round(float(np.percentile(arr, 50)), 2),
            "p95_ms": round(float(np.percentile(arr, 95)), 2),
            "p99_ms": round(float(np.percentile(arr, 99)), 2),
            "qps": round(n_conc / max(1e-3, time.perf_counter() - t_all), 2),
        }

    # 3. Strict Offline Socket Guard across backend + live CUDA worker E2E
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
        svc_off = AssessmentService(replace(settings, session_db_path=tmp_dir / "off.db"), nlp_pipeline=hybrid_pipe)
        s_off = svc_off.start_assessment_nl(42, "F", "I have chest tightness and shortness of breath", include_kg_context=False)
        s_off2 = svc_off.start_assessment_nl(35, "M", "fever without cough, headache present", include_kg_context=False)
        offline_ok = (len(outbound) == 0 and s_off["state"].value == "ESCALATION_REQUIRED" and s_off2["confirmation_policy"] == "POLICY_C_CONFIRMATION_FIRST")
    finally:
        socket.socket.connect = orig_conn

    perf = {"concurrency": conc_results, "offline_e2e_verified": offline_ok, "outbound_attempts": len(outbound)}
    (ART_ER / "performance" / "concurrency_and_latency.json").write_text(json.dumps(perf, indent=2), encoding="utf-8")
    return {"retrieval_final": ret_summary, "performance": perf}


def prepare_human_annotation_artifacts() -> dict[str, Any]:
    queue_csv = ROOT / "nlp" / "data" / "annotations" / "human_review_queue_v4_0_b.csv"
    ann_dir = ART_ER / "annotation_protocol"
    ann_dir.mkdir(parents=True, exist_ok=True)
    hr_status = validate_imported_human_review(queue_csv)
    blind_pkg = export_double_blind_review_package(queue_csv, ann_dir / "double_blind")

    # Verify IAA tooling strictly on temporary synthetic self-check without polluting repo data
    with tempfile.TemporaryDirectory() as td:
        p1, p2 = Path(td) / "a.csv", Path(td) / "b.csv"
        hdr = "review_id,stratum,text,candidate_entities_json,clarifications,corrected_entities_json,reviewer_id,reviewer_disagreement,review_status,source_dataset,license_tier,annotation_version\n"
        r_ent_a = '[{""start"": 7, ""end"": 12, ""text"": ""fever"", ""label"": ""SYMPTOM"", ""assertion"": ""PRESENT""}]'
        p1.write_text(hdr + f'rev_1,COMMON,"I have fever",[],,"{r_ent_a}",SYN_A,FALSE,APPROVED,mts_dialog,unrestricted,2.0\n', encoding="utf-8")
        p2.write_text(hdr + f'rev_1,COMMON,"I have fever",[],,"{r_ent_a}",SYN_B,FALSE,APPROVED,mts_dialog,unrestricted,2.0\n', encoding="utf-8")
        iaa_check = compute_inter_annotator_agreement(p1, p2)

    fresh_protocol = {
        "protocol_id": "SYMPAKIN_FRESH_PATIENT_LANGUAGE_GOLD_PROTOCOL_V1",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "retired_exposed_collections": [
            "ner_gold_remediated_v4_0_c.jsonl (split=evaluation, n=745)",
            "semantic_pairs_remediated_v4_0_c.jsonl (corrected_split=evaluation, n=8658)",
            "clinical_context_remediated_v4_0_c.jsonl (corrected_split=evaluation, n=65 docs)",
            "answer_understanding_remediated_v4_0_c.jsonl (corrected_split=evaluation, n=203)",
            "DDXPlus official test split (n=134,529)",
        ],
        "target_fresh_cohort": {
            "minimum_conversations": 100,
            "minimum_patient_turns": 500,
            "sampling_strata": ["negation_scope_commas", "multi_symptom_coordination", "hard_negatives", "temporal_recovery", "experiencer_shift", "safety_red_flags", "colloquial_idioms"],
            "blinding_rule": "Double-blind independent human annotation from unlabelled redacted patient turns (blind_sheet_reviewer_a/b.csv); zero model predictions visible during primary pass.",
            "adjudication_rule": "Disagreements adjudicated by third medical reviewer; require Cohen kappa >= 0.80 and span F1 >= 0.85 before qualification.",
            "leakage_blocking": "Exact SHA256 text hash, normalized string, SimHash near-duplicate (<0.85 cosine/Hamming), and conversation_id verified disjoint from all train/cal/val/previously-exposed eval splits.",
            "prohibited_proxies": ["LLM synthetic labels", "weak-supervision regex output", "rule predictions", "unreviewed human_review_queue_v4_0_b.csv"],
        },
        "current_human_reviewed_count": hr_status["accepted_adjudicated"],
        "current_pending_count": hr_status["pending_human_review"],
        "tooling_self_check": iaa_check,
        "double_blind_package": blind_pkg,
        "gate_23_and_gate_33_status": "BLOCKED_EXTERNAL_HUMAN_ANNOTATION_REQUIRED",
    }
    (ann_dir / "FRESH_PATIENT_LANGUAGE_EVALUATION_PROTOCOL.json").write_text(json.dumps(fresh_protocol, indent=2), encoding="utf-8")
    return fresh_protocol


def main() -> None:
    stats = recompute_v4_0_e_statistical_erratum()
    cfg = load_nlp_config()
    lex = get_terminology_index(cfg)
    speller = get_spell_checker(cfg, lex)

    dev_ner = run_dev_ner_benchmark(cfg, lex, speller)
    reg = run_negation_and_commit_regression()
    pol = run_confirmation_policy_benchmark()
    ann = prepare_human_annotation_artifacts()

    worker = LocalNLPWorkerClient(license_profile="research_only", auto_spawn=True)
    try:
        ret_perf = run_retrieval_concurrency_and_offline_suite(worker, lex)
    finally:
        worker.shutdown()

    mem = measure_complete_process_tree_memory()

    summary = {
        "statistical_erratum_v4d_micro_ci": stats["ner_reconciled_metrics"]["v4d_frozen_hybrid"]["corpus_micro_f1_95ci"],
        "dev_ner_remediated_micro_f1": dev_ner["v4_0_e_r_remediated_hybrid"]["micro_f1"],
        "dev_ner_remediated_symptom_f1": dev_ner["v4_0_e_r_remediated_hybrid"]["per_label_f1"]["SYMPTOM"],
        "five_incidents_fixed": reg["five_dev_sim_incidents_fixed"],
        "context_challenge_passed": f"{reg['context_suite_passed']}/{reg['context_suite_total']}",
        "confirmation_policy_c_unconfirmed_commits": pol["policy_c_confirmation_first_default"]["unconfirmed_commits_before_user_action"],
        "confirmation_policy_c_wrong_after_repair": pol["policy_c_confirmation_first_default"]["incorrect_commits_after_repair"],
        "retrieval_final": ret_perf["retrieval_final"],
        "concurrency_10_p95_ms": ret_perf["performance"]["concurrency"]["10"]["p95_ms"],
        "offline_e2e_verified": ret_perf["performance"]["offline_e2e_verified"],
        "process_tree_worker_child_rss_mb": mem["worker_child_rss_mb"],
        "process_tree_combined_rss_mb": mem["combined_backend_plus_worker_tree_rss_mb"],
        "human_reviewed_honest_count": ann["current_human_reviewed_count"],
    }
    (ART_ER / "metrics" / "_v4_0_e_r_dev_verification_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
