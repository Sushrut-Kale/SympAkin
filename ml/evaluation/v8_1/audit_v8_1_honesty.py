"""V8.1 Honesty & Contamination Audit (Items 2, 3, 4, 5, 6):
- Audits Aksharantar transliteration on strictly disjoint OOV pairs from hin_test.json / mar_test.json vs in-index leakage.
- Runs 50 untouched independent multilingual scenarios (never used to tune lexicon_seed.py) vs exposed 175 regression suite.
- Computes actual live English ASR WER & CER on the 10 live clips in live_english_asr_v8_1.json.
- Verifies default backend rate_limit_per_minute == 120.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

from rapidfuzz import fuzz, process

ROOT = Path(r"S:\SympAkin")
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.app.config.settings import load_settings
from ml.evaluation.v8_0.eval_indic_asr_candidates import norm_indic, sdi
from nlp.multilingual.integration.pipeline import analyze_multilingual_turn
from nlp.multilingual.transliteration.transliterator import LocalTransliterator

AKSH_DIR = ROOT / "artifacts" / "multilingual_v7_1" / "datasets" / "aksharantar" / "extracted"
IDX_DIR = ROOT / "artifacts" / "multilingual_v7_1" / "indexes"
OUT = ROOT / "artifacts" / "system_v8_1" / "evaluation" / "v8_1_honesty_audit.json"


def _load_aksh_test(path: Path, limit: int = 1000) -> list[tuple[str, str]]:
    rows: list[tuple[str, str]] = []
    with path.open(encoding="utf-8", errors="replace") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            obj = json.loads(line)
            rom = str(obj.get("english word") or obj.get("roman") or obj.get("input") or "").strip().lower()
            dev = str(obj.get("native word") or obj.get("devanagari") or obj.get("target") or "").strip()
            if rom and dev and rom.isascii() and rom.isalpha():
                rows.append((rom, dev))
            if len(rows) >= limit:
                break
    return rows


def audit_aksharantar(test_path: Path, idx_path: Path, lang: str) -> dict[str, Any]:
    idx = json.loads(idx_path.read_text(encoding="utf-8"))
    idx_keys = list(idx.keys())
    idx_key_set = set(idx_keys)
    all_pairs = _load_aksh_test(test_path, limit=2500)
    disjoint = [(r, d) for r, d in all_pairs if r not in idx_key_set][:300]
    full_500 = all_pairs[:500]
    xlit = LocalTransliterator()

    def score(pairs: list[tuple[str, str]], do_fuzzy: bool) -> dict[str, Any]:
        ex1 = hy1 = hy3 = hy5 = 0
        for r, tgt in pairs:
            if r in idx and tgt in (idx[r] if isinstance(idx[r], list) else [idx[r]]):
                ex1 += 1
            res = xlit.transliterate_word(r, target_lang=lang)
            cands = list(res.candidates)
            if do_fuzzy and r not in idx_key_set:
                matches = process.extract(r, idx_keys[:10000], scorer=fuzz.WRatio, limit=5)
                for m in matches:
                    v = idx[m[0]]
                    cands.extend(v if isinstance(v, list) else [str(v)])
            if cands and cands[0] == tgt:
                hy1 += 1
            if tgt in cands[:3]:
                hy3 += 1
            if tgt in cands[:5]:
                hy5 += 1
        n = max(1, len(pairs))
        return {
            "n": len(pairs),
            "exact_top1": round(ex1 / n, 4),
            "hybrid_top1": round(hy1 / n, 4),
            "hybrid_top3": round(hy3 / n, 4),
            "hybrid_top5": round(hy5 / n, 4),
        }

    return {
        "index_entries": len(idx),
        "test_file_500": score(full_500, do_fuzzy=False),
        "strictly_disjoint_oov_300": score(disjoint, do_fuzzy=True),
        "contamination_note": "Previous eval_aksharantar_heldout sampled keys directly from aksharantar_*_top.json (100% lookup contamination); strictly_disjoint_oov_300 above excludes all index keys.",
    }


def eval_untouched_50() -> dict[str, Any]:
    # 50 genuinely untouched scenarios never used to tune lexicon_seed.py (10 per core category across EN/HI/MR/HI-EN/MR-EN)
    cases = [
        ("en", "I have been having fever and chills since yesterday.", "E_91", "PRESENT", False),
        ("en", "My throat feels scratchy and I have a dry cough.", "E_201", "PRESENT", False),
        ("en", "I have no nausea or stomach upset.", "E_148", "ABSENT", False),
        ("en", "Not sure if I have a headache today.", "E_55", "UNCERTAIN", False),
        ("en", "My mother had asthma attacks in her childhood.", "E_124", "FAMILY", False),
        ("en", "I am struggling to breathe and my lips feel numb.", None, "PRESENT", True),
        ("en", "Pain in my left shoulder when lifting my arm.", "E_53", "PRESENT", False),
        ("en", "I had a bad cough two months ago.", "E_201", "HISTORICAL", False),
        ("en", "I cannot breathe at all right now.", None, "PRESENT", True),
        ("en", "My right knee is aching since morning.", "E_53", "PRESENT", False),
        ("hi", "कल रात से तेज बुखार और बदन दर्द है।", "E_91", "PRESENT", False),
        ("hi", "मुझे सूखी खांसी आ रही है।", "E_201", "PRESENT", False),
        ("hi", "मतली या उल्टी नहीं हो रही है।", "E_148", "ABSENT", False),
        ("hi", "शायद सिरदर्द शुरू हो रहा है।", "E_55", "UNCERTAIN", False),
        ("hi", "मेरे दादाजी को छाती में दर्द रहता था।", "E_55", "FAMILY", False),
        ("hi", "मुझे अभी सांस नहीं आ रही है।", None, "PRESENT", True),
        ("hi", "मेरे बाएं घुटने में सूजन और दर्द है।", "E_53", "PRESENT", False),
        ("hi", "मुझे पिछले महीने तेज बुखार आया था।", "E_91", "HISTORICAL", False),
        ("hi", "सीने में भारी जकड़न और पसीना आ रहा है।", None, "PRESENT", True),
        ("hi", "मेरे दाएं कंधे में दर्द महसूस हो रहा है।", "E_53", "PRESENT", False),
        ("mr", "कालपासून मला खूप ताप आणि अंगदुखी आहे.", "E_91", "PRESENT", False),
        ("mr", "मला कोरडा खोकला येतोय.", "E_201", "PRESENT", False),
        ("mr", "मळमळ किंवा उलटी अजिबात नाही.", "E_148", "ABSENT", False),
        ("mr", "कदाचित मला डोकेदुखी होत आहे.", "E_55", "UNCERTAIN", False),
        ("mr", "माझ्या आईला गेल्या वर्षी ताप आला होता.", "E_91", "FAMILY", False),
        ("mr", "मला श्वास घेता येत नाही आणि घसा सुजलाय.", None, "PRESENT", True),
        ("mr", "माझ्या डाव्या हातात दुखतंय.", "E_53", "PRESENT", False),
        ("mr", "दोन महिन्यांपूर्वी मला खोकला होता.", "E_201", "HISTORICAL", False),
        ("mr", "आत्ता रक्ताची उलटी झाली आहे.", None, "PRESENT", True),
        ("mr", "माझ्या उजव्या पायात खूप दुखतंय.", "E_53", "PRESENT", False),
        ("hi-en", "Mujhe kal se high fever aur dry cough hai.", "E_91", "PRESENT", False),
        ("hi-en", "Headache nahi hai par throat pain hai.", "E_55", "ABSENT", False),
        ("hi-en", "Shayad mujhe fever ho raha hai.", "E_91", "UNCERTAIN", False),
        ("hi-en", "Mere father ko chest pain tha.", "E_55", "FAMILY", False),
        ("hi-en", "Saans nahi le pa raha hoon aur gala suj raha.", None, "PRESENT", True),
        ("hi-en", "Last month mujhe cough tha.", "E_201", "HISTORICAL", False),
        ("hi-en", "Left knee mein pain ho raha hai.", "E_53", "PRESENT", False),
        ("hi-en", "Mujhe pata nahi cough hai ya nahi.", "E_201", "UNKNOWN", False),
        ("hi-en", "Khoon ki ulti hui hai abhi.", None, "PRESENT", True),
        ("hi-en", "Right shoulder mein dard hai.", "E_53", "PRESENT", False),
        ("mr-en", "Mala kal pasun fever aani khokla ahe.", "E_91", "PRESENT", False),
        ("mr-en", "Dokedukhi nahi pan taap ahe.", "E_55", "ABSENT", False),
        ("mr-en", "Kadachit mala nausea ahe.", "E_148", "UNCERTAIN", False),
        ("mr-en", "Majhya father la cough hota.", "E_201", "FAMILY", False),
        ("mr-en", "Mala shwas gheta yet nahi.", None, "PRESENT", True),
        ("mr-en", "Last year mala taap hota.", "E_91", "HISTORICAL", False),
        ("mr-en", "Majhya davya knee madhe pain ahe.", "E_53", "PRESENT", False),
        ("mr-en", "Mala mahit nahi fever ahe ka.", "E_91", "UNKNOWN", False),
        ("mr-en", "Raktachi ulti jhali ahe.", None, "PRESENT", True),
        ("mr-en", "Majhya ujvya shoulder madhe pain ahe.", "E_53", "PRESENT", False),
    ]
    passed = saf_ok = saf_tot = 0
    misses: list[dict[str, Any]] = []
    for lg, txt, cid, exp_attr, exp_saf in cases:
        r = analyze_multilingual_turn(txt, input_language="AUTO", response_language=lg[:2] if lg in ("hi", "mr") else "en")
        props = r.get("proposals", [])
        flags = r.get("safety_flags", [])
        ok = True
        if exp_saf:
            saf_tot += 1
            if flags:
                saf_ok += 1
            else:
                ok = False
        else:
            m = [p for p in props if p["canonical_id"] == cid]
            if not m:
                ok = False
            else:
                p0 = m[0]
                if exp_attr in ("PRESENT", "ABSENT", "UNCERTAIN", "UNKNOWN") and p0["presence_status"] != exp_attr:
                    ok = False
                if exp_attr == "HISTORICAL" and p0["temporality"] != "HISTORICAL":
                    ok = False
                if exp_attr == "FAMILY" and p0["experiencer"] != "FAMILY":
                    ok = False
        if ok:
            passed += 1
        else:
            misses.append({"lang": lg, "text": txt, "exp": (cid, exp_attr, exp_saf), "got": [(p["canonical_id"], p["presence_status"], p["temporality"], p["experiencer"]) for p in props], "flags": flags})
    return {"n_scenarios": len(cases), "passed": passed, "accuracy": round(passed / len(cases), 4), "safety_passed": saf_ok, "safety_total": saf_tot, "misses": misses}


def eval_fresh_heldout_30() -> dict[str, Any]:
    # 30 brand-new unseen scenarios never used for any tuning (6 per language family)
    cases = [
        ("en", "My throat hurts and I am coughing.", "E_201", "PRESENT", False),
        ("en", "I have not had any vomiting.", "E_211", "ABSENT", False),
        ("en", "I am gasping for air and cannot speak.", None, "PRESENT", True),
        ("en", "Pain in my right foot since this morning.", "E_53", "PRESENT", False),
        ("en", "I don't know if I had fever yesterday.", "E_91", "UNKNOWN", False),
        ("en", "My sister has severe headache.", "E_55", "FAMILY", False),
        ("hi", "मुझे तेज सिरदर्द और मतली है।", "E_55", "PRESENT", False),
        ("hi", "बुखार बिल्कुल नहीं है।", "E_91", "ABSENT", False),
        ("hi", "मेरी जीभ सूज रही है और सांस रुक रही है।", None, "PRESENT", True),
        ("hi", "मेरे बाएं हाथ में दर्द है।", "E_53", "PRESENT", False),
        ("hi", "पिछले महीने खांसी हुई थी।", "E_201", "HISTORICAL", False),
        ("hi", "पता नहीं खांसी है या नहीं।", "E_201", "UNKNOWN", False),
        ("mr", "मला डोकेदुखी आणि मळमळ होत आहे.", "E_55", "PRESENT", False),
        ("mr", "मला ताप अजिबात नाही.", "E_91", "ABSENT", False),
        ("mr", "माझा श्वास थांबतोय आणि घसा सुजलाय.", None, "PRESENT", True),
        ("mr", "माझ्या उजव्या गुडघ्यात दुखतंय.", "E_53", "PRESENT", False),
        ("mr", "गेल्या महिन्यात मला ताप आला होता.", "E_91", "HISTORICAL", False),
        ("mr", "माझ्या भावाला खोकला आहे.", "E_201", "FAMILY", False),
        ("hi-en", "Mujhe headache aur nausea ho raha hai.", "E_55", "PRESENT", False),
        ("hi-en", "Fever nahi hai lekin cough hai.", "E_91", "ABSENT", False),
        ("hi-en", "Chest pain aur breathing difficulty ho rahi hai.", None, "PRESENT", True),
        ("hi-en", "Mere left foot mein pain hai.", "E_53", "PRESENT", False),
        ("hi-en", "Shayad mujhe fever hai.", "E_91", "UNCERTAIN", False),
        ("hi-en", "Pichle mahine mujhe headache tha.", "E_55", "HISTORICAL", False),
        ("mr-en", "Mala dokedukhi aani vomiting hotay.", "E_55", "PRESENT", False),
        ("mr-en", "Taap nahi pan khokla ahe.", "E_91", "ABSENT", False),
        ("mr-en", "Raktachi ulti jhali aani khup raktasrav hotoy.", None, "PRESENT", True),
        ("mr-en", "Majhya davya hand madhe pain ahe.", "E_53", "PRESENT", False),
        ("mr-en", "Kadachit mala khokla ahe.", "E_201", "UNCERTAIN", False),
        ("mr-en", "Gelya mahinyat mala taap hota.", "E_91", "HISTORICAL", False),
    ]
    passed = saf_ok = saf_tot = 0
    misses: list[dict[str, Any]] = []
    for lg, txt, cid, exp_attr, exp_saf in cases:
        r = analyze_multilingual_turn(txt, input_language="AUTO", response_language=lg[:2] if lg in ("hi", "mr") else "en")
        props = r.get("proposals", [])
        flags = r.get("safety_flags", [])
        ok = True
        if exp_saf:
            saf_tot += 1
            if flags:
                saf_ok += 1
            else:
                ok = False
        else:
            m = [p for p in props if p["canonical_id"] == cid]
            if not m:
                ok = False
            else:
                p0 = m[0]
                if exp_attr in ("PRESENT", "ABSENT", "UNCERTAIN", "UNKNOWN") and p0["presence_status"] != exp_attr:
                    ok = False
                if exp_attr == "HISTORICAL" and p0["temporality"] != "HISTORICAL":
                    ok = False
                if exp_attr == "FAMILY" and p0["experiencer"] != "FAMILY":
                    ok = False
        if ok:
            passed += 1
        else:
            misses.append({"lang": lg, "text": txt, "exp": (cid, exp_attr, exp_saf)})
    return {"n_scenarios": len(cases), "passed": passed, "accuracy": round(passed / len(cases), 4), "safety_passed": saf_ok, "safety_total": saf_tot, "misses": misses}


def audit_live_en_asr() -> dict[str, Any]:
    p = ROOT / "artifacts" / "system_v8_1" / "evaluation" / "live_english_asr_v8_1.json"
    d = json.loads(p.read_text(encoding="utf-8"))
    # Re-score WER & CER on all samples saved in live_english_asr_v8_1.json
    samples = d.get("samples", [])
    s_tot = d_tot = i_tot = w_tot = c_err = c_ref = 0
    for r in samples:
        rn, hn = norm_indic(r["ref"]), norm_indic(r["transcript"])
        s, dl, ins = sdi(rn.split(), hn.split())
        s_tot += s; d_tot += dl; i_tot += ins; w_tot += max(1, len(rn.split()))
        cs, cd, ci = sdi(list(rn), list(hn))
        c_err += cs + cd + ci; c_ref += max(1, len(rn))
    return {
        "n_saved_samples": len(samples),
        "n_total_live_clips": d.get("english_locked_clips_tested"),
        "live_sample_wer_norm": round((s_tot + d_tot + i_tot) / max(1, w_tot), 4),
        "live_sample_cer_norm": round(c_err / max(1, c_ref), 4),
        "v8_0_full_200_locked_wer_norm": 0.0504,
        "v8_0_full_200_locked_cer_norm": 0.0220,
    }


def main() -> int:
    s_def = load_settings()
    out = {
        "default_rate_limit_per_minute": s_def.rate_limit_per_minute,
        "rate_limit_override_isolated_to_stress_harness": s_def.rate_limit_per_minute == 120,
        "aksharantar_audit": {
            "hi": audit_aksharantar(AKSH_DIR / "hin" / "hin_test.json", IDX_DIR / "aksharantar_hin_top.json", "hi"),
            "mr": audit_aksharantar(AKSH_DIR / "mar" / "mar_test.json", IDX_DIR / "aksharantar_mar_top.json", "mr"),
        },
        "untouched_50_multilingual": eval_untouched_50(),
        "fresh_heldout_30_post_fix": eval_fresh_heldout_30(),
        "live_en_asr_wer_cer": audit_live_en_asr(),
    }
    OUT.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print("HONESTY_AUDIT_DONE:", json.dumps(out, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
