"""V6.0-B Interactive 3D Anatomy Registry, Crosswalk, API & Evidence Integration Tests."""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

from fastapi.testclient import TestClient

from backend.app.anatomy.registry import ANATOMY_LAYERS, build_region_registry
from backend.app.config.settings import load_settings
from backend.app.main import create_app


def _make_client(tmp_path: Path, name: str = "anat_test.sqlite3") -> TestClient:
    cfg = replace(
        load_settings(),
        session_db_path=tmp_path / name,
        admin_key=None,
        nlp_auto_spawn_worker=False,
    )
    app = create_app(cfg)
    return TestClient(app)


def test_registry_crosswalk_matches_exported_glbs_and_ddxplus() -> None:
    reg = build_region_registry()
    assert len(reg) >= 64
    meta = json.loads(Path("S:/SympAkin/artifacts/models/ddxplus_bayesian_eig_v3/ddxplus_metadata.json").read_text(encoding="utf-8"))
    valid_e55 = set(meta["evidence_questions"]["E_55"]["possible_values"])

    rep = json.loads(Path("S:/SympAkin/frontend/public/assets/anatomy/manifests/patient_anatomy_export_report.json").read_text(encoding="utf-8"))
    glb_meshes = set(rep["patient_surface"]["surface_regions"].keys())

    supported_meshes = {f"region_{rid}" for rid, sp in reg.items() if sp.backend_mapping_status != "UNSUPPORTED"}
    assert supported_meshes == glb_meshes

    for rid, sp in reg.items():
        assert sp.ontology_source == "UBERON"
        assert sp.ontology_concept_id and sp.ontology_concept_id.startswith("UBERON:")
        if sp.backend_mapping_status != "UNSUPPORTED":
            assert sp.ddxplus_location_tokens
            for tok in sp.ddxplus_location_tokens.values():
                assert tok in valid_e55, f"Unverified DDXPlus token {tok} on {rid}"
        else:
            assert sp.ddxplus_location_tokens == {}


def test_anatomy_regions_endpoint_and_layers(tmp_path: Path) -> None:
    with _make_client(tmp_path, "regions.sqlite3") as client:
        r = client.get("/api/v1/anatomy/regions")
        assert r.status_code == 200
        body = r.json()
        assert body["region_count"] >= 64
        assert body["unsupported_count"] >= 4
        assert set(body["layers"].keys()) == set(ANATOMY_LAYERS.keys())
        assert "pain" in body["supported_symptom_types"]


