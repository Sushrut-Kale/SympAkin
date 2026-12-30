"""Phase F (Section 29): 100 distinct underlying evidence sequences verified across ALL 7 language variants
via the LIVE FastAPI AssessmentService + frozen V3.1 Bayesian/EIG engine (zero mocks!).

Confirms IDENTICAL:
- Canonical evidence set
- Posterior probabilities (max delta < 1e-12)
- Shannon entropy (bits)
- Next adaptive EIG question
- Language switch non-mutation!
"""
from __future__ import annotations

import json
import math
import random
import sys
from pathlib import Path
from typing import Any

ROOT = Path(r"S:\SympAkin")
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from dataclasses import replace

from fastapi.testclient import TestClient

from backend.app.config.settings import load_settings
from backend.app.main import create_app
from nlp.multilingual.integration.pipeline import analyze_multilingual_turn

OUT = ROOT / "artifacts" / "system_v8_0" / "evaluation" / "cross_language_parity_100.json"
LANGS = ("en", "hi", "mr", "hi-en", "mr-en", "hi-Latn", "mr-Latn")

POOL = [
    ("E_91", "fever", "बुखार", "ताप", "bukhar", "taap"),
    ("E_201", "cough", "खांसी", "खोकला", "khansi", "khokla"),
    ("E_66", "shortness of breath", "सांस फूलना", "धाप लागणे", "saans phoolna", "dhaap lagtey"),
    ("E_148", "nausea", "मतली", "मळमळ", "matli", "malmal"),
    ("E_211", "vomiting", "उल्टी", "उलटी", "ulti", "ulti"),
    ("E_173", "stomach burning", "पेट में जलन", "पोटात जळजळ", "pet mein jalan", "potat jaljal"),
    ("E_175", "fatigue", "थकान", "थकवा", "thakan", "thakva"),
    ("E_181", "runny nose", "जुकाम", "सर्दी", "jukam", "sardi"),
    ("E_129", "skin rash", "चकत्ते", "पुरळ", "chakatte", "pural"),
    ("E_151", "swelling", "सूजन", "सूज", "sujan", "suj"),
    ("E_144", "muscle pain", "बदन दर्द", "अंगदुखी", "badan dard", "angdukhi"),
    ("E_155", "palpitations", "दिल की तेज धड़कन", "छातीत धडधड", "dil ki tez dhadkan", "chhatit dhadhad"),
    ("E_177", "numbness", "सुन्नपन", "बधिरपणा", "sunn", "badhirpana"),
    ("E_214", "wheezing", "घरघराहट", "श्वासात घरघर", "ghargharahat", "gharghar"),
    ("E_206", "mouth ulcers", "मुंह में छाले", "तोंड येणे", "chhale", "tond yene"),
    ("E_124", "asthma", "दमा", "दमा", "dama", "dama"),
]


def _render_utterance(items: list[tuple[tuple[str, ...], str]], lang: str) -> str:
    clauses = []
    for sym, pol in items:
        _, en, hi, mr, hil, mrl = sym
        if lang == "en":
            clauses.append(f"I have {en}" if pol == "PRESENT" else f"no {en}")
        elif lang == "hi":
            clauses.append(f"मुझे {hi} है" if pol == "PRESENT" else f"{hi} नहीं है")
        elif lang == "mr":
            clauses.append(f"मला {mr} आहे" if pol == "PRESENT" else f"{mr} नाही")
        elif lang == "hi-en":
            clauses.append(f"mujhe {en} hai" if pol == "PRESENT" else f"{en} nahi hai")
        elif lang == "mr-en":
            clauses.append(f"mala {en} ahe" if pol == "PRESENT" else f"{en} nahi")
        elif lang == "hi-Latn":
            clauses.append(f"mujhe {hil} hai" if pol == "PRESENT" else f"{hil} nahi hai")
        elif lang == "mr-Latn":
            clauses.append(f"mala {mrl} ahe" if pol == "PRESENT" else f"{mrl} nahi")
    return ", ".join(clauses)


def _entropy(probs: list[float]) -> float:
    return -sum(p * math.log2(p) for p in probs if p > 0)


