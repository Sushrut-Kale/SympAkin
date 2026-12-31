"""Phase A: Reproduce all documented V7.1 P0/P1 critical defects + newly discovered E55 mapping bugs."""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(r"S:\SympAkin")
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from nlp.multilingual.integration.pipeline import analyze_multilingual_turn
from nlp.multilingual.entity_recognition.extractor import _ANATOMY_TO_E55_HINT

OUT = ROOT / "artifacts" / "system_v8_0" / "evaluation" / "v8_0_defect_reproduction.json"
OUT.parent.mkdir(parents=True, exist_ok=True)


def main() -> int:
    repro: dict[str, Any] = {}

    # 1. Hindi postposition "पर" clause-barrier collision
    r_unc = analyze_multilingual_turn("शायद मुझे त्वचा पर चकत्ते है।", input_language="HINDI")
    r_hyp = analyze_multilingual_turn("अगर मुझे त्वचा पर चकत्ते हुआ तो?", input_language="HINDI")
    r_fam = analyze_multilingual_turn("पिताजी को त्वचा पर चकत्ते है।", input_language="HINDI")
    repro["hindi_par_clause_collision"] = {
        "uncertainty": {"clauses": [c["text"] for c in r_unc["clauses"]], "proposals": r_unc["proposals"]},
        "hypothetical": {"clauses": [c["text"] for c in r_hyp["clauses"]], "proposals": r_hyp["proposals"]},
        "family": {"clauses": [c["text"] for c in r_fam["clauses"]], "proposals": r_fam["proposals"]},
    }

    # 2. Missing Hindi phrase "दिल की तेज धड़कन"
    r_palp = analyze_multilingual_turn("मुझे दिल की तेज धड़कन है।", input_language="HINDI")
    repro["missing_hindi_palpitations"] = {"proposals": r_palp["proposals"]}

    # 3. Marathi-English & Romanized Marathi safety misses + Romanized Marathi laterality
    v71_chal = json.loads((ROOT / "artifacts/multilingual_v7_1/datasets/multilingual_challenge_300.json").read_text(encoding="utf-8"))
    mr_safety_misses = []
    mr_lat_misses = []
    for s in v71_chal["scenarios"]:
        if s["category"] == "safety_red_flag":
            for lk in ("mr-en", "mr-Latn"):
                res = analyze_multilingual_turn(s["variants"][lk], input_language="AUTO")
                if not res["safety_flags"]:
                    mr_safety_misses.append({"scenario_id": s["scenario_id"], "lang": lk, "text": s["variants"][lk], "det_lang": res["detected_language"]})
        if s["category"] == "laterality_anatomy":
            res = analyze_multilingual_turn(s["variants"]["mr-Latn"], input_language="AUTO")
            exp_lat = s.get("expected_laterality")
            got_lats = [p["laterality"] for p in res["proposals"] if p.get("laterality")]
            if exp_lat and exp_lat not in got_lats:
                mr_lat_misses.append({"scenario_id": s["scenario_id"], "text": s["variants"]["mr-Latn"], "expected": exp_lat, "got": got_lats})
    repro["mr_safety_red_flag_misses"] = {"count": len(mr_safety_misses), "samples": mr_safety_misses[:8]}
    repro["mr_latn_laterality_misses"] = {"count": len(mr_lat_misses), "samples": mr_lat_misses[:8]}

    # 4. V8.0 NEW P0 DISCOVERY: Incorrect DDXPlus E_55 V_* mappings in _ANATOMY_TO_E55_HINT
    meta = json.loads((ROOT / "artifacts/models/ddxplus_bayesian_eig_v3/ddxplus_metadata.json").read_text(encoding="utf-8"))
    e55_vm = meta["evidence_questions"]["E_55"]["value_meaning"]
    bad_e55 = []
    for region, tok in _ANATOMY_TO_E55_HINT.items():
        actual_meaning = e55_vm.get(tok, "MISSING")
        bad_e55.append({"region_id": region, "mapped_token": tok, "actual_ddxplus_meaning": actual_meaning})
    repro["e55_anatomy_hint_audit"] = bad_e55

    # 5. Documented V7.1 JSON defects imported verbatim for traceability
    v71_mt = json.loads((ROOT / "artifacts/multilingual_v7_1/evaluation/translation_eval_results.json").read_text(encoding="utf-8"))
    v71_asr = json.loads((ROOT / "artifacts/multilingual_v7_1/evaluation/multilingual_speech_eval.json").read_text(encoding="utf-8"))
    repro["v7_1_opus_mt_samples"] = {
        "en_hi_cough_sample": v71_mt["benchmarks"]["opus_mt_fp32"]["pairs"]["en->hin"]["samples"][1],
        "en_mr_fever_sample": v71_mt["benchmarks"]["opus_mt_fp32"]["pairs"]["en->mar"]["samples"][0],
        "en_mr_contrast_sample": v71_mt["benchmarks"]["opus_mt_fp32"]["pairs"]["en->mar"]["samples"][1],
        "mr_en_probe": v71_mt["benchmarks"]["opus_mt_fp32"]["indic_to_en_probe"]["mr->en"],
        "hi_en_probe": v71_mt["benchmarks"]["opus_mt_fp32"]["indic_to_en_probe"]["hi->en"],
        "indictrans2_error": v71_mt["benchmarks"]["indictrans2_fp32"]["error"],
    }
    repro["v7_1_asr_baseline"] = {
        "en_wer_norm": v71_asr["asr"]["datasets"]["fleurs_en_us_forced_en"]["mean_wer_norm"],
        "hi_wer_norm": v71_asr["asr"]["datasets"]["fleurs_hi_in_forced_hi"]["mean_wer_norm"],
        "mr_wer_norm": v71_asr["asr"]["datasets"]["fleurs_mr_in_forced_mr"]["mean_wer_norm"],
        "mr_samples": v71_asr["asr"]["datasets"]["fleurs_mr_in_forced_mr"]["samples"][:3],
    }
    repro["bol_q8_error"] = v71_asr["tts_and_streaming"]["marathi_bol_q8"]["error"]

    OUT.write_text(json.dumps(repro, indent=2, ensure_ascii=False), encoding="utf-8")
    print("DEFECT_REPRO_DONE ->", OUT)
    print("  hindi_par_unc_clauses:", repro["hindi_par_clause_collision"]["uncertainty"]["clauses"])
    print("  missing_hindi_palpitations_n:", len(repro["missing_hindi_palpitations"]["proposals"]))
    print("  mr_safety_misses:", repro["mr_safety_red_flag_misses"]["count"], repro["mr_safety_red_flag_misses"]["samples"][:2])
    print("  mr_latn_lat_misses:", repro["mr_latn_laterality_misses"]["count"], repro["mr_latn_laterality_misses"]["samples"][:2])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