def test_spatial_observation_confirmation_first_composite_and_ledger_provenance(tmp_path: Path) -> None:
    with _make_client(tmp_path, "spatial_confirm.sqlite3") as client:
        st = client.post("/api/v1/conversation/start", json={"age": 34, "sex": "F", "initial_message": None}).json()
        sid, hdr = st["session_id"], {"X-Session-Token": st["session_token"]}

        # 1. Stage left knee pain (intensity 6) -> Policy C forbids mutating posterior/observed_answers
        before_state = client.get(f"/api/v1/assessment/{sid}/state", headers=hdr).json()
        assert before_state["observed_evidence_count"] == 0

        obs_r = client.post(
            f"/api/v1/anatomy/{sid}/observe",
            headers=hdr,
            json={
                "region_id": "knee_left",
                "symptom_type": "pain",
                "severity": 6,
                "duration": "2 weeks",
                "onset": "gradual",
                "layer": "surface",
                "expected_revision": st["revision"],
                "idempotency_key": "k_knee_1",
            },
        )
        assert obs_r.status_code == 200
        ob = obs_r.json()
        assert ob["requires_confirmation"] is True
        assert ob["spatial_observation"]["confirmation_status"] == "PENDING_CONFIRMATION"
        assert ob["spatial_observation"]["laterality"] == "LEFT"
        assert ob["spatial_observation"]["mapped_location_token"] == "V_93"
        assert set(ob["spatial_observation"]["mapped_evidence_ids"]) == {"E_53", "E_55", "E_56"}

        # Idempotent replay yields identical revision & observation ID
        replay_r = client.post(
            f"/api/v1/anatomy/{sid}/observe",
            headers=hdr,
            json={
                "region_id": "knee_left",
                "symptom_type": "pain",
                "severity": 6,
                "duration": "2 weeks",
                "onset": "gradual",
                "layer": "surface",
                "expected_revision": st["revision"],
                "idempotency_key": "k_knee_1",
            },
        )
        assert replay_r.status_code == 200
        assert replay_r.json()["idempotent_replay"] is True
        assert replay_r.json()["revision"] == ob["revision"]

        # Verify confirmed evidence count STILL 0 before user confirmation!
        mid_state = client.get(f"/api/v1/assessment/{sid}/state", headers=hdr).json()
        assert mid_state["observed_evidence_count"] == 0
        assert mid_state["pending_proposals_count"] == 3

        # 2. Confirm proposed items atomically
        conf_r = client.post(
            f"/api/v1/assessment/{sid}/evidence-confirm",
            headers=hdr,
            json={"batch_action": "CONFIRM_ALL", "expected_revision": ob["revision"]},
        )
        assert conf_r.status_code == 200
        cb = conf_r.json()
        assert cb["confirmed_items_count"] == 3
        assert cb["spatial_observations"][0]["confirmation_status"] == "CONFIRMED"

        # Verify evidence ledger reflects Body Map provenance & spatial attributes cleanly
        led = client.get(f"/api/v1/assessment/{sid}/evidence-ledger", headers=hdr).json()
        by_eid = {e["original_source_concept"]: e for e in led["entries"] if e["confirmation_status"] == "CONFIRMED"}
        assert by_eid["E_55"]["provenance"] == "body_map"
        assert by_eid["E_55"]["laterality"] == "LEFT"
        assert by_eid["E_55"]["anatomical_location"] == "V_93"
        assert by_eid["E_56"]["severity"] == "6"

        # 3. Duplicate submission suppressed cleanly
        dup_r = client.post(
            f"/api/v1/anatomy/{sid}/observe",
            headers=hdr,
            json={"region_id": "knee_left", "symptom_type": "pain", "severity": 6, "layer": "surface"},
        )
        assert dup_r.status_code == 200
        assert dup_r.json()["duplicate_suppressed"] is True
        assert dup_r.json()["requires_confirmation"] is False


def test_unsupported_region_contradictions_safety_and_security(tmp_path: Path) -> None:
    with _make_client(tmp_path, "guards.sqlite3") as client:
        st = client.post("/api/v1/assessment/start", json={"age": 55, "sex": "M", "chief_complaint": "cough"}).json()
        sid, hdr = st["session_id"], {"X-Session-Token": st["session_token"]}

        # 1. Unsupported sub-region preserves observation with zero fabricated E_*/V_*
        uns = client.post(
            f"/api/v1/anatomy/{sid}/observe",
            headers=hdr,
            json={"region_id": "nail_bed_left", "symptom_type": "pain", "layer": "surface"},
        )
        assert uns.status_code == 200
        ub = uns.json()
        assert ub["spatial_observation"]["mapping_status"] == "UNSUPPORTED"
        assert ub["spatial_observation"]["confirmation_status"] == "UNSUPPORTED"
        assert ub["spatial_observation"]["mapped_evidence_ids"] == []
        assert ub["requires_confirmation"] is False
        assert len(ub["unsupported_observations"]) == 1

        # 2. Contralateral request mismatch rejected cleanly (left knee != RIGHT)
        bad_lat = client.post(
            f"/api/v1/anatomy/{sid}/observe",
            headers=hdr,
            json={"region_id": "knee_left", "symptom_type": "pain", "laterality": "RIGHT"},
        )
        assert bad_lat.status_code == 422

        # 3. Severe chest pain triggers safety screening IMMEDIATELY before confirmation
        chest = client.post(
            f"/api/v1/anatomy/{sid}/observe",
            headers=hdr,
            json={"region_id": "chest_upper", "symptom_type": "pain", "severity": 9, "expected_revision": ub["revision"]},
        )
        assert chest.status_code == 200
        chb = chest.json()
        assert chb["safety_screen"]["escalation_required"] or chb["safety_screen"]["status"] != "SAFE" or len(chb["safety_screen"]["triggered_rules"]) > 0
        assert chb["requires_confirmation"] is True

        # 4. Stale revision -> 409; Wrong session token -> 403; Extra field -> 422
        stale = client.post(
            f"/api/v1/anatomy/{sid}/observe",
            headers=hdr,
            json={"region_id": "forehead", "symptom_type": "pain", "expected_revision": 1},
        )
        assert stale.status_code == 409

        wrong_tok = client.post(
            f"/api/v1/anatomy/{sid}/observe",
            headers={"X-Session-Token": "invalid_tok"},
            json={"region_id": "forehead", "symptom_type": "pain"},
        )
        assert wrong_tok.status_code in (401, 403)

        extra_fld = client.post(
            f"/api/v1/anatomy/{sid}/observe",
            headers=hdr,
            json={"region_id": "forehead", "symptom_type": "pain", "hacked_diagnosis": "migraine"},
        )
        assert extra_fld.status_code == 422


