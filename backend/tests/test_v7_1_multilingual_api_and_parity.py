"""Cross-language canonical evidence parity & V7.1 multilingual API tests against live AssessmentService."""
from __future__ import annotations

import json
import sys
from pathlib import Path

from fastapi.testclient import TestClient

ROOT = Path(r"S:\SympAkin")
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.app.main import app
from nlp.multilingual.integration.pipeline import analyze_multilingual_turn


def _canonical_active_signature(text: str) -> list[tuple[str, str]]:
    res = analyze_multilingual_turn(text, input_language="AUTO", response_language="en")
    pairs = [
        (p["canonical_id"], p["presence_status"])
        for p in res["proposals"]
        if p["eligible_for_active_reasoning"] and p["canonical_id"].startswith("E_")
    ]
    return sorted(pairs)


def test_cross_language_canonical_evidence_parity_and_posterior_equivalence(tmp_path: Path) -> None:
    """Identical patient evidence expressed in EN, HI, MR, HI-EN, MR-EN produces IDENTICAL Bayesian output."""
    cases = {
        "en": "I have fever and cough, no vomiting.",
        "hi": "मुझे बुखार और खांसी है, उल्टी नहीं है।",
        "mr": "मला ताप आणि खोकला आहे, उलटी नाही.",
        "hi-en": "Mujhe fever aur cough hai, vomiting nahi hai.",
        "mr-en": "मला fever आणि खोकला आहे, उलटी नाही.",
        "hi-Latn": "mujhe bukhar aur khansi hai, ulti nahi hai",
        "mr-Latn": "mala taap aani khokla ahe, ulti nahi",
    }
    sigs = {k: _canonical_active_signature(v) for k, v in cases.items()}
    expected_sig = [("E_201", "PRESENT"), ("E_211", "ABSENT"), ("E_91", "PRESENT")]
    for lang_k, sig in sigs.items():
        assert sig == expected_sig, f"Parity mismatch for {lang_k}: got {sig}, expected {expected_sig}"

    # Verify live Bayesian engine produces identical posterior & next EIG question across confirmed canonical evidence
    posteriors = {}
    next_qs = {}
    with TestClient(app) as client:
        for lang_k in ("en", "hi", "mr", "hi-en", "mr-en"):
            st_resp = client.post("/api/v1/assessment/start", json={"age": 34, "sex": "F", "chief_complaint": "fever"})
            assert st_resp.status_code == 200, st_resp.text
            st = st_resp.json()
            sid, tok = st["session_id"], st["session_token"]
            hdr = {"X-Session-Token": tok}
            rev = st["revision"]
            already = {m.get("evidence_id") for m in st.get("mapped_initial_evidence", [])}
            for eid, pstat in sigs[lang_k]:
                if eid in already:
                    continue
                ans = client.post(
                    f"/api/v1/assessment/{sid}/answer",
                    headers=hdr,
                    json={"evidence_id": eid, "presence_status": pstat, "expected_revision": rev},
                )
                assert ans.status_code == 200, ans.text
                rev = ans.json()["revision"]
            diff = client.get(f"/api/v1/assessment/{sid}/differential?top_k=5", headers=hdr).json()
            nq = client.get(f"/api/v1/assessment/{sid}/next-question", headers=hdr).json()
            cand_key = "top_candidates" if "top_candidates" in diff else "candidates"
            posteriors[lang_k] = {
                x.get("canonical_name", x.get("disease_id")): float(x.get("calibrated_benchmark_score", x.get("probability", 0.0)))
                for x in diff[cand_key]
            }
            next_qs[lang_k] = nq.get("next_question", nq).get("evidence_id") if isinstance(nq.get("next_question", nq), dict) else nq.get("evidence_id")

            # Verify mid-session language switch does NOT change confirmed evidence, posterior, or revision
            lp = client.post(
                f"/api/v1/language/{sid}/preferences",
                headers=hdr,
                json={"interface_language": "mr", "response_language": "mr", "input_language": "MARATHI"},
            )
            assert lp.status_code == 200
            assert lp.json()["evidence_mutated"] is False
            assert lp.json()["posterior_mutated"] is False
            assert lp.json()["clinical_revision_unchanged"] is True

            state_after = client.get(f"/api/v1/assessment/{sid}/state", headers=hdr).json()
            assert state_after["revision"] == rev
            diff_after = client.get(f"/api/v1/assessment/{sid}/differential?top_k=5", headers=hdr).json()
            post_after = {
                x.get("canonical_name", x.get("disease_id")): float(x.get("calibrated_benchmark_score", x.get("probability", 0.0)))
                for x in diff_after[cand_key]
            }
            assert post_after == posteriors[lang_k]
            client.delete(f"/api/v1/assessment/{sid}", headers=hdr)

    ref_p = posteriors["en"]
    ref_q = next_qs["en"]
    max_delta = 0.0
    for lang_k in ("hi", "mr", "hi-en", "mr-en"):
        assert set(posteriors[lang_k].keys()) == set(ref_p.keys())
        for cond, pv in ref_p.items():
            max_delta = max(max_delta, abs(posteriors[lang_k][cond] - pv))
        assert next_qs[lang_k] == ref_q
    assert max_delta < 1e-12

    out = ROOT / "artifacts" / "multilingual_v7_1" / "evaluation" / "cross_language_parity_results.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({
        "canonical_signature_expected": expected_sig,
        "signatures_by_language": sigs,
        "max_posterior_delta": max_delta,
        "next_eig_question_all_languages": ref_q,
        "top_candidates_en": ref_p,
        "parity_exact": True,
    }, indent=2, ensure_ascii=False), encoding="utf-8")


def test_language_endpoints_strict_validation_and_no_auto_commit() -> None:
    with TestClient(app) as client:
        cap = client.get("/api/v1/language/capabilities")
        assert cap.status_code == 200
        assert cap.json()["offline_only"] is True

        an = client.post(
            "/api/v1/language/analyze",
            json={"text": "मला छातीत दुखतंय आणि धाप लागतेय.", "input_language": "AUTO", "response_language": "mr"},
        )
        assert an.status_code == 200
        body = an.json()
        assert body["detected_language"] == "mr"
        assert body["evidence_mutated"] is False
        assert any(f["rule_id"] == "RF_ACUTE_CHEST_CARDIORESPIRATORY" for f in body["safety_flags"])

        # extra="forbid" rejects unexpected fields
        bad = client.post("/api/v1/language/analyze", json={"text": "fever", "override_confirmed": True})
        assert bad.status_code == 422

        loc = client.post("/api/v1/language/localize-response", json={"template_key": "SAFETY_ESCALATION", "response_language": "hi"})
        assert loc.status_code == 200
        assert "आपातकालीन" in loc.json()["text"]
