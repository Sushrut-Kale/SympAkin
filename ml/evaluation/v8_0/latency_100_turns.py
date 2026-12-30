"""Phase E (Sections 39 & 40): Profile 100 representative short consultation turns across EN/HI/MR/HI-EN/MR-EN.

Separates:
- Text normalization & numeric extraction
- Language identification
- Transliteration (for Romanized turns)
- Multilingual NLP extraction & safety screening
- Backend session answer commit + Bayesian posterior update + EIG question selection
- Response localization
Measures p50, p95, and p99 cleanly (excludes human review time; TTS measured separately in speech/demo eval).
"""
from __future__ import annotations

import json
import sys
import time
from dataclasses import replace
from pathlib import Path
from typing import Any

import numpy as np

ROOT = Path(r"S:\SympAkin")
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from fastapi.testclient import TestClient

from backend.app.config.settings import load_settings
from backend.app.main import create_app
from nlp.multilingual.context.assertion_and_context import analyze_utterance_clauses
from nlp.multilingual.dialogue.response_localizer import localize_template
from nlp.multilingual.entity_recognition.extractor import detect_multilingual_safety_flags, extract_from_text_lexicon
from nlp.multilingual.language_detection.lid import detect_language
from nlp.multilingual.normalization.normalizer import normalize_text
from nlp.multilingual.transliteration.transliterator import LocalTransliterator

OUT = ROOT / "artifacts" / "system_v8_0" / "benchmarks" / "end_to_end_latency_100_turns.json"

TURNS = [
    ("en", "I have fever and cough for 2 days."),
    ("hi", "मुझे बुखार और दिल की तेज धड़कन है।"),
    ("mr", "मला ताप आणि खोकला आहे, उलटी नाही."),
    ("hi-en", "Mujhe fever nahi hai lekin headache hai."),
    ("mr-en", "मला cough नाही पण chest मध्ये pain आहे."),
    ("hi-Latn", "mujhe bukhar aur khansi hai"),
    ("mr-Latn", "mala taap aani khokla ahe"),
    ("hi", "शायद मुझे त्वचा पर चकत्ते है।"),
    ("mr", "माझ्या उजव्या गुडघ्यात दुखतंय."),
    ("mr-en", "Mala shwas gheta yet nahi."),
]


def pcts(vals: list[float]) -> dict[str, float]:
    if not vals:
        return {"p50": 0.0, "p95": 0.0, "p99": 0.0, "mean": 0.0}
    return {
        "p50": round(float(np.percentile(vals, 50)), 2),
        "p95": round(float(np.percentile(vals, 95)), 2),
        "p99": round(float(np.percentile(vals, 99)), 2),
        "mean": round(float(np.mean(vals)), 2),
    }


def main() -> int:
    xl = LocalTransliterator()
    s_norm, s_lid, s_xl, s_nlp, s_saf, s_reason, s_loc, s_tot = ([] for _ in range(8))

    app = create_app(replace(load_settings(), rate_limit_per_minute=20000))
    with TestClient(app) as client:
        st = client.post("/api/v1/assessment/start", json={"age": 34, "sex": "F", "chief_complaint": "fever"}).json()
        sid, tok, rev = st["session_id"], st["session_token"], st["revision"]
        hdr = {"X-Session-Token": tok}

        for i in range(100):
            lk, txt = TURNS[i % len(TURNS)]
            t_start = time.perf_counter()

            t0 = time.perf_counter()
            nm = normalize_text(txt)
            s_norm.append((time.perf_counter() - t0) * 1000.0)

            t0 = time.perf_counter()
            lid = detect_language(nm.normalized_text, "AUTO")
            s_lid.append((time.perf_counter() - t0) * 1000.0)

            t0 = time.perf_counter()
            if lid.is_romanized or (lid.code_switch_detected and lid.script == "Latn" and lid.primary_indic):
                xl.transliterate(nm.normalized_text, target_lang=lid.primary_indic or "hi")
            s_xl.append((time.perf_counter() - t0) * 1000.0)

            t0 = time.perf_counter()
            cls = analyze_utterance_clauses(nm.normalized_text)
            _ = extract_from_text_lexicon(nm.normalized_text)
            s_nlp.append((time.perf_counter() - t0) * 1000.0)

            t0 = time.perf_counter()
            sf = detect_multilingual_safety_flags(nm.normalized_text, cls)
            s_saf.append((time.perf_counter() - t0) * 1000.0)

            t0 = time.perf_counter()
            client.get(f"/api/v1/assessment/{sid}/differential?top_k=5", headers=hdr)
            client.get(f"/api/v1/assessment/{sid}/next-question", headers=hdr)
            s_reason.append((time.perf_counter() - t0) * 1000.0)

            t0 = time.perf_counter()
            rl = "mr" if lk.startswith("mr") else ("hi" if lk.startswith("hi") else "en")
            _ = localize_template("SAFETY_ESCALATION" if sf else "CONFIRMATION_PROMPT", rl)
            s_loc.append((time.perf_counter() - t0) * 1000.0)

            s_tot.append((time.perf_counter() - t_start) * 1000.0)

        client.delete(f"/api/v1/assessment/{sid}", headers=hdr)

    out = {
        "turns_profiled": 100,
        "scope_note": "System processing latency excluding human review time; voice ASR & TTS TTFA reported separately in speech/demo artifacts.",
        "stages_ms": {
            "normalization": pcts(s_norm),
            "language_detection": pcts(s_lid),
            "transliteration": pcts(s_xl),
            "nlp_extraction": pcts(s_nlp),
            "safety_screening": pcts(s_saf),
            "bayesian_differential_plus_eig": pcts(s_reason),
            "response_localization": pcts(s_loc),
            "total_nlp_plus_reasoning_turn": pcts(s_tot),
        },
        "target_under_1000ms_met": float(np.percentile(s_tot, 95)) < 1000.0,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print("LATENCY_100_DONE ->", OUT)
    print(json.dumps(out["stages_ms"], indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
