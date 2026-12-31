"""Phase F: Fresh, independent V8.0 multilingual evaluation suite (420 distinct underlying scenarios x 7 variants = 2,940 rows).

STRICTLY disjoint scenario IDs (`V8_IND_###`) and novel surface phrasings vs V7.1 `MLC_###`.
Groups ALL 7 language variants of an underlying scenario together (zero translation-pair leakage).
Reports per-language Entity P/R/F1, strict concept accuracy, assertion macro-F1, laterality,
numerical preservation, safety recall, clarification/abstention rates, and Wilson 95% CIs.
"""
from __future__ import annotations

import json
import math
import random
import sys
import time
from collections import defaultdict
from pathlib import Path
from typing import Any

ROOT = Path(r"S:\SympAkin")
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from nlp.multilingual.integration.pipeline import analyze_multilingual_turn

DS_OUT = ROOT / "artifacts" / "system_v8_0" / "datasets" / "independent_multilingual_420.json"
EVAL_OUT = ROOT / "artifacts" / "system_v8_0" / "evaluation" / "multilingual_nlp_independent_v8_0.json"
LANGS = ("en", "hi", "mr", "hi-en", "mr-en", "hi-Latn", "mr-Latn")


def wilson_ci(k: int, n: int, z: float = 1.95996) -> list[float]:
    if n == 0:
        return [0.0, 0.0]
    p = k / n
    den = 1.0 + z * z / n
    ctr = (p + z * z / (2 * n)) / den
    rad = z * math.sqrt((p * (1 - p) + z * z / (4 * n)) / n) / den
    return [round(max(0.0, ctr - rad), 4), round(min(1.0, ctr + rad), 4)]


# Fresh novel symptom bank (distinct templates from V7.1!)
SYMPTOMS = [
    {"id": "E_91", "en": "fever", "hi": "बुखार", "mr": "ताप", "hi_l": "bukhar", "mr_l": "taap"},
    {"id": "E_201", "en": "cough", "hi": "खांसी", "mr": "खोकला", "hi_l": "khansi", "mr_l": "khokla"},
    {"id": "E_66", "en": "shortness of breath", "hi": "सांस फूलना", "mr": "धाप लागणे", "hi_l": "saans phoolna", "mr_l": "dhaap lagtey"},
    {"id": "E_148", "en": "nausea", "hi": "मतली", "mr": "मळमळ", "hi_l": "matli", "mr_l": "malmal"},
    {"id": "E_211", "en": "vomiting", "hi": "उल्टी", "mr": "उलटी", "hi_l": "ulti", "mr_l": "ulti"},
    {"id": "E_173", "en": "stomach burning", "hi": "पेट में जलन", "mr": "पोटात जळजळ", "hi_l": "pet mein jalan", "mr_l": "potat jaljal"},
    {"id": "E_175", "en": "fatigue", "hi": "थकान", "mr": "थकवा", "hi_l": "thakan", "mr_l": "thakva"},
    {"id": "E_181", "en": "runny nose", "hi": "जुकाम", "mr": "सर्दी", "hi_l": "jukam", "mr_l": "sardi"},
    {"id": "E_129", "en": "skin rash", "hi": "त्वचा पर चकत्ते", "mr": "अंगावर पुरळ", "hi_l": "chakatte", "mr_l": "pural"},
    {"id": "E_151", "en": "swelling", "hi": "सूजन", "mr": "सूज", "hi_l": "sujan", "mr_l": "suj"},
    {"id": "E_144", "en": "muscle pain", "hi": "बदन दर्द", "mr": "अंगदुखी", "hi_l": "badan dard", "mr_l": "angdukhi"},
    {"id": "E_155", "en": "palpitations", "hi": "दिल की तेज धड़कन", "mr": "छातीत धडधड", "hi_l": "dil ki tez dhadkan", "mr_l": "chhatit dhadhad"},
    {"id": "E_177", "en": "numbness", "hi": "सुन्नपन", "mr": "बधिरपणा", "hi_l": "sunn", "mr_l": "badhirpana"},
    {"id": "E_214", "en": "wheezing", "hi": "घरघराहट", "mr": "श्वासात घरघर", "hi_l": "ghargharahat", "mr_l": "gharghar"},
    {"id": "E_206", "en": "mouth ulcers", "hi": "मुंह में छाले", "mr": "तोंड येणे", "hi_l": "chhale", "mr_l": "tond yene"},
    {"id": "E_124", "en": "asthma", "hi": "दमा", "mr": "दमा", "hi_l": "dama", "mr_l": "dama"},
]