def test_correction_atomicity_and_prior_denial_conflict(tmp_path: Path) -> None:
    with _make_client(tmp_path, "conflict_corr.sqlite3") as client:
        st = client.post("/api/v1/assessment/start", json={"age": 41, "sex": "F", "chief_complaint": "general review"}).json()
        sid, hdr = st["session_id"], {"X-Session-Token": st["session_token"]}

        # Deny pain globally (E_53 = ABSENT)
        ans = client.post(
            f"/api/v1/assessment/{sid}/answer",
            headers=hdr,
            json={"evidence_id": "E_53", "presence_status": "ABSENT", "expected_revision": st["revision"]},
        )
        assert ans.status_code == 200
        rev_now = ans.json()["revision"]

        # Selecting abdominal pain triggers explicit prior-denial conflict clarification!
        abd = client.post(
            f"/api/v1/anatomy/{sid}/observe",
            headers=hdr,
            json={"region_id": "abdomen_upper_right", "symptom_type": "pain", "severity": 5, "expected_revision": rev_now},
        )
        assert abd.status_code == 200
        ab_j = abd.json()
        assert ab_j["spatial_observation"]["contradiction_warning"] is not None
        assert any(c["reason"] == "CONTRADICTION_BODY_MAP_VS_CONFIRMED" for c in ab_j["clarification_requests"])

        # Staging a CORRECT action on pending E_56 severity does NOT overwrite confirmed history until confirmed
        e56_prop = [p for p in ab_j["proposed_evidence"] if p["evidence_id"] == "E_56"][0]
        corr = client.post(
            f"/api/v1/assessment/{sid}/evidence-confirm",
            headers=hdr,
            json={
                "items": [{"action": "CORRECT", "proposal_id": e56_prop["proposal_id"], "presence_status": "PRESENT", "value": "8"}],
                "expected_revision": ab_j["revision"],
            },
        )
        assert corr.status_code == 200
        cj = corr.json()
        assert cj["correction_confirmation_required"] is True
        led_before = client.get(f"/api/v1/assessment/{sid}/evidence-ledger", headers=hdr).json()
        assert all(not (e["original_source_concept"] == "E_56" and e["confirmation_status"] == "CONFIRMED") for e in led_before["entries"])

        conf2 = client.post(
            f"/api/v1/assessment/{sid}/evidence-confirm",
            headers=hdr,
            json={"batch_action": "CONFIRM_ALL", "expected_revision": cj["revision"]},
        )
        assert conf2.status_code == 200
        led_after = client.get(f"/api/v1/assessment/{sid}/evidence-ledger", headers=hdr).json()
        conf_e56 = [e for e in led_after["entries"] if e["original_source_concept"] == "E_56" and e["confirmation_status"] == "CONFIRMED"]
        assert len(conf_e56) == 1 and conf_e56[0]["severity"] == "8"
