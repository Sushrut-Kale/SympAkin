"""Deterministic, provenance-preserving localization for ALL 764 DDXPlus categorical value entries.

Maps all 199 unique value_meaning labels + numeric 0-10 scale tokens across all 223 active evidences.
Strictly preserves:
- Original canonical token ID (V_*, Y, N, NA, 0..10)
- Patient-perspective laterality: (L) = बायां/बाईं / डावा/डावी, (R) = दायां/दाईं / उजवा/उजवी
- Honest review status: CURATED_ENGINEERING_PENDING_HUMAN_REVIEW (NEVER falsely clinician-approved!)
- Source-typo/ambiguity flags (e.g., DDXPlus 'palace' = French 'palais' / palate).
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

ROOT = Path(r"S:\SympAkin")
META_PATH = ROOT / "artifacts" / "models" / "ddxplus_bayesian_eig_v3" / "ddxplus_metadata.json"
OUT_PATH = ROOT / "artifacts" / "system_v8_0" / "indexes" / "categorical_value_localization_registry.json"

_DEVA_DIGITS = str.maketrans("0123456789", "०१२३४५६७८९")

# Base (unlateralized) anatomical, descriptor, region, and polarity labels -> (hi, mr, note)
_BASE_MAP: dict[str, tuple[str, str, str | None]] = {
    "Y": ("हाँ", "होय", None),
    "N": ("नहीं", "नाही", None),
    "NA": ("लागू नहीं / अज्ञात", "लागू नाही / अज्ञात", "display_with_canonical_en"),
    "nowhere": ("कहीं नहीं", "कुठेही नाही", None),
    # Travel / geographic regions
    "Asia": ("एशिया", "आशिया", None),
    "Caraibes": ("कैरिबियन", "कॅरिबियन", "French source spelling 'Caraibes'"),
    "Central America": ("मध्य अमेरिका", "मध्य अमेरिका", None),
    "Europe": ("यूरोप", "युरोप", None),
    "North Africa": ("उत्तरी अफ्रीका", "उत्तर आफ्रिका", None),
    "North America": ("उत्तरी अमेरिका", "उत्तर अमेरिका", None),
    "Oceania": ("ओशिनिया (ऑस्ट्रेलिया क्षेत्र)", "ओशनिया (ऑस्ट्रेलिया प्रदेश)", None),
    "South Africa": ("दक्षिण अफ्रीका", "दक्षिण आफ्रिका", None),
    "South America": ("दक्षिण अमेरिका", "दक्षिण अमेरिका", None),
    "South East Asia": ("दक्षिण-पूर्व एशिया", "आग्नेय आशिया", None),
    "West Africa": ("पश्चिम अफ्रीका", "पश्चिम आफ्रिका", None),
    # Pain qualities & colors (French-origin DDXPlus descriptors flagged when awkward)
    "a cramp": ("ऐंठन जैसा", "गोळा आल्यासारखे / पेटके", None),
    "a knife stroke": ("चाकू चुभने जैसा तेज दर्द", "सुरी खुपसल्यासारखे तीव्र", None),
    "a pulse": ("धड़कने जैसा दर्द", "ठणकणारे / धडधडणारे", None),
    "burning": ("जलन जैसा", "जळजळणारे", None),
    "exhausting": ("थका देने वाला", "दमवणारे / थकवणारे", None),
    "haunting": ("लगातार परेशान करने वाला", "सतत सतावणारे", "AMBIGUOUS_SOURCE_TERM_FRENCH_ORIGIN"),
    "heartbreaking": ("असहनीय / चीरने जैसा", "असह्य / काळीज फाडणारे", "AMBIGUOUS_SOURCE_TERM_FRENCH_ORIGIN"),
    "heavy": ("भारीपन जैसा", "जड / दडपल्यासारखे", None),
    "scary": ("डरावना / चिंताजनक", "भीतीदायक / चिंताजनक", None),
    "sensitive": ("छूने पर दर्द / संवेदनशील", "स्पर्शाला संवेदनशील / दुखणारे", "AMBIGUOUS_SOURCE_TERM"),
    "sharp": ("तीखा / चुभने वाला", "तीव्र / टोचणारे", None),
    "sickening": ("जी मिचलाने जैसा", "मळमळणारे / अस्वस्थ करणारे", None),
    "tedious": ("लगातार धीमा व उबाऊ दर्द", "सततचे मंद व त्रासदायक", "AMBIGUOUS_SOURCE_TERM_FRENCH_ORIGIN"),
    "tugging": ("खिंचाव जैसा", "खेचल्यासारखे / ओढल्यासारखे", None),
    "violent": ("अत्यंत तीव्र", "अतिशय तीव्र", None),
    "dark": ("गहरा रंग", "गडद रंग", None),
    "pale": ("फीका / हल्का रंग", "फिकट / पांढरट", None),
    "pink": ("गुलाबी", "गुलाबी", None),
    "red": ("लाल", "लाल", None),
    "yellow": ("पीला", "पिवळा", None),
    # Anatomy base labels (patient perspective applied uniformly for (L)/(R))
    "above the tongue": ("जीभ के ऊपर", "जिभेच्या वर", None),
    "ankle": ("टखना", "घोटा", None),
    "anus": ("गुदा", "गुदद्वार", None),
    "axilla": ("बगल (कांख)", "काख", None),
    "back of head": ("सिर का पिछला भाग", "डोक्याचा मागचा भाग", None),
    "back of the neck": ("गर्दन का पिछला भाग", "मानेचा मागचा भाग", None),
    "belly": ("पेट", "पोट", None),
    "biceps": ("ऊपरी बांह की आगे की मांसपेशी (बाइसेप्स)", "दंडाचा पुढील स्नायू (बायसेप्स)", None),
    "big toe": ("पैर का अंगूठा", "पायाचा अंगठा", None),
    "bottom lip": ("निचला होंठ", "खालचा ओठ", None),
    "breast": ("स्तन / छाती", "स्तन / छाती", None),
    "buttock": ("नितंब (कूल्हा)", "नितंब (कुल्ला)", None),
    "calf": ("पिंडली", "पोटरी", None),
    "cervical spine": ("गर्दन की रीढ़", "मानेचा मणका", None),
    "cheek": ("गाल", "गाल", None),
    "chin": ("ठुड्डी", "हनुवटी", None),
    "clitoris": ("भगशेफ (क्लिटोरिस)", "भगशेफ (क्लिटोरिस)", "clinical_term_bilingual"),
    "coccyx": ("रीढ़ का निचला सिरा (टेलबोन)", "माकडहाड (कॉकिक्स)", None),
    "commissure": ("मुंह का कोना", "तोंडाचा कोपरा", "clinical_term_bilingual"),
    "dorsal aspect of the foot": ("पैर का ऊपरी भाग", "पायाची वरची बाजू", None),
    "dorsal aspect of the hand": ("हाथ का पिछला / ऊपरी भाग", "हाताची मागची / वरची बाजू", None),
    "dorsal aspect of the wrist": ("कलाई का ऊपरी भाग", "मनगटाची वरची बाजू", None),
    "ear": ("कान", "कान", None),
    "elbow": ("कोहनी", "कोपर", None),
    "epigastric": ("पेट का ऊपरी मध्य भाग", "पोटाचा वरचा मध्य भाग", None),
    "eye": ("आंख", "डोळा", None),
    "finger (index)": ("तर्जनी उंगली", "तर्जनी बोट", None),
    "finger (little finger)": ("छोटी उंगली", "करंगळी", None),
    "finger (middle)": ("बीच की उंगली", "मधले बोट", None),
    "finger (ring finger)": ("अनामिका उंगली", "अनामिका बोट", None),
    "flank": ("कमर की बगल (पार्श्व भाग)", "पोटाची / कमरेची बाजू", None),
    "forearm": ("कलाई और कोहनी के बीच का हाथ", "हाताचा पुढील भाग (कोपर ते मनगट)", None),
    "forehead": ("माथा", "कपाळ", None),
    "glans": ("शिश्न का अगला भाग", "शिस्नाचे अग्रभाग (ग्लान्स)", "clinical_term_bilingual"),
    "groin": ("जांघ और पेट का जोड़ (ग्रोइन)", "जांगेचा वरचा भाग (ग्रोइन)", None),
    "heel": ("एड़ी", "टाच", None),
    "hip": ("कूल्हा", "नितंबाचा सांधा (कंबर)", None),
    "hymen": ("योनिच्छद (हाइमन)", "हायमेन (योनीपटल)", "clinical_term_bilingual"),
    "hypochondrium": ("पसलियों के नीचे पेट का किनारा", "बरगड्यांखालचा पोटाचा भाग", "clinical_term_bilingual"),
    "iliac crest": ("कूल्हे की ऊपरी हड्डी", "कंबरेच्या हाडाची वरची कड", "clinical_term_bilingual"),
    "iliac fossa": ("निचले पेट की बाजू", "खालच्या पोटाची बाजू", "clinical_term_bilingual"),
    "iliac wing": ("कूल्हे की हड्डी का बाहरी भाग", "कंबरेच्या हाडाचा बाहेरील भाग", "clinical_term_bilingual"),
    "internal cheek": ("गाल का अंदरूनी भाग", "गालाची आतील बाजू", None),
    "ischio jambier": ("जांघ के पीछे की मांसपेशी (हैमस्ट्रिंग)", "मांडीचा मागचा स्नायू (हॅमस्ट्रिंग)", "French source term 'ischio jambier'"),
    "jaw": ("जबड़ा", "जबडा", None),
    "knee": ("घुटना", "गुडघा", None),
    "labia majora": ("बाहरी योनि ओष्ठ", "बाह्य भगोष्ठ", "clinical_term_bilingual"),
    "labia minora": ("भीतरी योनि ओष्ठ", "आतील भगोष्ठ", "clinical_term_bilingual"),
    "lateral side of the foot": ("पैर का बाहरी किनारा", "पायाची बाहेरील बाजू", None),
    "little toe (4)": ("पैर की छोटी उंगली", "पायाची करंगळी", None),
    "lower chest": ("निचली छाती", "खालची छाती", None),
    "lower gum": ("निचला मसूड़ा", "खालची हिरडी", None),
    "lower teeth": ("निचले दांत", "खालचे दात", None),
    "lumbar spine": ("कमर की रीढ़ (निचली पीठ)", "कंबरेचा मणका (खालची पाठ)", None),
    "mouth": ("मुंह", "तोंड", None),
    "nose": ("नाक", "नाक", None),
    "occiput": ("सिर का सबसे पिछला हिस्सा", "डोक्याचा मागचा खालचा भाग", None),
    "palace": ("मुंह का तालू", "तोंडाचे टाळू", "SOURCE_TYPO_DDXPLUS_PALACE_FOR_PALATE"),
    "palm": ("हथेली", "तळहात", None),
    "palmar face of the wrist": ("कलाई का भीतरी भाग", "मनगटाची आतील बाजू", None),
    "palmar side of the forearm": ("कलाई-कोहनी के बीच का भीतरी भाग", "हाताचा पुढील आतील भाग", None),
    "penis": ("लिंग (शिश्न)", "शिस्न (लिंग)", "clinical_term_bilingual"),
    "pharynx": ("गला (ग्रसनी)", "घसा (ग्रसनी)", None),
    "popliteal fossa": ("घुटने के पीछे का हिस्सा", "गुडघ्यामागची बाजू", None),
    "posterior aspect of the ankle": ("टखने का पिछला भाग", "घोट्याची मागची बाजू", None),
    "posterior chest wall": ("पीठ पर छाती के पीछे का भाग", "छातीचा मागचा पाठीवरील भाग", None),
    "pubis": ("पेट के सबसे नीचे का भाग (प्यूबिस)", "ओटीपोटाचा खालचा भाग (प्यूबिस)", None),
    "renal fossa": ("पीठ की बगल (किडनी के पास)", "पाठीची बाजू (मूत्रपिंडाजवळ)", None),
    "scapula": ("कंधे के पीछे की हड्डी", "खांद्याचे मागील हाड", None),
    "scrotum": ("अंडकोष की थैली", "अंडकोष पिशवी", "clinical_term_bilingual"),
    "shoulder": ("कंधा", "खांदा", None),
    "side of the chest": ("छाती की बगल", "छातीची बाजू", None),
    "side of the neck": ("गर्दन की बगल", "मानेची बाजू", None),
    "sole": ("पैर का तलवा", "तळपाय", None),
    "temple": ("कनपटी", "कानशिल", None),
    "testicle": ("अंडकोष (वृषण)", "वृषण (अंडकोष)", "clinical_term_bilingual"),
    "thigh": ("जांघ", "मांडी", None),
    "thoracic spine": ("पीठ के बीच की रीढ़", "पाठीच्या मधला मणका", None),
    "thumb": ("अंगूठा", "अंगठा", None),
    "thyroid cartilage": ("गले की आगे की हड्डी (कंठ)", "गळ्याचे पुढचे हाड (कंठ)", None),
    "tibia": ("पिंडली की आगे की हड्डी (टिबिया)", "पायाचे पुढचे हाड (टिबिया)", None),
    "toe (1)": ("पैर का अंगूठा", "पायाचा अंगठा", None),
    "toe (2)": ("पैर की दूसरी उंगली", "पायाचे दुसरे बोट", None),
    "toe (3)": ("पैर की तीसरी उंगली", "पायाचे तिसरे बोट", None),
    "tonsil": ("टॉन्सिल (गले की ग्रंथि)", "टॉन्सिल (घशाची ग्रंथी)", None),
    "top of the head": ("सिर का ऊपरी भाग", "डोक्याचा वरचा भाग", None),
    "trachea": ("श्वासनली", "श्वासनलिका", None),
    "trapezius": ("गर्दन और कंधे के बीच की मांसपेशी", "मान व खांद्यामधील स्नायू", None),
    "triceps": ("ऊपरी बांह के पीछे की मांसपेशी", "दंडाचा मागील स्नायू", None),
    "under the jaw": ("जबड़े के नीचे", "जबड्याखाली", None),
    "under the tongue": ("जीभ के नीचे", "जिभेखाली", None),
    "upper chest": ("ऊपरी छाती", "वरची छाती", None),
    "upper gum": ("ऊपरी मसूड़ा", "वरची हिरडी", None),
    "upper lip": ("ऊपरी होंठ", "वरचा ओठ", None),
    "upper teeth": ("ऊपरी दांत", "वरचे दात", None),
    "urethra": ("मूत्रमार्ग", "मूत्रमार्ग", "clinical_term_bilingual"),
    "uvula": ("गले का कौआ (युवुला)", "पडजीभ", None),
    "vagina": ("योनि", "योनी", "clinical_term_bilingual"),
    "vaginal wall": ("योनि की दीवार", "योनीची भिंत", "clinical_term_bilingual"),
    "vermilion": ("होंठ की लाल सतह", "ओठाची लाल किनार", "clinical_term_bilingual"),
    "vulval vestibule": ("योनि का बाहरी द्वार", "योनीचे बाह्य द्वार", "clinical_term_bilingual"),
}


def localize_value_label(en_label: str) -> dict[str, Any]:
    """Localize a single canonical value label while preserving (L)/(R) patient-perspective laterality."""
    raw = str(en_label).strip()
    if re.fullmatch(r"\d+(?:\.\d+)?", raw):
        deva = raw.translate(_DEVA_DIGITS)
        return {
            "en": raw,
            "hi": f"{raw} ({deva})",
            "mr": f"{raw} ({deva})",
            "laterality": None,
            "ambiguity_note": None,
            "show_bilingual_en": False,
            "review_status": "CURATED_ENGINEERING_PENDING_HUMAN_REVIEW",
        }
    lat: str | None = None
    base = raw
    if raw.endswith("(L)"):
        lat = "LEFT"
        base = raw[:-3].strip()
    elif raw.endswith("(R)"):
        lat = "RIGHT"
        base = raw[:-3].strip()

    if base in _BASE_MAP:
        hi_b, mr_b, note = _BASE_MAP[base]
        if lat == "LEFT":
            hi = f"बायां {hi_b}"
            mr = f"डावा/डावी {mr_b}"
        elif lat == "RIGHT":
            hi = f"दायां {hi_b}"
            mr = f"उजवा/उजवी {mr_b}"
        else:
            hi, mr = hi_b, mr_b
        return {
            "en": raw,
            "hi": hi,
            "mr": mr,
            "laterality": lat,
            "ambiguity_note": note,
            "show_bilingual_en": bool(note is not None),
            "review_status": "CURATED_ENGINEERING_PENDING_HUMAN_REVIEW",
        }
    return {
        "en": raw,
        "hi": None,
        "mr": None,
        "laterality": lat,
        "ambiguity_note": "MISSING_TRANSLATION_EN_FALLBACK",
        "show_bilingual_en": True,
        "review_status": "PENDING_LOCAL_TRANSLATION",
    }


def build_categorical_registry() -> dict[str, Any]:
    meta = json.loads(META_PATH.read_text(encoding="utf-8"))
    eq = meta["evidence_questions"]
    entries: list[dict[str, Any]] = []
    tot = localized = ambiguous = 0
    for eid, info in sorted(eq.items()):
        vm = info.get("value_meaning") or {}
        pv = info.get("possible_values") or []
        if isinstance(vm, dict) and vm:
            for tok, lbl in sorted(vm.items()):
                tot += 1
                loc = localize_value_label(str(lbl))
                if loc["hi"] and loc["mr"]:
                    localized += 1
                if loc["show_bilingual_en"]:
                    ambiguous += 1
                entries.append({
                    "evidence_id": eid,
                    "canonical_token": str(tok),
                    "en_label": loc["en"],
                    "hi_label": loc["hi"],
                    "mr_label": loc["mr"],
                    "laterality_patient_perspective": loc["laterality"],
                    "ambiguity_note": loc["ambiguity_note"],
                    "show_bilingual_en": loc["show_bilingual_en"],
                    "translation_method": "CURATED_ENGINEERING_LEXICON_V8_0",
                    "review_status": loc["review_status"],
                })
        elif isinstance(pv, list) and pv:
            for tok in pv:
                tot += 1
                loc = localize_value_label(str(tok))
                if loc["hi"] and loc["mr"]:
                    localized += 1
                entries.append({
                    "evidence_id": eid,
                    "canonical_token": str(tok),
                    "en_label": loc["en"],
                    "hi_label": loc["hi"],
                    "mr_label": loc["mr"],
                    "laterality_patient_perspective": loc["laterality"],
                    "ambiguity_note": loc["ambiguity_note"],
                    "show_bilingual_en": loc["show_bilingual_en"],
                    "translation_method": "NUMERIC_OR_SYMBOLIC_LOCALIZATION_V8_0",
                    "review_status": loc["review_status"],
                })

    payload = {
        "registry_version": "2.0.0-v8.0",
        "total_ev_token_entries": tot,
        "localized_hi_mr": localized,
        "coverage_ratio": round(localized / max(1, tot), 4),
        "bilingual_en_fallback_flagged": ambiguous,
        "patient_perspective_laterality_preserved": True,
        "review_status": "CURATED_ENGINEERING_PENDING_HUMAN_REVIEW",
        "entries": entries,
    }
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"CAT_REG_DONE -> {OUT_PATH}: {localized}/{tot} ({payload['coverage_ratio']*100:.2f}%), bilingual_flagged={ambiguous}")
    return payload


if __name__ == "__main__":
    build_categorical_registry()