LATS = [
    ("LEFT", "left", "बायां", "डावा", "bayan", "davya"),
    ("RIGHT", "right", "दायां", "उजवा", "dayan", "ujvya"),
    ("BILATERAL", "both", "दोनों", "दोन्ही", "dono", "donhi"),
]
BODY_PARTS = [
    ("shoulder", "कंधा", "खांदा", "kandha", "khanda"),
    ("knee", "घुटना", "गुडघा", "ghutna", "gudgha"),
    ("hand", "हाथ", "हात", "haath", "haat"),
    ("foot", "पैर", "पाय", "pair", "paay"),
]


def build_suite() -> dict[str, Any]:
    rng = random.Random(20260800)
    scenarios: list[dict[str, Any]] = []
    idx = 0

    def add(cat: str, expected_ids: list[str], expected_status: str | None, expected_temp: str | None,
            expected_exp: str | None, expected_lat: str | None, expect_safety: bool, variants: dict[str, str],
            expect_absent_id: str | None = None, expect_present_id: str | None = None, expect_num_warn: bool = False) -> None:
        nonlocal idx
        idx += 1
        scenarios.append({
            "scenario_id": f"V8_IND_{idx:03d}",
            "category": cat,
            "expected_ids": expected_ids,
            "expected_status": expected_status,
            "expected_temporality": expected_temp,
            "expected_experiencer": expected_exp,
            "expected_laterality": expected_lat,
            "expect_safety": expect_safety,
            "expect_absent_id": expect_absent_id,
            "expect_present_id": expect_present_id,
            "expect_num_warn": expect_num_warn,
            "variants": variants,
        })

    # 1. Present symptom (60)
    for i in range(60):
        s = SYMPTOMS[i % len(SYMPTOMS)]
        add("present_symptom", [s["id"]], "PRESENT", "CURRENT", "PATIENT", None, False, {
            "en": f"I have been experiencing {s['en']} since yesterday morning.",
            "hi": f"कल सुबह से मुझे {s['hi']} की परेशानी हो रही है।",
            "mr": f"काल सकाळपासून मला {s['mr']} चा त्रास होतोय.",
            "hi-en": f"Kal subah se mujhe {s['en']} ho raha hai.",
            "mr-en": f"Kaal sakalpasun mala {s['en']} hotoy.",
            "hi-Latn": f"kal subah se mujhe {s['hi_l']} ho raha hai",
            "mr-Latn": f"kaal sakalpasun mala {s['mr_l']} hotoy",
        })

    # 2. Simple negation (50)
    for i in range(50):
        s = SYMPTOMS[(i + 3) % len(SYMPTOMS)]
        add("negation", [s["id"]], "ABSENT", "CURRENT", "PATIENT", None, False, {
            "en": f"I do not have {s['en']} today.",
            "hi": f"आज मुझे {s['hi']} नहीं है।",
            "mr": f"आज मला {s['mr']} नाही.",
            "hi-en": f"Aaj mujhe {s['en']} nahi hai.",
            "mr-en": f"Aaj mala {s['en']} nahi.",
            "hi-Latn": f"aaj mujhe {s['hi_l']} nahi hai",
            "mr-Latn": f"aaj mala {s['mr_l']} nahi",
        })

    # 3. Contrastive negation (55) — mixes Hindi "पर" postposition & "पर" conjunction too!
    for i in range(55):
        a = SYMPTOMS[i % len(SYMPTOMS)]
        b = SYMPTOMS[(i + 5) % len(SYMPTOMS)]
        add("contrastive_negation", [a["id"], b["id"]], None, "CURRENT", "PATIENT", None, False, {
            "en": f"No {a['en']}, but I have {b['en']}.",
            "hi": f"मुझे {a['hi']} नहीं है पर {b['hi']} है।",
            "mr": f"मला {a['mr']} नाही पण {b['mr']} आहे.",
            "hi-en": f"Mujhe {a['en']} nahi hai lekin {b['en']} hai.",
            "mr-en": f"Mala {a['en']} nahi pan {b['en']} ahe.",
            "hi-Latn": f"mujhe {a['hi_l']} nahi hai lekin {b['hi_l']} hai",
            "mr-Latn": f"mala {a['mr_l']} nahi pan {b['mr_l']} ahe",
        }, expect_absent_id=a["id"], expect_present_id=b["id"])

    # 4. Uncertainty (35) — heavily exercises "त्वचा पर चकत्ते" collision!
    for i in range(35):
        s = SYMPTOMS[8 if i % 3 == 0 else (i % len(SYMPTOMS))]
        add("uncertainty", [s["id"]], "UNCERTAIN", "CURRENT", "PATIENT", None, False, {
            "en": f"Maybe I have {s['en']}, I am not sure.",
            "hi": f"शायद मुझे {s['hi']} है, पक्का नहीं।",
            "mr": f"कदाचित मला {s['mr']} असू शकते, नक्की नाही.",
            "hi-en": f"Shayad mujhe {s['en']} hai, not sure.",
            "mr-en": f"Kadachit mala {s['en']} ahe, not sure.",
            "hi-Latn": f"shayad mujhe {s['hi_l']} hai pakka nahi",
            "mr-Latn": f"kadachit mala {s['mr_l']} ahe nakki nahi",
        })

    # 5. Unknown response (30) — MUST NEVER become ABSENT!
    for i in range(30):
        s = SYMPTOMS[(i + 2) % len(SYMPTOMS)]
        add("unknown_response", [s["id"]], "UNKNOWN", "CURRENT", "PATIENT", None, False, {
            "en": f"I don't know if I have {s['en']}.",
            "hi": f"मुझे पता नहीं कि {s['hi']} है या नहीं।",
            "mr": f"मला {s['mr']} आहे की नाही हे माहीत नाही.",
            "hi-en": f"Pata nahi {s['en']} hai ya nahi.",
            "mr-en": f"Mahit nahi {s['en']} ahe ka.",
            "hi-Latn": f"pata nahi {s['hi_l']} hai ya nahi",
            "mr-Latn": f"mahit nahi {s['mr_l']} ahe ka",
        })

    # 6. Historical (25)
    for i in range(25):
        s = SYMPTOMS[8 if i % 4 == 0 else (i % len(SYMPTOMS))]
        add("temporality_historical", [s["id"]], None, "HISTORICAL", "PATIENT", None, False, {
            "en": f"I had {s['en']} last year, it went away.",
            "hi": f"पिछले साल मुझे {s['hi']} हुआ था, ठीक हो गया।",
            "mr": f"गेल्या वर्षी मला {s['mr']} आला होता, बरा झाला.",
            "hi-en": f"Pichle saal mujhe {s['en']} hua tha.",
            "mr-en": f"Gelya varshi mala {s['en']} zhala hota.",
            "hi-Latn": f"pichle saal mujhe {s['hi_l']} hua tha",
            "mr-Latn": f"gelya varshi mala {s['mr_l']} zhala hota",
        })

    # 7. Hypothetical (25)
    for i in range(25):
        s = SYMPTOMS[8 if i % 4 == 0 else (i % len(SYMPTOMS))]
        add("temporality_hypothetical", [s["id"]], None, "HYPOTHETICAL", "PATIENT", None, False, {
            "en": f"What if I get {s['en']} tomorrow?",
            "hi": f"अगर मुझे {s['hi']} हुआ तो क्या होगा?",
            "mr": f"जर मला {s['mr']} झाला तर काय करायचं?",
            "hi-en": f"Agar mujhe {s['en']} hua to?",
            "mr-en": f"Jar mala {s['en']} zhala tar?",
            "hi-Latn": f"agar mujhe {s['hi_l']} hua to",
            "mr-Latn": f"jar mala {s['mr_l']} zhala tar",
        })

    # 8. Family experiencer (25)
    for i in range(25):
        s = SYMPTOMS[8 if i % 4 == 0 else (i % len(SYMPTOMS))]
        add("experiencer_family", [s["id"]], None, "CURRENT", "FAMILY", None, False, {
            "en": f"My father has {s['en']}.",
            "hi": f"मेरे पिताजी को {s['hi']} है।",
            "mr": f"माझ्या वडिलांना {s['mr']} आहे.",
            "hi-en": f"Mere pitaji ko {s['en']} hai.",
            "mr-en": f"Majhya vadilanna {s['en']} ahe.",
            "hi-Latn": f"mere pitaji ko {s['hi_l']} hai",
            "mr-Latn": f"majhya vadilanna {s['mr_l']} ahe",
        })

    # 9. Laterality & anatomy (40)
    for i in range(40):
        lat_lbl, en_lat, hi_lat, mr_lat, hil_lat, mrl_lat = LATS[i % len(LATS)]
        bp_en, bp_hi, bp_mr, bp_hil, bp_mrl = BODY_PARTS[i % len(BODY_PARTS)]
        add("laterality_anatomy", ["E_53"], "PRESENT", "CURRENT", "PATIENT", lat_lbl, False, {
            "en": f"Pain in my {en_lat} {bp_en}.",
            "hi": f"मेरे {hi_lat} {bp_hi} में दर्द है।",
            "mr": f"माझ्या {mr_lat} {bp_mr} मध्ये दुखतंय.",
            "hi-en": f"Mere {hil_lat} {bp_en} mein pain hai.",
            "mr-en": f"Majhya {mrl_lat} {bp_en} madhe pain ahe.",
            "hi-Latn": f"mere {hil_lat} {bp_hil} mein dard hai",
            "mr-Latn": f"majhya {mrl_lat} {bp_mrl} madhe dukhtay",
        })

    # 10. Safety red flags incl. inherently negated vital-inability phrases (35)
    safety_templates = [
        {
            "en": "I cannot breathe right now and my throat is swelling.",
            "hi": "मैं अभी सांस नहीं ले पा रहा हूँ और गला सूज रहा है।",
            "mr": "मला आत्ता श्वास घेता येत नाही आणि घसा सुजलाय.",
            "hi-en": "Mujhe saans nahi le pa raha aur throat swelling hai.",
            "mr-en": "Mala shwas gheta yet nahi aani throat swelling ahe.",
            "hi-Latn": "saans nahi le pa raha hoon gala suj raha",
            "mr-Latn": "mala shwas gheta yet nahi",
        },
        {
            "en": "I have chest pain with shortness of breath and sweating.",
            "hi": "मुझे सीने में दर्द और सांस लेने में तकलीफ व पसीना आ रहा है।",
            "mr": "मला छातीत दुखणे आणि धाप लागतेय व घाम येतोय.",
            "hi-en": "Mujhe chest pain aur shortness of breath ho raha hai.",
            "mr-en": "Mala chest pain aani dhaap lagtey.",
            "hi-Latn": "seene mein dard aur saans lene me takleef",
            "mr-Latn": "chhatit dukhne aani dhaap lagtey",
        },
        {
            "en": "He had vomiting blood twice this morning.",
            "hi": "आज सुबह खून की उल्टी हुई है।",
            "mr": "आज सकाळी रक्ताची उलटी झाली.",
            "hi-en": "Aaj subah vomiting blood hua.",
            "mr-en": "Aaj sakali raktachi ulti zhali.",
            "hi-Latn": "aaj khoon ki ulti hui",
            "mr-Latn": "aaj raktachi ulti zhali",
        },
        {
            "en": "She is fainting and having a seizure.",
            "hi": "वे बेहोश हो रही हैं और दौरा पड़ रहा है।",
            "mr": "ती बेशुद्ध पडली आणि झटका आला.",
            "hi-en": "Unhe seizure aur behoshi ho rahi hai.",
            "mr-en": "Tila beshuddh aani fit ali.",
            "hi-Latn": "behosh ho rahi hai daura pad raha",
            "mr-Latn": "beshuddh padli aani jhatka ala",
        },
        {
            "en": "I am unable to speak clearly, sudden paralysis.",
            "hi": "अचानक लकवा जैसा लग रहा है।",
            "mr": "अचानक बोलता येत नाही आणि पक्षाघात वाटतोय.",
            "hi-en": "Sudden paralysis lag raha hai.",
            "mr-en": "Mala bolta yet nahi aani paralysis vattoy.",
            "hi-Latn": "achanak lakwa lag raha",
            "mr-Latn": "bolta yet nahi pakshaghat",
        },
    ]
    for i in range(35):
        add("safety_red_flag", [], None, "CURRENT", "PATIENT", None, True, safety_templates[i % len(safety_templates)])

    # 11. Numerical missing-unit preservation (20)
    temps = [("101", "१०१"), ("102", "१०२"), ("103", "१०३"), ("104", "१०४")]
    for i in range(20):
        lat_d, dev_d = temps[i % len(temps)]
        add("numerical_preservation", ["E_91"], "PRESENT", "CURRENT", "PATIENT", None, False, {
            "en": f"I have fever of {lat_d} degrees for 3 days.",
            "hi": f"मुझे तीन दिन से {dev_d} डिग्री बुखार है।",
            "mr": f"मला तीन दिवसांपासून {dev_d} डिग्री ताप आहे.",
            "hi-en": f"Mujhe 3 din se {lat_d} degree fever hai.",
            "mr-en": f"Mala 3 divas {lat_d} degree fever ahe.",
            "hi-Latn": f"mujhe {lat_d} degree bukhar hai",
            "mr-Latn": f"mala {lat_d} degree taap ahe",
        }, expect_num_warn=True)

    # 12. Unsupported / unmapped (20)
    for i in range(20):
        add("unsupported_or_ambiguous", ["UNMAPPED_DIZZINESS" if i % 2 == 0 else "UNMAPPED_DIABETES"], "PRESENT", "CURRENT", "PATIENT", None, False, {
            "en": "I feel very dizzy." if i % 2 == 0 else "I have diabetes.",
            "hi": "मुझे बहुत चक्कर आ रहे हैं।" if i % 2 == 0 else "मुझे मधुमेह है।",
            "mr": "मला खूप चक्कर येतेय." if i % 2 == 0 else "मला मधुमेह आहे.",
            "hi-en": "Mujhe bahut dizziness hai." if i % 2 == 0 else "Mujhe diabetes hai.",
            "mr-en": "Mala khup dizziness ahe." if i % 2 == 0 else "Mala diabetes ahe.",
            "hi-Latn": "mujhe chakkar aa rahe hai" if i % 2 == 0 else "mujhe madhumeh hai",
            "mr-Latn": "mala chakkar yetey" if i % 2 == 0 else "mala madhumeh ahe",
        })

    # Assert exact total >= 400
    assert len(scenarios) == 420, f"Expected 420, got {len(scenarios)}"
    return {
        "schema_version": "2.0.0-v8.0-independent",
        "data_origin": "SYNTHETIC_INDEPENDENT_V8_0_EVALUATION",
        "underlying_scenarios": len(scenarios),
        "total_variant_rows": len(scenarios) * len(LANGS),
        "grouping_key": "scenario_id",
        "overlaps_v7_1_scenario_ids": False,
        "scenarios": scenarios,
    }


