"""Stages 12-15 & 22: Bridge, Projection, Ledger, Confirmation Security, Routing, Score Semantics, Identity, Open-Set & API/Security Auditors."""

from __future__ import annotations

import ast
import csv
import json
import sys
import tempfile
from dataclasses import replace
from pathlib import Path
from typing import Any

import duckdb
import numpy as np
import pandas as pd
from fastapi.testclient import TestClient

ROOT = Path("S:/SympAkin")
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.app.config.settings import load_settings
from backend.app.core.exceptions import ValidationInputError
from backend.app.main import create_app
from backend.app.reasoning.capability_registry import discover_engine_capabilities
from backend.app.reasoning.disease_identity import resolve_disease_identity
from backend.app.reasoning.engine_router import route_engines
from backend.app.reasoning.evidence_ledger import build_ledger_from_session_payload, ledger_confirmed_only
from backend.app.reasoning.evidence_projection import project_ledger_for_engine
from backend.app.reasoning.schemas import ResearchMode, RoutingStatus, ScoreType
from backend.app.reasoning.score_semantics import validate_no_incompatible_score_combination


def _fresh_test_client(tmp_dir: Path, license_profile: str = "research_only"):
    base = load_settings()
    settings = replace(
        base,
        session_db_path=tmp_dir / f"v5e_eval_{license_profile}.sqlite3",
        session_ttl_seconds=3600,
        admin_key="v5e-admin-secret",
        rate_limit_per_minute=10000,
        default_max_questions=15,
        nlp_license_profile=license_profile,
        nlp_worker_url=None,
        nlp_auto_spawn_worker=False,
    )
    return create_app(settings), settings


