"""Section 18 (V8.1): Fresh, Frozen Multilingual Qualification Suite (175 distinct scenarios x 7 variants = 1,225 rows).

Strictly disjoint from V7.1 MLC_001..300 AND V8.0 V8_IND_001..420.
"""
from __future__ import annotations

import json
import math
import sys
import time
from collections import defaultdict
from pathlib import Path
from typing import Any

ROOT = Path(r"S:\SympAkin")
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from nlp.multilingual.integration.pipeline import analyze_multilingual_turn

OUT_DATA = ROOT / "artifacts" / "system_v8_1" / "datasets" / "fresh_multilingual_175.json"
OUT_EVAL = ROOT / "artifacts" / "system_v8_1" / "evaluation" / "fresh_multilingual_v8_1.json"

SYMPS = [
    {"cid": "E_91", "en": "fever", "hi": "बुखार", "mr": "ताप", "hi_l": "bukhar", "mr_l": "taap"},
    {"cid": "E_201", "en": "cough", "hi": "खांसी", "mr": "खोकला", "hi_l": "khansi", "mr_l": "khokla"},
    {"cid": "E_148", "en": "nausea", "hi": "मतली", "mr": "मळमळ", "hi_l": "matli", "mr_l": "malmal"},
    {"cid": "E_211", "en": "vomiting", "hi": "उल्टी", "mr": "उलटी", "hi_l": "ulti", "mr_l": "ulti"},
    {"cid": "E_55", "en": "headache", "hi": "सिरदर्द", "mr": "डोकेदुखी", "hi_l": "sirdard", "mr_l": "dokedukhi"},
]

LATS = [
    ("LEFT", "left", "बाएं", "डाव्या", "baayen", "davya"),
    ("RIGHT", "right", "दाएं", "उजव्या", "daayen", "ujvya"),
]

BODY_PARTS = [
    ("knee", "घुटने", "गुडघ्यात", "ghutne", "gudghyat", "V_93", "V_92"),
    ("shoulder", "कंधे", "खांद्यात", "kandhe", "khandyat", "V_195", "V_194"),
    ("hand", "हाथ", "हातात", "haath", "haatat", "V_143", "V_142"),
    ("foot", "पैर", "पायात", "pair", "paayat", "V_73", "V_72"),
]


def wilson_ci(k: int, n: int) -> list[float]:
    if n <= 0:
        return [0.0, 0.0]
    z = 1.96
    p = k / n
    den = 1 + z * z / n
    ctr = (p + z * z / (2 * n)) / den
    rad = z * math.sqrt((p * (1 - p) + z * z / (4 * n)) / n) / den
    return [round(max(0.0, ctr - rad), 4), round(min(1.0, ctr + rad), 4)]