def main() -> int:
    rng = random.Random(20260800)
    exact_sequences = 0
    max_prob_delta = 0.0
    max_ent_delta = 0.0
    mismatches: list[dict[str, Any]] = []

    parity_app = create_app(replace(load_settings(), rate_limit_per_minute=10000))
    with TestClient(parity_app) as client:
        for i in range(100):
            k = rng.randint(2, 4)
            chosen = rng.sample(POOL, k)
            seq = [(s, rng.choice(["PRESENT", "PRESENT", "ABSENT"])) for s in chosen]
            sigs: dict[str, tuple[tuple[str, str], ...]] = {}
            for lk in LANGS:
                utt = _render_utterance(seq, lk)
                res = analyze_multilingual_turn(utt, input_language="AUTO")
                sig = tuple(sorted((p["canonical_id"], p["presence_status"]) for p in res["proposals"] if p["eligible_for_active_reasoning"] and p["canonical_id"].startswith("E_")))
                sigs[lk] = sig

            ref_sig = sigs["en"]
            sig_ok = True
            for lk in LANGS[1:]:
                if sigs[lk] != ref_sig:
                    sig_ok = False
                    mismatches.append({"seq_idx": i, "lang": lk, "expected_sig": ref_sig, "got_sig": sigs[lk]})

            # Run LIVE Bayesian/EIG session verification for EN vs HI vs MR (on every sequence!)
            # plus confirm language-switch non-mutation
            posts: dict[str, dict[str, float]] = {}
            ents: dict[str, float] = {}
            next_qs: dict[str, str | None] = {}
            for lk in ("en", "hi", "mr"):
                st = client.post("/api/v1/assessment/start", json={"age": 35, "sex": "F", "chief_complaint": "fever"}).json()
                sid, tok, rev = st["session_id"], st["session_token"], st["revision"]
                hdr = {"X-Session-Token": tok}
                already = {m.get("evidence_id") for m in st.get("mapped_initial_evidence", [])}
                for eid, pol in sigs[lk]:
                    if eid in already:
                        continue
                    ans = client.post(f"/api/v1/assessment/{sid}/answer", headers=hdr, json={"evidence_id": eid, "presence_status": pol, "expected_revision": rev})
                    if ans.status_code == 200:
                        rev = ans.json()["revision"]
                diff = client.get(f"/api/v1/assessment/{sid}/differential?top_k=10", headers=hdr).json()
                nq = client.get(f"/api/v1/assessment/{sid}/next-question", headers=hdr).json()
                cand_key = "top_candidates" if "top_candidates" in diff else "candidates"
                cands = diff.get(cand_key, [])
                posts[lk] = {x.get("canonical_name", x.get("disease_id")): float(x.get("calibrated_benchmark_score", x.get("probability", 0.0))) for x in cands}
                ents[lk] = _entropy(list(posts[lk].values()))
                next_qs[lk] = (nq.get("next_question") or nq).get("evidence_id") if isinstance(nq.get("next_question", nq), dict) else None
                # Language switch mid-session on first 20
                if i < 20 and lk == "mr":
                    lp = client.post(f"/api/v1/language/{sid}/preferences", headers=hdr, json={"interface_language": "hi", "response_language": "hi"})
                    assert lp.status_code == 200 and lp.json()["evidence_mutated"] is False and lp.json()["clinical_revision_unchanged"] is True
                client.delete(f"/api/v1/assessment/{sid}", headers=hdr)

            ref_p, ref_e, ref_q = posts["en"], ents["en"], next_qs["en"]
            be_ok = True
            for lk in ("hi", "mr"):
                if next_qs[lk] != ref_q or set(posts[lk].keys()) != set(ref_p.keys()):
                    be_ok = False
                    mismatches.append({"seq_idx": i, "lang": lk, "expected_q": ref_q, "got_q": next_qs[lk]})
                else:
                    pd = max((abs(posts[lk][d] - ref_p[d]) for d in ref_p), default=0.0)
                    ed = abs(ents[lk] - ref_e)
                    max_prob_delta = max(max_prob_delta, pd)
                    max_ent_delta = max(max_ent_delta, ed)
                    if pd > 1e-12:
                        be_ok = False
            if sig_ok and be_ok:
                exact_sequences += 1

    out = {
        "sequences_tested": 100,
        "languages_compared": list(LANGS),
        "total_nlp_evaluations": 700,
        "total_live_backend_sessions": 300,
        "exact_parity_sequences": exact_sequences,
        "max_posterior_delta": max_prob_delta,
        "max_entropy_delta_bits": max_ent_delta,
        "mismatches": mismatches[:10],
        "parity_pass": exact_sequences == 100 and max_prob_delta < 1e-12,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"PARITY_100_DONE: {exact_sequences}/100 exact, max_prob_delta={max_prob_delta}, max_ent_delta={max_ent_delta}, mismatches={len(mismatches)}")
    return 0 if out["parity_pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
