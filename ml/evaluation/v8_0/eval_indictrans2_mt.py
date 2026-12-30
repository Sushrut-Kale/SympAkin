"""Phase C (Sections 17-19): Isolated IndicTrans2-200M (transformers==4.47.1) vs OPUS-MT clinical evaluation.

Runs inside .venv_mt (leaving .venv_nlp CUDA environment completely untouched!).
Directly reproduces and compares all documented OPUS-MT clinical failures:
- cough -> migraine
- reversed negation
- dropped 102 °F / 3 days
- nonsensical Marathi -> English
"""
from __future__ import annotations

import json
import os
import re
import sys
import time
from pathlib import Path
from typing import Any

os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"

ROOT = Path(r"S:\SympAkin")
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

OUT = ROOT / "artifacts" / "system_v8_0" / "evaluation" / "translation_eval_v8_0.json"

EN_TESTS = [
    ("Do you have a fever of 102 °F for 3 days?", ["102", "3"], False),
    ("I do not have a cough, but I have chest pain.", [], True),
    ("Are you experiencing shortness of breath when lying down?", [], False),
    ("My father had diabetes last year.", [], False),
    ("Do you have pain in your right knee?", [], False),
    ("I cannot breathe right now.", [], True),
    ("I have nausea without vomiting for 2 days.", ["2"], True),
    ("Maybe I have a skin rash, I am not sure.", [], True),
]
INDIC_TO_EN = [
    ("hin_Deva", "मुझे बुखार नहीं है लेकिन खांसी है।", "no fever, yes cough"),
    ("hin_Deva", "मुझे तीन दिन से 102 डिग्री बुखार है।", "102 fever 3 days"),
    ("mar_Deva", "मला ताप नाही पण खोकला आहे.", "no fever, yes cough"),
    ("mar_Deva", "मला श्वास घेता येत नाही.", "cannot breathe"),
    ("mar_Deva", "माझ्या उजव्या गुडघ्यात दुखतंय.", "right knee pain"),
]

_DEVA_TO_LAT = str.maketrans("०१२३४५६७८९", "0123456789")


def check_num(hyp: str, nums: list[str]) -> bool:
    hn = hyp.translate(_DEVA_TO_LAT)
    return all(n in hn for n in nums)


def check_neg(hyp: str, has_neg: bool, tgt_lang: str) -> bool:
    if not has_neg:
        return True
    if tgt_lang == "hin_Deva":
        return any(k in hyp for k in ("नहीं", "नही", "बिना", "बगैर"))
    if tgt_lang == "mar_Deva":
        return any(k in hyp for k in ("नाही", "नव्हत", "शिवाय"))
    return any(k in hyp.lower() for k in ("no ", "not ", "don't", "cannot", "without", "never"))


def main() -> int:
    import transformers
    import torch
    from nlp.multilingual.translation.local_translator import _DirectIndicTransTokenizer
    from transformers import AutoModelForSeq2SeqLM

    print(f"[.venv_mt] transformers={transformers.__version__}, torch={torch.__version__}, cuda={torch.cuda.is_available()}", flush=True)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    trans_root = ROOT / "artifacts/multilingual_v7_1/models/translation"

    res: dict[str, Any] = {
        "runtime_env": ".venv_mt",
        "transformers_version": transformers.__version__,
        "torch_version": torch.__version__,
        "device": device,
        "indictrans2_en_to_indic": {},
        "indictrans2_indic_to_en": [],
    }

    # 1. EN -> HI & EN -> MR
    p_en_ind = trans_root / "rotary-indictrans2-en-indic-dist-200M"
    tok_ei = _DirectIndicTransTokenizer(p_en_ind)
    mdl_ei = AutoModelForSeq2SeqLM.from_pretrained(str(p_en_ind), local_files_only=True, trust_remote_code=True).to(device).eval()

    for tgt in ("hin_Deva", "mar_Deva"):
        samples = []
        lats = []
        num_ok_c = num_tot = neg_ok_c = neg_tot = 0
        for src, req_nums, has_neg in EN_TESTS:
            enc = {k: v.to(device) for k, v in tok_ei.encode_batch([src], "eng_Latn", tgt).items()}
            t0 = time.perf_counter()
            with torch.inference_mode():
                out = mdl_ei.generate(**enc, max_new_tokens=96, num_beams=1, use_cache=True)
            dt = (time.perf_counter() - t0) * 1000.0
            hyp = tok_ei.decode_batch(out)[0]
            lats.append(dt)
            n_ok = check_num(hyp, req_nums)
            g_ok = check_neg(hyp, has_neg, tgt)
            if req_nums:
                num_tot += 1
                num_ok_c += int(n_ok)
            if has_neg:
                neg_tot += 1
                neg_ok_c += int(g_ok)
            samples.append({"src": src, "hyp": hyp, "ms": round(dt, 1), "num_ok": n_ok, "neg_ok": g_ok})
            print(f"  en->{tgt}: {hyp} ({dt:.0f}ms)", flush=True)
        res["indictrans2_en_to_indic"][tgt] = {
            "n": len(EN_TESTS),
            "p50_ms": round(sorted(lats)[len(lats) // 2], 1),
            "numeric_preservation": round(num_ok_c / max(1, num_tot), 4),
            "negation_preservation": round(neg_ok_c / max(1, neg_tot), 4),
            "samples": samples,
        }
    del mdl_ei

    # 2. HI/MR -> EN
    p_ind_en = trans_root / "rotary-indictrans2-indic-en-dist-200M"
    tok_ie = _DirectIndicTransTokenizer(p_ind_en)
    mdl_ie = AutoModelForSeq2SeqLM.from_pretrained(str(p_ind_en), local_files_only=True, trust_remote_code=True).to(device).eval()
    for src_lg, src_txt, gloss in INDIC_TO_EN:
        enc = {k: v.to(device) for k, v in tok_ie.encode_batch([src_txt], src_lg, "eng_Latn").items()}
        t0 = time.perf_counter()
        with torch.inference_mode():
            out = mdl_ie.generate(**enc, max_new_tokens=96, num_beams=1, use_cache=True)
        dt = (time.perf_counter() - t0) * 1000.0
        hyp = tok_ie.decode_batch(out)[0]
        res["indictrans2_indic_to_en"].append({"src_lang": src_lg, "src": src_txt, "gloss": gloss, "hyp": hyp, "ms": round(dt, 1)})
        print(f"  {src_lg}->en: {src_txt} => {hyp} ({dt:.0f}ms)", flush=True)

    # Record V7.1 OPUS-MT baseline side-by-side for direct comparison
    v71_mt = json.loads((ROOT / "artifacts/multilingual_v7_1/evaluation/translation_eval_results.json").read_text(encoding="utf-8"))
    res["opus_mt_v7_1_baseline"] = v71_mt["benchmarks"]["opus_mt_fp32"]
    res["safety_policy"] = "TRANSLATION_IS_DRAFT_ONLY_NEVER_WRITES_MEDICAL_EVIDENCE_DIRECTLY"

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
    print("INDICTRANS2_EVAL_DONE ->", OUT, flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