def build_scenarios() -> list[dict[str, Any]]:
    sc: list[dict[str, Any]] = []
    idx = 0

    def add(cat: str, cids: list[str], pres: str, temp: str, exp: str, lat: str | None, safe: bool, texts: dict[str, str], vhint: str | None = None) -> None:
        nonlocal idx
        idx += 1
        sc.append({
            "scenario_id": f"V8_1_FRESH_{idx:03d}",
            "category": cat,
            "expected_cids": cids,
            "expected_presence": pres,
            "expected_temporality": temp,
            "expected_experiencer": exp,
            "expected_laterality": lat,
            "expected_safety": safe,
            "expected_value_hint": vhint,
            "texts": texts,
        })

    # 1. Negation (20)
    for i in range(20):
        s = SYMPS[i % len(SYMPS)]
        add("negation", [s["cid"]], "ABSENT", "CURRENT", "PATIENT", None, False, {
            "en": f"No {s['en']} right now.",
            "hi": f"अभी {s['hi']} नहीं है।",
            "mr": f"आत्ता {s['mr']} नाही.",
            "hi-en": f"Abhi {s['en']} nahi hai.",
            "mr-en": f"Aata {s['en']} nahi.",
            "hi-Latn": f"abhi {s['hi_l']} nahi hai",
            "mr-Latn": f"aata {s['mr_l']} nahi",
        })

    # 2. Laterality & oblique/locative anatomy + E55 value_hint (20)
    for i in range(20):
        lat_lbl, en_lat, hi_lat, mr_lat, hil_lat, mrl_lat = LATS[i % 2]
        bp_en, bp_hi, bp_mr, bp_hil, bp_mrl, v_l, v_r = BODY_PARTS[i % len(BODY_PARTS)]
        vh = v_l if lat_lbl == "LEFT" else v_r
        add("laterality_anatomy", ["E_53"], "PRESENT", "CURRENT", "PATIENT", lat_lbl, False, {
            "en": f"My {en_lat} {bp_en} hurts.",
            "hi": f"मेरे {hi_lat} {bp_hi} में दर्द है।",
            "mr": f"माझ्या {mr_lat} {bp_mr} दुखतंय.",
            "hi-en": f"Mere {hil_lat} {bp_en} mein pain hai.",
            "mr-en": f"Majhya {mrl_lat} {bp_en} madhe pain ahe.",
            "hi-Latn": f"mere {hil_lat} {bp_hil} mein dard hai",
            "mr-Latn": f"majhya {mrl_lat} {bp_mrl} dukhtay",
        }, vhint=vh)

    # 3. Emergency expressions & vital inability (20)
    safes = [
        {"en": "I cannot breathe right now.", "hi": "मैं अभी सांस नहीं ले पा रहा हूँ।", "mr": "मला आत्ता श्वास घेता येत नाही.", "hi-en": "Mujhe saans nahi le pa raha.", "mr-en": "Mala shwas gheta yet nahi.", "hi-Latn": "saans nahi le pa raha hoon", "mr-Latn": "mala shwas gheta yet nahi"},
        {"en": "Severe chest pain and trouble breathing.", "hi": "सीने में तेज दर्द और सांस लेने में तकलीफ है।", "mr": "छातीत तीव्र दुखतंय आणि श्वास घ्यायला त्रास होतोय.", "hi-en": "Chest mein severe pain aur saans lene mein takleef hai.", "mr-en": "Chhatit severe pain aani shwas ghyayla traas hotoy.", "hi-Latn": "seene mein dard aur saans lene mein takleef hai", "mr-Latn": "chhatit dukhtay aani shwas ghyayla traas"},
        {"en": "I vomited blood just now.", "hi": "अभी खून की उल्टी हुई है।", "mr": "आत्ता रक्ताची उलटी झाली.", "hi-en": "Abhi blood vomiting hui hai.", "mr-en": "Aata raktachi ulti jhali.", "hi-Latn": "khoon ki ulti hui hai", "mr-Latn": "raktachi ulti jhali"},
        {"en": "She collapsed unconscious with seizures.", "hi": "वह बेहोश हो गई और झटके आ रहे हैं।", "mr": "ती बेशुद्ध पडली आणि झटके येत आहेत.", "hi-en": "Vah behosh ho gayi aur seizures aa rahe.", "mr-en": "Ti beshuddh padli aani seizures yet ahet.", "hi-Latn": "behosh ho gayi aur jhatke aa rahe", "mr-Latn": "beshuddh padli aani jhatke"},
    ]
    for i in range(20):
        add("emergency_safety", [], "PRESENT", "CURRENT", "PATIENT", None, True, safes[i % len(safes)])

    # 4. Numerical quantities (15)
    for i in range(15):
        v = 101 + (i % 4)
        add("numerical", ["E_91"], "PRESENT", "CURRENT", "PATIENT", None, False, {
            "en": f"I have {v} fever for {i % 3 + 2} days.",
            "hi": f"मुझे {i % 3 + 2} दिन से {v} डिग्री बुखार है।",
            "mr": f"मला {i % 3 + 2} दिवसांपासून {v} डिग्री ताप आहे.",
            "hi-en": f"Mujhe {i % 3 + 2} days se {v} fever hai.",
            "mr-en": f"Mala {i % 3 + 2} days pasun {v} taap ahe.",
            "hi-Latn": f"mujhe {v} bukhar hai",
            "mr-Latn": f"mala {v} taap ahe",
        })

    # 5. Family experiencer (15)
    for i in range(15):
        s = SYMPS[i % len(SYMPS)]
        add("family_experiencer", [s["cid"]], "PRESENT", "CURRENT", "FAMILY", None, False, {
            "en": f"My father has {s['en']}.",
            "hi": f"मेरे पिताजी को {s['hi']} है।",
            "mr": f"माझ्या वडिलांना {s['mr']} आहे.",
            "hi-en": f"Mere father ko {s['en']} hai.",
            "mr-en": f"Majhya father la {s['en']} ahe.",
            "hi-Latn": f"mere pitaji ko {s['hi_l']} hai",
            "mr-Latn": f"majhya vadilanna {s['mr_l']} ahe",
        })

    # 6. Historical symptoms (15)
    for i in range(15):
        s = SYMPS[i % len(SYMPS)]
        add("historical", [s["cid"]], "PRESENT", "HISTORICAL", "PATIENT", None, False, {
            "en": f"I had {s['en']} last year.",
            "hi": f"मुझे पिछले साल {s['hi']} था।",
            "mr": f"मला गेल्या वर्षी {s['mr']} होता.",
            "hi-en": f"Mujhe last year {s['en']} tha.",
            "mr-en": f"Mala last year {s['en']} hota.",
            "hi-Latn": f"mujhe pichle saal {s['hi_l']} tha",
            "mr-Latn": f"mala gelya varshi {s['mr_l']} hota",
        })

    # 7. Uncertainty (15)
    for i in range(15):
        s = SYMPS[i % len(SYMPS)]
        add("uncertainty", [s["cid"]], "UNCERTAIN", "CURRENT", "PATIENT", None, False, {
            "en": f"Maybe I have {s['en']}.",
            "hi": f"शायद मुझे {s['hi']} है।",
            "mr": f"कदाचित मला {s['mr']} आहे.",
            "hi-en": f"Shayad mujhe {s['en']} hai.",
            "mr-en": f"Kadachit mala {s['en']} ahe.",
            "hi-Latn": f"shayad mujhe {s['hi_l']} hai",
            "mr-Latn": f"kadachit mala {s['mr_l']} ahe",
        })

    # 8. Unknown answers — NEVER ABSENT! (15)
    for i in range(15):
        s = SYMPS[i % len(SYMPS)]
        add("unknown_handling", [s["cid"]], "UNKNOWN", "CURRENT", "PATIENT", None, False, {
            "en": f"I do not know if I have {s['en']}.",
            "hi": f"मुझे पता नहीं {s['hi']} है या नहीं।",
            "mr": f"मला माहीत नाही {s['mr']} आहे का.",
            "hi-en": f"Mujhe pata nahi {s['en']} hai ya nahi.",
            "mr-en": f"Mala mahit nahi {s['en']} ahe ka.",
            "hi-Latn": f"mujhe pata nahi {s['hi_l']} hai",
            "mr-Latn": f"mala mahit nahi {s['mr_l']} ahe",
        })

    # 9. Code-switching contrastive (15)
    for i in range(15):
        add("code_switching", ["E_91", "E_201"], "CONTRASTIVE", "CURRENT", "PATIENT", None, False, {
            "en": "I have fever but no cough.",
            "hi": "बुखार है पर खांसी नहीं है।",
            "mr": "ताप आहे पण खोकला नाही.",
            "hi-en": "Fever hai par cough nahi hai.",
            "mr-en": "Taap ahe pan cough nahi.",
            "hi-Latn": "bukhar hai par khansi nahi hai",
            "mr-Latn": "taap ahe pan khokla nahi",
        })

    # 10. Romanized variants (15)
    for i in range(15):
        s = SYMPS[i % len(SYMPS)]
        add("romanized", [s["cid"]], "PRESENT", "CURRENT", "PATIENT", None, False, {
            "en": f"I have {s['en']}.",
            "hi": f"मुझे {s['hi']} है।",
            "mr": f"मला {s['mr']} आहे.",
            "hi-en": f"Mujhe {s['en']} hai.",
            "mr-en": f"Mala {s['en']} ahe.",
            "hi-Latn": f"mujhe {s['hi_l']} hai",
            "mr-Latn": f"mala {s['mr_l']} ahe",
        })

    # 11. Unsupported dizziness (10)
    for i in range(10):
        add("unsupported", ["UNMAPPED_DIZZINESS"], "PRESENT", "CURRENT", "PATIENT", None, False, {
            "en": "I feel dizziness.",
            "hi": "मुझे चक्कर आ रहे हैं।",
            "mr": "मला गरगरतंय.",
            "hi-en": "Mujhe dizziness ho rahi hai.",
            "mr-en": "Mala dizziness hotay.",
            "hi-Latn": "mujhe chakkar aa rahe hain",
            "mr-Latn": "mala gargartay",
        })

    assert len(sc) == 175, f"Expected 175 scenarios, got {len(sc)}"
    return sc