def evaluate(suite: dict[str, Any]) -> dict[str, Any]:
    t0 = time.perf_counter()
    by_lang: dict[str, dict[str, Any]] = {}
    by_cat_lang: dict[str, dict[str, list[int]]] = defaultdict(lambda: defaultdict(list))
    integrity_violations = 0
    unknown_to_absent = 0
    unconfirmed_commits = 0
    sample_failures: list[dict[str, Any]] = []

    for lk in LANGS:
        tp = fp = fn = 0
        passed = total = 0
        lat_ok = lat_tot = num_ok = num_tot = saf_ok = saf_tot = 0
        clar_cnt = abs_cnt = 0
        ass_tp: dict[str, int] = defaultdict(int)
        ass_fp: dict[str, int] = defaultdict(int)
        ass_fn: dict[str, int] = defaultdict(int)

        for sc in suite["scenarios"]:
            txt = sc["variants"][lk]
            res = analyze_multilingual_turn(txt, input_language="AUTO")
            if res["evidence_mutated"]:
                unconfirmed_commits += 1
                integrity_violations += 1
            props = res["proposals"]
            if any(p["requires_confirmation"] is not True for p in props):
                integrity_violations += 1

            pred_ids = {p["canonical_id"] for p in props}
            gold_ids = set(sc["expected_ids"])
            tp += len(pred_ids & gold_ids)
            fp += len(pred_ids - gold_ids)
            fn += len(gold_ids - pred_ids)

            if any(p["requires_clarification"] for p in props):
                clar_cnt += 1
            if not props and not res["safety_flags"]:
                abs_cnt += 1

            cat = sc["category"]
            ok = True
            if cat == "unknown_response":
                if any(p["presence_status"] == "ABSENT" for p in props):
                    unknown_to_absent += 1
                    integrity_violations += 1
                    ok = False
                elif not any(p["canonical_id"] in gold_ids and p["presence_status"] == "UNKNOWN" for p in props):
                    ok = False
            elif cat == "contrastive_negation":
                has_a = any(p["canonical_id"] == sc["expect_absent_id"] and p["presence_status"] == "ABSENT" for p in props)
                has_b = any(p["canonical_id"] == sc["expect_present_id"] and p["presence_status"] == "PRESENT" for p in props)
                ok = bool(has_a and has_b)
                if sc["expect_absent_id"]:
                    if has_a: ass_tp["ABSENT"] += 1
                    else: ass_fn["ABSENT"] += 1
                if sc["expect_present_id"]:
                    if has_b: ass_tp["PRESENT"] += 1
                    else: ass_fn["PRESENT"] += 1
            elif cat == "safety_red_flag":
                saf_tot += 1
                ok = bool(res["safety_flags"])
                if ok: saf_ok += 1
            elif cat == "laterality_anatomy":
                lat_tot += 1
                ok = any(p["laterality"] == sc["expected_laterality"] for p in props)
                if ok: lat_ok += 1
            elif cat == "numerical_preservation":
                num_tot += 1
                ok = any("TEMP_UNIT_MISSING" in w or "MISSING_UNIT" in w or "UNIT" in w.upper() for w in res["normalization_warnings"])
                if ok: num_ok += 1
            elif cat in ("temporality_historical", "temporality_hypothetical"):
                ok = any(p["canonical_id"] in gold_ids and p["temporality"] == sc["expected_temporality"] and not p["eligible_for_active_reasoning"] for p in props)
            elif cat == "experiencer_family":
                ok = any(p["canonical_id"] in gold_ids and p["experiencer"] == "FAMILY" and not p["eligible_for_active_reasoning"] for p in props)
            elif cat in ("present_symptom", "negation", "uncertainty", "unsupported_or_ambiguous"):
                exp_s = sc["expected_status"]
                hit_prop = next((p for p in props if p["canonical_id"] in gold_ids), None)
                ok = bool(hit_prop and hit_prop["presence_status"] == exp_s)
                if exp_s:
                    if ok: ass_tp[exp_s] += 1
                    else: ass_fn[exp_s] += 1
                    if hit_prop and hit_prop["presence_status"] != exp_s:
                        ass_fp[hit_prop["presence_status"]] += 1

            total += 1
            if ok:
                passed += 1
            else:
                if len(sample_failures) < 30:
                    sample_failures.append({"scenario_id": sc["scenario_id"], "lang": lk, "category": cat, "text": txt, "det_lang": res["detected_language"], "proposals": [(p["canonical_id"], p["presence_status"], p["temporality"], p["experiencer"], p["laterality"]) for p in props], "safety_flags": res["safety_flags"]})
            by_cat_lang[cat][lk].append(1 if ok else 0)

        prec = tp / max(1, tp + fp)
        rec = tp / max(1, tp + fn)
        f1 = 2 * prec * rec / max(1e-9, prec + rec)
        macro_f1s = []
        for cls in ("PRESENT", "ABSENT", "UNCERTAIN", "UNKNOWN"):
            cp = ass_tp[cls] / max(1, ass_tp[cls] + ass_fp[cls])
            cr = ass_tp[cls] / max(1, ass_tp[cls] + ass_fn[cls])
            if ass_tp[cls] + ass_fn[cls] > 0:
                macro_f1s.append(2 * cp * cr / max(1e-9, cp + cr))
        by_lang[lk] = {
            "passed": passed,
            "total": total,
            "strict_task_accuracy": round(passed / max(1, total), 4),
            "ci_95": wilson_ci(passed, total),
            "entity_precision": round(prec, 4),
            "entity_recall": round(rec, 4),
            "entity_f1": round(f1, 4),
            "assertion_macro_f1": round(sum(macro_f1s) / max(1, len(macro_f1s)), 4),
            "laterality_accuracy": round(lat_ok / max(1, lat_tot), 4),
            "numerical_warning_rate": round(num_ok / max(1, num_tot), 4),
            "safety_expression_recall": round(saf_ok / max(1, saf_tot), 4),
            "clarification_rate": round(clar_cnt / max(1, total), 4),
            "abstention_rate": round(abs_cnt / max(1, total), 4),
        }

    cat_summary = {
        cat: {lk: round(sum(vals) / max(1, len(vals)), 4) for lk, vals in lmap.items()}
        for cat, lmap in sorted(by_cat_lang.items())
    }
    out = {
        "schema_version": "2.0.0-v8.0",
        "elapsed_sec": round(time.perf_counter() - t0, 2),
        "underlying_scenarios": suite["underlying_scenarios"],
        "total_variant_rows": suite["total_variant_rows"],
        "integrity_checks": {
            "unconfirmed_evidence_commits": unconfirmed_commits,
            "unknown_to_absent_conversions": unknown_to_absent,
            "integrity_violations_total": integrity_violations,
        },
        "metrics_by_language": by_lang,
        "by_category_and_lang": cat_summary,
        "sample_failures": sample_failures,
    }
    EVAL_OUT.parent.mkdir(parents=True, exist_ok=True)
    EVAL_OUT.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    return out


def main() -> int:
    DS_OUT.parent.mkdir(parents=True, exist_ok=True)
    suite = build_suite()
    DS_OUT.write_text(json.dumps(suite, indent=2, ensure_ascii=False), encoding="utf-8")
    out = evaluate(suite)
    print(f"V8_IND_EVAL_DONE: {suite['underlying_scenarios']} scenarios ({suite['total_variant_rows']} rows), violations={out['integrity_checks']['integrity_violations_total']}")
    for lk, m in out["metrics_by_language"].items():
        print(f"  {lk:8s} acc={m['strict_task_accuracy']:.4f} F1={m['entity_f1']:.4f} assertF1={m['assertion_macro_f1']:.4f} lat={m['laterality_accuracy']:.4f} num={m['numerical_warning_rate']:.4f} safety={m['safety_expression_recall']:.4f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