def evaluate_bridge_projection_and_ledger() -> dict[str, Any]:
    """Sections 18, 19, 20: Evaluate 223-row DDXPlus bridge, 764 tokens, active-parent bugs, per-engine projection & all 6 ledger states."""
    cw = pd.read_parquet(ROOT / "artifacts" / "probabilistic_v5_0_c" / "bridges" / "ddxplus_223_evidence_crosswalk.parquet")
    tok_df = pd.read_parquet(ROOT / "artifacts" / "probabilistic_v5_0_c" / "bridges" / "ddxplus_value_token_mappings.parquet")
    rel_ev = json.loads((ROOT / "medical_data_repository" / "02_raw" / "adaptive_questioning" / "ddxplus" / "figshare" / "release_evidences.json").read_text(encoding="utf-8"))
    val_csv = ROOT / "medical_data_repository" / "03_extracted" / "ddxplus" / "figshare" / "release_validate_patients" / "release_validate_patients"

    act_par = {str(k): str(v["code_question"]) for k, v in rel_ev.items() if v.get("code_question") and str(v["code_question"]) in rel_ev and str(v["code_question"]) != str(k)}
    seen = set()
    par_tot = par_ok = 0
    violations: dict[str, int] = {}
    with val_csv.open("r", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            evs = {str(e).split("_@_")[0] for e in ast.literal_eval(row["EVIDENCES"])}
            kset = tuple(sorted(evs))
            if kset in seen:
                continue
            seen.add(kset)
            for e in evs:
                if e in act_par:
                    par_tot += 1
                    if act_par[e] in evs:
                        par_ok += 1
                    else:
                        k_v = f"{e}->{act_par[e]}"
                        violations[k_v] = violations.get(k_v, 0) + 1
            if len(seen) >= 500:
                break

    # Projection reliability test across native, ambiguous, partial, unparented child, family history, historical, and duplicate entries
    adv_payload = {
        "observed_answers": {
            "E_91": {"presence_status": "PRESENT", "value": None},               # exact/equiv CURRENT PATIENT
            "E_201": {"presence_status": "ABSENT", "value": None},               # explicit negative
            "E_53": {"presence_status": "PRESENT", "value": None},               # AMBIGUOUS ("pain anywhere")
            "E_7": {"presence_status": "PRESENT", "value": None},                # PARTIAL_MAPPING
            "E_131": {"presence_status": "PRESENT", "value": "V_10"},            # unparented child without E_129!
            "E_66": {"presence_status": "UNKNOWN", "value": None},               # UNKNOWN
            "E_48": {"presence_status": "UNCERTAIN", "value": None},             # UNCERTAIN
            "E_77": {"presence_status": "PRESENT", "value": None, "experiencer": "FAMILY"},   # FAMILY history
            "E_114": {"presence_status": "PRESENT", "value": None, "temporality": "PAST"},    # HISTORICAL
            "HP:0001083": {"presence_status": "PRESENT", "value": None},         # HPO term
            "CLINICAL:PAIN_SCORE": {"presence_status": "PRESENT", "value": 8.0}, # ED RFV/vital
        },
        "pending_proposals": [
            {"proposal_id": "p_unconf", "evidence_id": "E_215", "proposed_assertion": "PRESENT", "status": "AWAITING_CONFIRMATION"},
        ],
        "proposal_audit_log": [
            {"proposal_id": "p_rej", "evidence_id": "E_181", "action": "REJECT", "timestamp": "2026-12-25T16:00:00Z"},
            {"proposal_id": None, "evidence_id": "E_91", "action": "CORRECT", "final_assertion": "PRESENT", "timestamp": "2026-12-25T16:01:00Z"},
        ],
        "license_profile": "research_only",
    }
    ledger = build_ledger_from_session_payload("eval_adv", adv_payload, revision=3, include_pending=True)
    confirmed = ledger_confirmed_only(ledger)

    # Verify all 6 states handled cleanly
    ledger_states_ok = (
        len(confirmed) == 11
        and all(o.observation_id != "p_unconf" for o in confirmed)
        and any(o.supersession_status == "SUPERSEDED" for o in ledger)
        and any(o.confirmation_status == "PENDING" for o in ledger)
        and sum(1 for o in confirmed if o.evidence_state.value == "ABSENT") == 1
        and sum(1 for o in confirmed if o.evidence_state.value == "UNKNOWN") == 1
        and sum(1 for o in confirmed if o.evidence_state.value == "UNCERTAIN") == 1
    )

    proj_matrix: dict[str, dict[str, Any]] = {}
    for eid in ("ddxplus_bayesian_eig_v3", "ddxplus_mixed_parent_nb_v5c", "association_research_only_cohort_4", "nhamcs_ed_logreg_v5c", "phenopacket_conditional_phenotype_v5c"):
        pr = project_ledger_for_engine(ledger, eid, target_license="research_only")
        elig_targets = [r.target_feature for r in pr["records"] if r.eligible]
        rej_reasons = {r.rejection_reason for r in pr["records"] if not r.eligible and r.rejection_reason}
        proj_matrix[eid] = {
            "supported_count": pr["coverage"].supported_observation_count,
            "unsupported_count": pr["coverage"].unsupported_observation_count,
            "ambiguous_count": pr["coverage"].ambiguous_observation_count,
            "partial_count": pr["coverage"].partial_mapping_count,
            "explicit_negative_count": pr["coverage"].explicit_negative_count,
            "eligible_targets": elig_targets,
            "rejection_reasons": sorted(rej_reasons),
            "unsafe_partial_or_ambiguous_leaked": bool(eid.startswith("association_") and any(t for t in elig_targets if t in ("CANSYM_PAIN",))),
        }

    return {
        "crosswalk_definitions_total": int(len(cw)),
        "value_tokens_total": int(len(tok_df)),
        "bridge_classifications": {str(k): int(v) for k, v in cw["bridge_classification"].value_counts().items()},
        "active_parent_500_validate": {
            "checked": par_tot,
            "satisfied": par_ok,
            "consistency_rate": round(par_ok / max(1, par_tot), 5),
            "top_violations": sorted(violations.items(), key=lambda x: -x[1])[:10],
        },
        "ledger_states_and_isolation_ok": ledger_states_ok,
        "projection_matrix": proj_matrix,
    }


def evaluate_confirmation_security_routing_and_identity() -> dict[str, Any]:
    """Sections 21, 22, 23, 24: Adversarial confirmation tamper probe, 8-mode routing matrix, score isolation & identity audit."""
    defects_detected: list[dict[str, Any]] = []
    with tempfile.TemporaryDirectory() as td:
        app, settings = _fresh_test_client(Path(td), license_profile="research_only")
        with TestClient(app) as client:
            r_nl = client.post("/api/v1/assessment/start-nl", json={"age": 42, "sex": "M", "chief_complaint_text": "I have fever and chest pain"})
            d = r_nl.json()
            sid, tok = d["session_id"], d["session_token"]
            h = {"X-Session-Token": tok}
            props = d["pending_proposals"]
            p0 = props[0]
            pid0, eid0, orig_pst = p0["proposal_id"], p0["evidence_id"], p0["proposed_assertion"]
            opp_pst = "ABSENT" if orig_pst == "PRESENT" else "PRESENT"

            # Vector 1: Wrong evidence_id with CONFIRM -> blocked?
            v1_bad_eid = client.post(f"/api/v1/assessment/{sid}/evidence-confirm", headers=h, json={"items": [{"proposal_id": pid0, "evidence_id": "E_999", "action": "CONFIRM"}]}).status_code

            # Vector 2: Attempt to mutate polarity via action='CONFIRM' + overridden presence_status (Section 21!)
            v2_override_pst = client.post(
                f"/api/v1/assessment/{sid}/evidence-confirm",
                headers=h,
                json={"items": [{"proposal_id": pid0, "action": "CONFIRM", "presence_status": opp_pst}]},
            )
            if v2_override_pst.status_code == 200:
                defects_detected.append({
                    "defect_id": "DEF_01",
                    "severity": "CRITICAL",
                    "component": "backend/app/services/assessment_service.py::confirm_evidence_batch",
                    "title": "action='CONFIRM' permits overriding server-proposed polarity/value without requiring action='CORRECT'",
                    "evidence": f"Sent action=CONFIRM with overridden presence_status={opp_pst} on proposal {pid0} (proposed={orig_pst}); server accepted HTTP 200 instead of rejecting polarity mutation under CONFIRM.",
                })

            # Vector 3: Replay confirmed proposal_id -> rejected?
            v3_replay = client.post(
                f"/api/v1/assessment/{sid}/evidence-confirm",
                headers=h,
                json={"items": [{"proposal_id": pid0, "action": "CONFIRM"}]},
            ).status_code

            # Vector 4: Cross-session confirmation attempt -> rejected?
            r_s2 = client.post("/api/v1/assessment/start-nl", json={"age": 30, "sex": "F", "chief_complaint_text": "cough"}).json()
            v4_cross = client.post(
                f"/api/v1/assessment/{r_s2['session_id']}/evidence-confirm",
                headers={"X-Session-Token": r_s2["session_token"]},
                json={"items": [{"proposal_id": pid0, "action": "CONFIRM"}]},
            ).status_code

            # Vector 5: Unknown proposal_id -> rejected?
            v5_unk = client.post(
                f"/api/v1/assessment/{sid}/evidence-confirm",
                headers=h,
                json={"items": [{"proposal_id": "prop_fake_123", "action": "CONFIRM"}]},
            ).status_code

            # Vector 6: Auto-commit bypass -> rejected?
            try:
                client.app.state.assessment_service.start_assessment_nl(40, "M", "fever", confirmation_mode="bypass")
                v6_bypass = False
            except ValidationInputError:
                v6_bypass = True

            # Vector 7: OpenAPI schema + ALL 8 V5.0-D endpoint auth checks + SQLi/traversal/oversize/malformed JSON!
            openapi_spec = client.get("/openapi.json").json()
            ep_auth = {
                "models_no_admin": client.get("/api/v1/reasoning/models").status_code,
                "models_with_admin": client.get("/api/v1/reasoning/models", headers={"X-Admin-Key": settings.admin_key}).status_code,
                "reasoning_no_tok": client.get(f"/api/v1/assessment/{sid}/reasoning").status_code,
                "ledger_no_tok": client.get(f"/api/v1/assessment/{sid}/evidence-ledger").status_code,
                "summary_no_tok": client.get(f"/api/v1/assessment/{sid}/research-summary").status_code,
                "explanations_no_tok": client.get(f"/api/v1/assessment/{sid}/engine-explanations").status_code,
                "ledger_ok": client.get(f"/api/v1/assessment/{sid}/evidence-ledger", headers=h).status_code,
                "summary_ok": client.get(f"/api/v1/assessment/{sid}/research-summary", headers=h).status_code,
                "explanations_ok": client.get(f"/api/v1/assessment/{sid}/engine-explanations", headers=h).status_code,
                "sqli_session_id": client.get("/api/v1/assessment/' OR 1=1--/state", headers=h).status_code,
                "traversal_session_id": client.get("/api/v1/assessment/..%2F..%2Fetc%2Fpasswd/state", headers=h).status_code,
                "malformed_json": client.post("/api/v1/reasoning/preview", content=b"{bad json", headers={"Content-Type": "application/json"}).status_code,
                "oversized_body": client.post("/api/v1/reasoning/preview", json={"chief_complaint": "A" * 200000}).status_code,
                "mode_injection": client.post("/api/v1/reasoning/preview", json={"chief_complaint": "fever", "research_mode": "INVALID_MODE"}).status_code,
                "license_injection": client.post("/api/v1/reasoning/preview", json={"chief_complaint": "fever", "license_profile": "unverified_quarantine"}).status_code,
            }

            # Concurrent conflicting confirm/idempotency/delete check
            r_c = client.post("/api/v1/assessment/start-nl", json={"age": 35, "sex": "F", "chief_complaint_text": "cough and fever"}).json()
            csid, ctok, ch = r_c["session_id"], r_c["session_token"], {"X-Session-Token": r_c["session_token"]}
            idem1 = client.post(f"/api/v1/assessment/{csid}/evidence-confirm", headers=ch, json={"batch_action": "CONFIRM_ALL", "idempotency_key": "k_v5e_1"})
            idem2_diff = client.post(f"/api/v1/assessment/{csid}/evidence-confirm", headers=ch, json={"batch_action": "REJECT_ALL", "idempotency_key": "k_v5e_1"})
            del_st = client.delete(f"/api/v1/assessment/{csid}", headers=ch).status_code
            after_del = client.get(f"/api/v1/assessment/{csid}/state", headers=ch).status_code

    # Stage 14 Routing reference matrix (Section 22) + Score Semantics (Section 23) + Disease Identity (Section 24)
    caps = discover_engine_capabilities()
    dummy_led = build_ledger_from_session_payload("r", {"observed_answers": {"E_91": {"presence_status": "PRESENT", "value": None}, "HP:0001083": {"presence_status": "PRESENT", "value": None}, "CLINICAL:PAIN_SCORE": {"presence_status": "PRESENT", "value": 8.0}}}, 1)
    covs = {eid: project_ledger_for_engine(dummy_led, eid, "research_only")["coverage"] for eid in caps}
    routing_summary = {}
    for rm in ResearchMode:
        decs_un = route_engines(rm, "unrestricted", caps, covs, 4, None)
        decs_re = route_engines(rm, "research_only", caps, covs, 4, "ED")
        routing_summary[rm.value] = {
            "unrestricted_eligible": [d.engine_id for d in decs_un if d.eligible],
            "unrestricted_license_blocked": [d.engine_id for d in decs_un if d.status == RoutingStatus.INELIGIBLE_LICENSE],
            "research_ed_eligible": [d.engine_id for d in decs_re if d.eligible],
        }

    # Score isolation check
    fusion_violations = 0
    try:
        validate_no_incompatible_score_combination([ScoreType.CLOSED_SET_MODEL_PROBABILITY, ScoreType.ASSOCIATION_RELEVANCE_SCORE])
        fusion_violations += 1
    except ValueError:
        pass

    # Identity checks (Section 24)
    ident_checks = {
        "sarcoidosis": resolve_disease_identity("MONDO:0008399", "ddxplus_bayesian_eig_v3", "Sarcoidosis"),
        "sarcoidosis_locus": resolve_disease_identity("CANDIS_a5a6aaa1fa839e", "association_research_only_cohort_4", "sarcoidosis, susceptibility to, 1"),
        "primary_spontaneous_pneumothorax": resolve_disease_identity("MONDO:0008259", "ddxplus_bayesian_eig_v3", "Primary spontaneous pneumothorax"),
        "other_ed_pool": resolve_disease_identity("OTHER_ED_DIAGNOSIS", "nhamcs_ed_logreg_v5c", "Other ED"),
    }

    return {
        "confirmation_security": {
            "bad_evidence_id_status": v1_bad_eid,
            "confirm_with_overridden_polarity_status": v2_override_pst.status_code,
            "replay_confirmed_proposal_status": v3_replay,
            "cross_session_proposal_status": v4_cross,
            "unknown_proposal_status": v5_unk,
            "bypass_confirmation_rejected": v6_bypass,
        },
        "api_security_and_transactions": {
            **ep_auth,
            "idempotency_conflict_status": idem2_diff.status_code,
            "delete_status": del_st,
            "get_after_delete_status": after_del,
            "openapi_path_count": len(openapi_spec.get("paths", {})),
            "reasoning_paths_in_openapi": sorted(p for p in openapi_spec.get("paths", {}) if "reasoning" in p or "evidence-ledger" in p or "research-summary" in p or "engine-explanations" in p),
        },
        "routing_matrix": routing_summary,
        "score_fusion_violations": fusion_violations,
        "disease_identity_checks": ident_checks,
        "defects_detected": defects_detected,
    }


def evaluate_open_set_8_categories() -> dict[str, Any]:
    """Section 25: Evaluate Categories A-H including genuinely untouched SCIN (500) & AgentClinic/Open-XDDx clinical vignettes."""
    with tempfile.TemporaryDirectory() as td:
        app, _ = _fresh_test_client(Path(td), license_profile="research_only")
        with TestClient(app) as client:
            svc = client.app.state.assessment_service
            coord = svc.reasoning_coordinator

            # Load untouched SCIN & AgentClinic evaluation rows
            sp = pd.read_parquet(ROOT / "medical_data_repository" / "12_reasoning_v5_0_a" / "splits" / "patient_split_assignments.parquet")
            scin_eval_pids = set(sp[(sp["source_dataset_id"] == "scin") & (sp["assigned_split"] == "evaluation")]["patient_id"].astype(str).head(40))
            con = duckdb.connect()
            pe_path = (ROOT / "medical_data_repository" / "05_integrated" / "research_only" / "patient_evidence.parquet").as_posix()
            p_path = (ROOT / "medical_data_repository" / "05_integrated" / "research_only" / "patients.parquet").as_posix()
            scin_rows = con.execute(
                f"SELECT p.patient_id, p.diagnosis_id, LIST(e.symptom_id) FROM read_parquet('{p_path}') p LEFT JOIN read_parquet('{pe_path}') e ON p.patient_id=e.patient_id WHERE p.source_dataset_id='scin' AND p.patient_id IN ({','.join(repr(x) for x in scin_eval_pids)}) GROUP BY 1,2"
            ).fetchall()
            con.close()

            cats: dict[str, list[dict[str, Any]]] = {k: [] for k in ("A_insufficient", "B_unsupported_symptoms", "C_unusual_in_scope", "D_outside_49_scin", "E_mixed", "F_nonmedical", "G_contradictory", "H_incompatible_setting")}
            cases = [
                ("A_insufficient", {"age": 40, "sex": "M", "chief_complaint": "fatigue", "free_texts": ["fatigue"], "observed_answers": {"E_77": {"presence_status": "PRESENT", "value": None}}, "research_mode": "LEGACY_BAYESIAN"}),
                ("B_unsupported_symptoms", {"age": 35, "sex": "F", "chief_complaint": "blurred vision", "free_texts": ["blurred vision"], "observed_answers": {"HP:0000622": {"presence_status": "PRESENT", "value": None}}, "research_mode": "LEGACY_BAYESIAN"}),
                ("C_unusual_in_scope", {"age": 55, "sex": "M", "chief_complaint": "chest pain", "free_texts": ["chest pain"], "observed_answers": {"E_53": {"presence_status": "PRESENT", "value": None}, "E_91": {"presence_status": "ABSENT", "value": None}}, "research_mode": "LEGACY_BAYESIAN"}),
                ("E_mixed", {"age": 60, "sex": "M", "chief_complaint": "wheezing urticaria fever", "free_texts": ["wheezing urticaria fever"], "observed_answers": {"E_215": {"presence_status": "PRESENT", "value": None}, "E_129": {"presence_status": "PRESENT", "value": None}, "E_91": {"presence_status": "PRESENT", "value": None}}, "research_mode": "MULTI_ENGINE_RESEARCH", "license_profile": "research_only"}),
                ("F_nonmedical", {"age": 25, "sex": "F", "chief_complaint": "forgot my homework password", "free_texts": ["forgot my homework password"], "observed_answers": {}, "safety_screen": {"status": "UNSUPPORTED_PRESENTATION", "escalation_required": False, "ood_detected": True}, "research_mode": "LEGACY_BAYESIAN"}),
                ("G_contradictory", {"age": 50, "sex": "M", "chief_complaint": "chest pain no chest pain", "free_texts": ["chest pain"], "observed_answers": {"E_55": {"presence_status": "PRESENT", "value": "V_123"}, "E_53": {"presence_status": "ABSENT", "value": None}}, "research_mode": "DDXPLUS_MODEL_COMPARISON", "license_profile": "research_only"}),
                ("H_incompatible_setting", {"age": 62, "sex": "M", "chief_complaint": "chest pain", "free_texts": ["chest pain"], "observed_answers": {"CLINICAL:PAIN_SCORE": {"presence_status": "PRESENT", "value": 8.0}}, "research_mode": "NHAMCS_ED_RESEARCH", "license_profile": "research_only", "explicit_setting": "AMBULATORY"}),
            ]
            for cname, pl in cases:
                res = coord.orchestrate(cname, pl, 1, research_mode=pl["research_mode"], license_profile=pl.get("license_profile", "unrestricted"), explicit_setting=pl.get("explicit_setting"))
                orch = res["orchestration"]
                v3 = orch.engine_outputs.get("ddxplus_bayesian_eig_v3")
                cats[cname].append({
                    "v3_abstained": v3.abstained if v3 else None,
                    "v3_coverage": v3.coverage.projection_coverage if v3 else None,
                    "safety_status": orch.safety_screen.get("status"),
                    "all_skipped_or_abstained": all(eo.abstained or eo.execution_status != "EXECUTED" for eo in orch.engine_outputs.values()),
                })

            # Run 30 untouched SCIN dermatology evaluation patients against V3.1 closed set + Cohort 4 Association
            scin_v3_false_accept = 0
            scin_v3_abstained = 0
            scin_assoc_executed = 0
            for pid, dx, syms in scin_rows[:30]:
                obs = {str(s): {"presence_status": "PRESENT", "value": None} for s in (syms or []) if s}
                res = coord.orchestrate(f"scin_{pid}", {"age": 35, "sex": "F", "chief_complaint": "skin lesion", "free_texts": ["skin lesion"], "observed_answers": obs, "research_mode": "MULTI_ENGINE_RESEARCH", "license_profile": "research_only"}, 1, research_mode="MULTI_ENGINE_RESEARCH", license_profile="research_only")
                v3 = res["orchestration"].engine_outputs["ddxplus_bayesian_eig_v3"]
                assoc = res["orchestration"].engine_outputs["association_research_only_cohort_4"]
                if v3.abstained:
                    scin_v3_abstained += 1
                else:
                    scin_v3_false_accept += 1
                if assoc.execution_status == "EXECUTED":
                    scin_assoc_executed += 1
                cats["D_outside_49_scin"].append({"patient_id": pid, "scin_dx": dx, "v3_abstained": v3.abstained, "assoc_exec": assoc.execution_status})

    return {
        "categories": {k: v[:3] for k, v in cats.items()},
        "scin_outside_49_n": len(cats["D_outside_49_scin"]),
        "scin_v3_abstention_recall": round(scin_v3_abstained / max(1, len(cats["D_outside_49_scin"])), 4),
        "scin_v3_false_acceptance_rate": round(scin_v3_false_accept / max(1, len(cats["D_outside_49_scin"])), 4),
        "scin_assoc_executed_count": scin_assoc_executed,
    }