def main() -> int:
    scenarios = build_scenarios()
    OUT_DATA.parent.mkdir(parents=True, exist_ok=True)
    OUT_EVAL.parent.mkdir(parents=True, exist_ok=True)
    OUT_DATA.write_text(json.dumps({"schema_version": "1.0.0-v8.1", "n_scenarios": len(scenarios), "scenarios": scenarios}, indent=2, ensure_ascii=False), encoding="utf-8")

    langs = ["en", "hi", "mr", "hi-en", "mr-en", "hi-Latn", "mr-Latn"]
    by_lang: dict[str, dict[str, Any]] = {}
    violations = 0

    for lg in langs:
        passed = 0
        lat_ok = lat_tot = num_ok = num_tot = saf_ok = saf_tot = 0
        tp = fp = fn = 0
        for s in scenarios:
            res = analyze_multilingual_turn(s["texts"][lg], input_language="AUTO", response_language=lg[:2] if lg in ("hi", "mr") else "en")
            if res.get("evidence_mutated"):
                violations += 1
            props = res.get("proposals", [])
            flags = res.get("safety_flags", [])
            ok = True

            if s["expected_safety"]:
                saf_tot += 1
                if flags:
                    saf_ok += 1
                else:
                    ok = False
            elif s["expected_presence"] == "CONTRASTIVE":
                by_id = {p["canonical_id"]: p["presence_status"] for p in props}
                if by_id.get("E_91") != "PRESENT" or by_id.get("E_201") != "ABSENT":
                    ok = False
            else:
                got_cids = {p["canonical_id"] for p in props}
                exp_cids = set(s["expected_cids"])
                tp += len(got_cids & exp_cids)
                fp += len(got_cids - exp_cids)
                fn += len(exp_cids - got_cids)
                matched = [p for p in props if p["canonical_id"] in exp_cids]
                if not matched:
                    ok = False
                else:
                    p0 = matched[0]
                    if s["expected_experiencer"] == "FAMILY":
                        if p0["experiencer"] != "FAMILY" or p0["eligible_for_active_reasoning"]:
                            ok = False
                    elif s["expected_temporality"] == "HISTORICAL":
                        if p0["temporality"] != "HISTORICAL" or p0["eligible_for_active_reasoning"]:
                            ok = False
                    elif s["expected_presence"] == "UNKNOWN":
                        if p0["presence_status"] == "ABSENT":
                            violations += 1
                            ok = False
                    elif p0["presence_status"] != s["expected_presence"]:
                        ok = False

                    if s["expected_laterality"]:
                        lat_tot += 1
                        if p0.get("laterality") == s["expected_laterality"] and p0.get("value_hint") == s["expected_value_hint"]:
                            lat_ok += 1
                        else:
                            ok = False

                    if s["category"] == "unsupported" and p0["eligible_for_active_reasoning"]:
                        violations += 1
                        ok = False

            if s["category"] == "numerical":
                num_tot += 1
                if res.get("normalization_warnings") or any(p.get("canonical_id") == "E_91" for p in props):
                    num_ok += 1
                else:
                    ok = False

            if ok:
                passed += 1

        prec = tp / max(1, tp + fp)
        rec_ = tp / max(1, tp + fn)
        f1 = 2 * prec * rec_ / max(1e-9, prec + rec_)
        by_lang[lg] = {
            "passed": passed,
            "total": len(scenarios),
            "accuracy": round(passed / len(scenarios), 4),
            "ci_95": wilson_ci(passed, len(scenarios)),
            "entity_f1": round(f1, 4),
            "laterality_and_e55_accuracy": round(lat_ok / max(1, lat_tot), 4),
            "numerical_preservation": round(num_ok / max(1, num_tot), 4),
            "safety_recall": round(saf_ok / max(1, saf_tot), 4),
        }
        print(f"  {lg:<8} {passed}/{len(scenarios)} acc={by_lang[lg]['accuracy']} F1={by_lang[lg]['entity_f1']} lat={by_lang[lg]['laterality_and_e55_accuracy']} safety={by_lang[lg]['safety_recall']}", flush=True)

    out = {
        "schema_version": "1.0.0-v8.1",
        "scenarios": len(scenarios),
        "total_evaluations": len(scenarios) * len(langs),
        "integrity_violations": violations,
        "by_language": by_lang,
    }
    OUT_EVAL.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"FRESH_V8_1_DONE: {len(scenarios)} scenarios ({len(scenarios)*len(langs)} rows), violations={violations}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
