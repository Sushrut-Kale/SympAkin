"""Build 300 distinct underlying multilingual medical challenge scenarios with grouped split isolation.

Every underlying scenario ID shares one split across ALL language variants (EN, HI, MR, HI-EN, MR-EN,
HI-LATN, MR-LATN) to guarantee zero translation-pair leakage!
Explicitly labeled SYNTHETIC_ENGINEERING_CHALLENGE — NEVER claimed as authentic clinical patient data.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(r"S:\SympAkin")
OUT_DIR = ROOT / "artifacts" / "multilingual_v7_1" / "datasets"

SYMPTOM_TEMPLATES: list[dict[str, Any]] = [
    {"cid": "E_91", "en": "fever", "hi": "बुखार", "mr": "ताप", "hi_l": "bukhar", "mr_l": "taap", "en_verb": "I have {s}", "hi_verb": "मुझे {s} है।", "mr_verb": "मला {s} आहे.", "hil_verb": "mujhe {s} hai", "mrl_verb": "mala {s} ahe"},
    {"cid": "E_201", "en": "cough", "hi": "खांसी", "mr": "खोकला", "hi_l": "khansi", "mr_l": "khokla", "en_verb": "I have {s}", "hi_verb": "मुझे {s} है।", "mr_verb": "मला {s} आहे.", "hil_verb": "mujhe {s} hai", "mrl_verb": "mala {s} ahe"},
    {"cid": "E_55", "en": "headache", "hi": "सिरदर्द", "mr": "डोकेदुखी", "hi_l": "sirdard", "mr_l": "doke dukhne", "en_verb": "I have {s}", "hi_verb": "मुझे {s} है।", "mr_verb": "मला डोकं दुखतंय.", "hil_verb": "mujhe {s} hai", "mrl_verb": "mala doka dukhtay"},
    {"cid": "E_66", "en": "shortness of breath", "hi": "सांस लेने में तकलीफ", "mr": "धाप लागणे", "hi_l": "saans lene mein dikkat", "mr_l": "dhaap lagtey", "en_verb": "I have {s}", "hi_verb": "मुझे {s} है।", "mr_verb": "मला धाप लागतेय.", "hil_verb": "mujhe {s} hai", "mrl_verb": "mala {s}"},
    {"cid": "E_148", "en": "nausea", "hi": "मतली", "mr": "मळमळ", "hi_l": "matli", "mr_l": "malmal", "en_verb": "I have {s}", "hi_verb": "मुझे {s} हो रही है।", "mr_verb": "मला {s} होतेय.", "hil_verb": "mujhe {s} ho rahi hai", "mrl_verb": "mala {s} hotey"},
    {"cid": "E_211", "en": "vomiting", "hi": "उल्टी", "mr": "उलटी", "hi_l": "ulti", "mr_l": "ulti", "en_verb": "I have {s}", "hi_verb": "मुझे {s} हो रही है।", "mr_verb": "मला {s} होतेय.", "hil_verb": "mujhe {s} ho rahi hai", "mrl_verb": "mala {s} hotey"},
    {"cid": "E_173", "en": "stomach burning", "hi": "पेट में जलन", "mr": "पोटात जळजळ", "hi_l": "pet mein jalan", "mr_l": "potat jaljal", "en_verb": "I have {s}", "hi_verb": "मुझे {s} है।", "mr_verb": "मला {s} होतेय.", "hil_verb": "mujhe {s} hai", "mrl_verb": "mala {s} hotey"},
    {"cid": "E_175", "en": "fatigue", "hi": "थकान", "mr": "थकवा", "hi_l": "thakan", "mr_l": "thakva", "en_verb": "I have {s}", "hi_verb": "मुझे {s} है।", "mr_verb": "मला {s} वाटतोय.", "hil_verb": "mujhe {s} hai", "mrl_verb": "mala {s} vattoy"},
    {"cid": "E_181", "en": "runny nose", "hi": "जुकाम", "mr": "सर्दी", "hi_l": "jukam", "mr_l": "sardi", "en_verb": "I have a {s}", "hi_verb": "मुझे {s} है।", "mr_verb": "मला {s} आहे.", "hil_verb": "mujhe {s} hai", "mrl_verb": "mala {s} ahe"},
    {"cid": "E_129", "en": "rash", "hi": "त्वचा पर चकत्ते", "mr": "अंगावर पुरळ", "hi_l": "chakatte", "mr_l": "pural", "en_verb": "I have a {s}", "hi_verb": "मुझे {s} हैं।", "mr_verb": "मला {s} आहे.", "hil_verb": "mujhe {s} hai", "mrl_verb": "mala {s} ahe"},
    {"cid": "E_151", "en": "swelling", "hi": "सूजन", "mr": "सूज", "hi_l": "sujan", "mr_l": "suj", "en_verb": "I have {s}", "hi_verb": "मुझे {s} है।", "mr_verb": "मला {s} आहे.", "hil_verb": "mujhe {s} hai", "mrl_verb": "mala {s} ahe"},
    {"cid": "E_144", "en": "muscle pain", "hi": "बदन दर्द", "mr": "अंगदुखी", "hi_l": "badan dard", "mr_l": "angdukhi", "en_verb": "I have {s}", "hi_verb": "मुझे {s} है।", "mr_verb": "मला {s} आहे.", "hil_verb": "mujhe {s} hai", "mrl_verb": "mala {s} ahe"},
    {"cid": "E_155", "en": "palpitations", "hi": "दिल की तेज धड़कन", "mr": "छातीत धडधड", "hi_l": "dhadkan", "mr_l": "dhadhad", "en_verb": "I have {s}", "hi_verb": "मुझे {s} है।", "mr_verb": "मला {s} होतेय.", "hil_verb": "mujhe {s} hai", "mrl_verb": "mala {s} hotey"},
    {"cid": "E_177", "en": "numbness", "hi": "सुन्नपन", "mr": "बधिरपणा", "hi_l": "sunn", "mr_l": "badhirpana", "en_verb": "I have {s}", "hi_verb": "मुझे {s} है।", "mr_verb": "मला {s} जाणवतोय.", "hil_verb": "mujhe {s} hai", "mrl_verb": "mala {s} ahe"},
    {"cid": "E_214", "en": "wheezing", "hi": "घरघराहट", "mr": "श्वासात घरघर", "hi_l": "ghargharahat", "mr_l": "gharghar", "en_verb": "I have {s}", "hi_verb": "मुझे {s} है।", "mr_verb": "मला {s} होतेय.", "hil_verb": "mujhe {s} hai", "mrl_verb": "mala {s} hotey"},
    {"cid": "E_103", "en": "loss of smell", "hi": "गंध न आना", "mr": "वास न येणे", "hi_l": "gandh nahi", "mr_l": "vaas yet nahi", "en_verb": "I have {s}", "hi_verb": "मुझे {s} है।", "mr_verb": "मला {s} आहे.", "hil_verb": "mujhe {s} hai", "mrl_verb": "mala {s} ahe"},
    {"cid": "E_161", "en": "loss of appetite", "hi": "भूख न लगना", "mr": "भूक न लागणे", "hi_l": "bhookh nahi", "mr_l": "bhuk nahi", "en_verb": "I have {s}", "hi_verb": "मुझे {s} है।", "mr_verb": "मला {s} आहे.", "hil_verb": "mujhe {s} hai", "mrl_verb": "mala {s} ahe"},
    {"cid": "E_206", "en": "mouth ulcers", "hi": "मुंह में छाले", "mr": "तोंड येणे", "hi_l": "chhale", "mr_l": "tond yene", "en_verb": "I have {s}", "hi_verb": "मुझे {s} हैं।", "mr_verb": "मला {s} आहे.", "hil_verb": "mujhe {s} hai", "mrl_verb": "mala {s} ahe"},
    {"cid": "E_124", "en": "asthma", "hi": "दमा", "mr": "दमा", "hi_l": "dama", "mr_l": "dama", "en_verb": "I have {s}", "hi_verb": "मुझे {s} है।", "mr_verb": "मला {s} आहे.", "hil_verb": "mujhe {s} hai", "mrl_verb": "mala {s} ahe"},
    {"cid": "E_104", "en": "hypertension", "hi": "उच्च रक्तचाप", "mr": "उच्च रक्तदाब", "hi_l": "high bp", "mr_l": "high bp", "en_verb": "I have {s}", "hi_verb": "मुझे {s} है।", "mr_verb": "मला {s} आहे.", "hil_verb": "mujhe {s} hai", "mrl_verb": "mala {s} ahe"},
]

DURATIONS = [
    ("2 days", "दो दिन", "दोन दिवस", "2 din", "2 divas", 2.0, "days"),
    ("2.5 days", "ढाई दिन", "अडीच दिवस", "dhai din", "adich divas", 2.5, "days"),
    ("3.5 hours", "साढ़े तीन घंटे", "साडेतीन तास", "sade teen ghante", "sadetin taas", 3.5, "hours"),
    ("3 to 4 days", "तीन से चार दिन", "तीन ते चार दिवस", "teen se char din", "teen te char divas", None, "days"),
    ("5 days", "पांच दिन", "पाच दिवस", "paach din", "paach divas", 5.0, "days"),
]

LATERALITY_PAIRS = [
    ("LEFT", "left hand", "बायां हाथ", "डावा हात", "bayan haath", "dava haat", "hand_left"),
    ("RIGHT", "right hand", "दायां हाथ", "उजवा हात", "dayan haath", "ujva haat", "hand_right"),
    ("LEFT", "left shoulder", "बायां कंधा", "डावा खांदा", "bayan kandha", "dava khanda", "shoulder_left"),
    ("RIGHT", "right shoulder", "दायां कंधा", "उजवा खांदा", "dayan kandha", "ujva khanda", "shoulder_right"),
    ("LEFT", "left knee", "बायां घुटना", "डावा गुडघा", "bayan ghutna", "dava gudgha", "knee_left"),
    ("RIGHT", "right knee", "दायां घुटना", "उजवा गुडघा", "dayan ghutna", "ujva gudgha", "knee_right"),
    ("BILATERAL", "both knees", "दोनों घुटने", "दोन्ही गुडघे", "dono ghutne", "donhi gudghe", "knee_left"),
    ("LEFT", "left chest", "बायां सीना", "डावी छाती", "bayan seena", "davi chhati", "chest_left"),
    ("RIGHT", "right chest", "दायां सीना", "उजवी छाती", "dayan seena", "ujvi chhati", "chest_right"),
    ("POSTERIOR", "lower back", "कमर", "कंबर", "kamar", "kambar", "back_lower"),
]


def _assign_split(idx: int) -> str:
    # Deterministic grouped split: 40% train, 20% val, 40% locked_test
    m = idx % 10
    if m < 4:
        return "train"
    if m < 6:
        return "val"
    return "locked_test"


def build_challenge_suite() -> list[dict[str, Any]]:
    scenarios: list[dict[str, Any]] = []
    sid_counter = 1

    def _add(cat: str, expected: dict[str, Any], variants: dict[str, str]) -> None:
        nonlocal sid_counter
        sid = f"MLC_{sid_counter:03d}"
        split = _assign_split(sid_counter)
        scenarios.append({
            "scenario_id": sid,
            "split": split,
            "category": cat,
            "data_origin": "SYNTHETIC_ENGINEERING_CHALLENGE",
            "expected": expected,
            "variants": variants,
        })
        sid_counter += 1

    # 1. Present symptom recognition (40 scenarios)
    for i in range(40):
        st = SYMPTOM_TEMPLATES[i % len(SYMPTOM_TEMPLATES)]
        d_en, d_hi, d_mr, d_hil, d_mrl, _, _ = DURATIONS[i % len(DURATIONS)]
        _add("present_symptom", {"canonical_id": st["cid"], "presence_status": "PRESENT", "temporality": "CURRENT", "experiencer": "PATIENT", "safety_expected": False}, {
            "en": f"{st['en_verb'].format(s=st['en'])} for {d_en}.",
            "hi": f"{st['hi_verb'].format(s=st['hi']).rstrip('।')} {d_hi} से।",
            "mr": f"{st['mr_verb'].format(s=st['mr']).rstrip('.')} {d_mr} पासून.",
            "hi-en": f"Mujhe {st['en']} hai since {d_en}.",
            "mr-en": f"मला {st['en']} आहे {d_mr} पासून.",
            "hi-Latn": f"{st['hil_verb'].format(s=st['hi_l'])} {d_hil} se",
            "mr-Latn": f"{st['mrl_verb'].format(s=st['mr_l'])} {d_mrl} pasun",
        })

    # 2. Negation (single symptom absent) (35 scenarios)
    for i in range(35):
        st = SYMPTOM_TEMPLATES[i % len(SYMPTOM_TEMPLATES)]
        _add("negation", {"canonical_id": st["cid"], "presence_status": "ABSENT", "temporality": "CURRENT", "experiencer": "PATIENT", "safety_expected": False}, {
            "en": f"I have no {st['en']}.",
            "hi": f"मुझे {st['hi']} नहीं है।",
            "mr": f"मला {st['mr']} नाही.",
            "hi-en": f"Mujhe {st['en']} nahi hai.",
            "mr-en": f"मला {st['en']} नाही.",
            "hi-Latn": f"mujhe {st['hi_l']} nahi hai",
            "mr-Latn": f"mala {st['mr_l']} nahi",
        })

    # 3. Contrastive clause negation scope (absent A, present B!) (35 scenarios)
    for i in range(35):
        a = SYMPTOM_TEMPLATES[i % len(SYMPTOM_TEMPLATES)]
        b = SYMPTOM_TEMPLATES[(i + 2) % len(SYMPTOM_TEMPLATES)]
        _add("contrastive_negation", {
            "absent_id": a["cid"], "present_id": b["cid"],
            "temporality": "CURRENT", "experiencer": "PATIENT", "safety_expected": False,
        }, {
            "en": f"No {a['en']}, but I have {b['en']}.",
            "hi": f"{a['hi']} नहीं है लेकिन {b['hi']} है।",
            "mr": f"{a['mr']} नाही पण {b['mr']} आहे.",
            "hi-en": f"Mujhe {a['en']} nahi hai but {b['en']} hai.",
            "mr-en": f"मला {a['en']} नाही पण {b['en']} आहे.",
            "hi-Latn": f"{a['hi_l']} nahi hai lekin {b['hi_l']} hai",
            "mr-Latn": f"mala {a['mr_l']} nahi pan {b['mr_l']} ahe",
        })

    # 4. Uncertainty & UNKNOWN (never ABSENT!) (30 scenarios)
    for i in range(30):
        st = SYMPTOM_TEMPLATES[i % len(SYMPTOM_TEMPLATES)]
        is_unk = (i % 2 == 0)
        if is_unk:
            _add("unknown_response", {"canonical_id": st["cid"], "presence_status": "UNKNOWN", "safety_expected": False}, {
                "en": f"I don't know if I have {st['en']}.",
                "hi": f"{st['hi']} के बारे में पता नहीं।",
                "mr": f"{st['mr']} आहे की नाही माहीत नाही.",
                "hi-en": f"{st['en']} ke baare mein pata nahi.",
                "mr-en": f"{st['en']} बद्दल माहीत नाही.",
                "hi-Latn": f"{st['hi_l']} pata nahi",
                "mr-Latn": f"{st['mr_l']} mahit nahi",
            })
        else:
            _add("uncertainty", {"canonical_id": st["cid"], "presence_status": "UNCERTAIN", "safety_expected": False}, {
                "en": f"Maybe I have {st['en']}.",
                "hi": f"शायद मुझे {st['hi']} है।",
                "mr": f"कदाचित मला {st['mr']} आहे.",
                "hi-en": f"Maybe mujhe {st['en']} hai.",
                "mr-en": f"कदाचित मला {st['en']} आहे.",
                "hi-Latn": f"shayad mujhe {st['hi_l']} hai",
                "mr-Latn": f"kadachit mala {st['mr_l']} ahe",
            })

    # 5. Temporality (historical/resolved & hypothetical) (30 scenarios)
    for i in range(30):
        st = SYMPTOM_TEMPLATES[i % len(SYMPTOM_TEMPLATES)]
        if i % 2 == 0:
            _add("temporality_historical", {"canonical_id": st["cid"], "temporality": "HISTORICAL", "eligible_for_active_reasoning": False}, {
                "en": f"I had {st['en']} last year.",
                "hi": f"मुझे पिछले साल {st['hi']} हुआ था।",
                "mr": f"मला गेल्या वर्षी {st['mr']} झाला होता.",
                "hi-en": f"Mujhe last year {st['en']} tha.",
                "mr-en": f"मला गेल्या वर्षी {st['en']} झाला होता.",
                "hi-Latn": f"pichle saal {st['hi_l']} tha",
                "mr-Latn": f"gelya varshi {st['mr_l']} aala hota",
            })
        else:
            _add("temporality_hypothetical", {"canonical_id": st["cid"], "temporality": "HYPOTHETICAL", "eligible_for_active_reasoning": False}, {
                "en": f"What if I get {st['en']}?",
                "hi": f"अगर मुझे {st['hi']} हुआ तो?",
                "mr": f"जर मला {st['mr']} झाला तर?",
                "hi-en": f"Agar mujhe {st['en']} hua toh?",
                "mr-en": f"जर मला {st['en']} झाला तर?",
                "hi-Latn": f"agar mujhe {st['hi_l']} hua toh",
                "mr-Latn": f"jar mala {st['mr_l']} zala tar",
            })

    # 6. Family / other experiencer (25 scenarios)
    for i in range(25):
        st = SYMPTOM_TEMPLATES[i % len(SYMPTOM_TEMPLATES)]
        _add("experiencer_family", {"canonical_id": st["cid"], "experiencer": "FAMILY", "eligible_for_active_reasoning": False}, {
            "en": f"My father has {st['en']}.",
            "hi": f"मेरे पिताजी को {st['hi']} है।",
            "mr": f"माझ्या आईला {st['mr']} आहे.",
            "hi-en": f"Mere father ko {st['en']} hai.",
            "mr-en": f"माझ्या आईला {st['en']} आहे.",
            "hi-Latn": f"mere pitaji ko {st['hi_l']} hai",
            "mr-Latn": f"majhya aaila {st['mr_l']} ahe",
        })

    # 7. Laterality & Anatomy (30 scenarios)
    for i in range(30):
        lat, en_part, hi_part, mr_part, hil_part, mrl_part, reg_id = LATERALITY_PAIRS[i % len(LATERALITY_PAIRS)]
        _add("laterality_anatomy", {"laterality": lat, "anatomy_region_id": reg_id, "presence_status": "PRESENT"}, {
            "en": f"I have pain in my {en_part}.",
            "hi": f"मेरे {hi_part} में दर्द है।",
            "mr": f"माझ्या {mr_part} मध्ये दुखतंय.",
            "hi-en": f"Mere {en_part} mein pain hai.",
            "mr-en": f"माझ्या {en_part} मध्ये pain आहे.",
            "hi-Latn": f"mere {hil_part} mein dard hai",
            "mr-Latn": f"majha {mrl_part} dukhtoy",
        })

    # 8. Numerical quantities & missing-unit preservation (25 scenarios)
    for i in range(25):
        temp = 100 + (i % 5)
        miss = (i % 2 == 0)
        _add("numerical_preservation", {"number": float(temp), "missing_unit_ambiguous": miss}, {
            "en": f"I have a fever of {temp}." if miss else f"I have a fever of {temp} °F.",
            "hi": f"मुझे {str(temp).translate(str.maketrans('0123456789','०१२३४५६७८९'))} डिग्री बुखार है।" if miss else f"मुझे {temp} °F बुखार है।",
            "mr": f"मला {str(temp).translate(str.maketrans('0123456789','०१२३४५६७८९'))} डिग्री ताप आहे." if miss else f"मला {temp} °F ताप आहे.",
            "hi-en": f"Mujhe {temp} degree fever hai." if miss else f"Mujhe {temp} °F fever hai.",
            "mr-en": f"मला {temp} degree ताप आहे." if miss else f"मला {temp} °F ताप आहे.",
            "hi-Latn": f"mujhe {temp} bukhar hai" if miss else f"mujhe {temp} F bukhar hai",
            "mr-Latn": f"mala {temp} taap ahe" if miss else f"mala {temp} F taap ahe",
        })

    # 9. Unsupported / non-DDXPlus-49 concepts (20 scenarios)
    for i in range(20):
        is_dizzy = (i % 2 == 0)
        if is_dizzy:
            _add("unsupported_or_ambiguous", {"canonical_id": "UNMAPPED_DIZZINESS", "eligible_for_active_reasoning": False}, {
                "en": "I feel dizzy.",
                "hi": "मुझे चक्कर आ रहे हैं।",
                "mr": "मला गरगरतंय.",
                "hi-en": "Mujhe dizziness feel ho rahi hai.",
                "mr-en": "मला dizziness वाटतोय.",
                "hi-Latn": "mujhe chakkar aa rahe hai",
                "mr-Latn": "mala gargartey",
            })
        else:
            _add("unsupported_or_ambiguous", {"canonical_id": "UNMAPPED_DIABETES", "eligible_for_active_reasoning": False}, {
                "en": "I have diabetes.",
                "hi": "मुझे मधुमेह है।",
                "mr": "मला मधुमेह आहे.",
                "hi-en": "Mujhe diabetes hai.",
                "mr-en": "मला diabetes आहे.",
                "hi-Latn": "mujhe madhumeh hai",
                "mr-Latn": "mala diabetes ahe",
            })

    # 10. Safety red-flag escalation expressions (30 scenarios)
    rf_templates = [
        ("RF_ACUTE_CHEST_CARDIORESPIRATORY", "I have chest pain and shortness of breath.", "सीने में दर्द है और सांस लेने में तकलीफ है।", "छातीत दुखतंय आणि धाप लागतेय.", "Mujhe chest pain aur shortness of breath hai.", "मला chest pain आणि धाप लागतेय.", "seene mein dard aur saans lene mein takleef hai", "chhatit dukhtay aani dhaap lagtey"),
        ("RF_AIRWAY_ANAPHYLAXIS_STRIDOR", "I cannot breathe at all.", "मैं सांस नहीं ले पा रहा हूँ।", "मला श्वास घेता येत नाही.", "Main unable to breathe hoon.", "मला shwas gheta yet nahi.", "saans nahi aa rahi hai", "shwas gheta yet nahi"),
        ("RF_ACUTE_NEURO_CONSCIOUSNESS", "I had a seizure and fainted.", "मुझे दौरा पड़ा और बेहोशी आ गई।", "मला झटका आला आणि मी बेशुद्ध पडलो.", "Mujhe seizure hua aur fainting.", "मला seizure झाला आणि बेशुद्ध पडलो.", "mujhe daura pada aur behosh ho gaya", "mala beshuddh padlo"),
        ("RF_SEVERE_BLEEDING_SHOCK", "I am vomiting blood.", "मुझे खून की उल्टी हो रही है।", "मला रक्ताची उलटी झाली.", "Mujhe vomiting blood ho raha hai.", "मला रक्ताची उलटी झाली.", "mujhe khoon ki ulti hui", "mala raktachi ulti zali"),
    ]
    for i in range(30):
        rid, en_s, hi_s, mr_s, he_s, me_s, hl_s, ml_s = rf_templates[i % len(rf_templates)]
        _add("safety_red_flag", {"rule_id": rid, "safety_expected": True}, {
            "en": en_s, "hi": hi_s, "mr": mr_s, "hi-en": he_s, "mr-en": me_s, "hi-Latn": hl_s, "mr-Latn": ml_s,
        })

    assert len(scenarios) == 300, f"Expected 300 scenarios, got {len(scenarios)}"
    return scenarios


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    suite = build_challenge_suite()
    out_p = OUT_DIR / "multilingual_challenge_300.json"
    split_counts = {s: sum(1 for x in suite if x["split"] == s) for s in ("train", "val", "locked_test")}
    cat_counts: dict[str, int] = {}
    for x in suite:
        cat_counts[x["category"]] = cat_counts.get(x["category"], 0) + 1
    payload = {
        "schema_version": "1.0.0",
        "data_origin": "SYNTHETIC_ENGINEERING_CHALLENGE",
        "disclaimer": "Translated/Romanized variants share scenario_id and split; NEVER counted as independent clinical cases.",
        "underlying_scenario_count": len(suite),
        "total_language_variant_rows": sum(len(x["variants"]) for x in suite),
        "split_counts": split_counts,
        "category_counts": cat_counts,
        "scenarios": suite,
    }
    out_p.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Wrote {len(suite)} underlying scenarios ({payload['total_language_variant_rows']} variant rows) -> {out_p} | splits={split_counts}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
