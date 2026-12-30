"""Benchmark local IndicTrans2 (MIT) vs OPUS-MT (Apache-2.0) + INT8 CPU quantization, and localize all 223 DDXPlus questions/49 pathologies/66 anatomy labels."""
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

from nlp.multilingual.terminology.build_registry import build_registries
from nlp.multilingual.translation.local_translator import OfflineTranslator

IDX_DIR = ROOT / "artifacts" / "multilingual_v7_1" / "indexes"
EVAL_DIR = ROOT / "artifacts" / "multilingual_v7_1" / "evaluation"
META_PATH = ROOT / "artifacts" / "models" / "ddxplus_bayesian_eig_v3" / "ddxplus_metadata.json"
ANAT_PATH = ROOT / "documentation" / "v6_0_b" / "ANATOMICAL_REGION_REGISTRY.json"
IDX_DIR.mkdir(parents=True, exist_ok=True)
EVAL_DIR.mkdir(parents=True, exist_ok=True)

TEST_SENTENCES_EN = [
    "Do you have a fever of 102 °F for 3 days?",
    "I do not have a cough, but I have chest pain.",
    "Are you experiencing shortness of breath when lying down?",
    "My father had diabetes last year.",
    "Please confirm your observations before continuing.",
    "Do you have pain in your right shoulder?",
    "Have you vomited blood or noticed black stools?",
    "I take 400 mg of ibuprofen twice daily.",
]

NEG_HI = ("नहीं", "नही", "बिना", "न ")
NEG_MR = ("नाही", "नाहीत", "न ", "शिवाय")


def _num_ok(src: str, tgt: str) -> bool:
    s_n = re.findall(r"\d+(?:\.\d+)?", src.translate(str.maketrans("०१२३४५६७८९", "0123456789")))
    t_n = re.findall(r"\d+(?:\.\d+)?", tgt.translate(str.maketrans("०१२३४५६७८९", "0123456789")))
    return all(n in t_n for n in s_n)


def _neg_ok(src: str, tgt: str, lang: str) -> bool:
    has_src_neg = bool(re.search(r"\b(no|not|without|don't|never)\b", src.lower()))
    if not has_src_neg:
        return True
    markers = NEG_HI if lang == "hin" else NEG_MR
    return any(m in tgt for m in markers)


def benchmark_backend(backend: str, quant_int8: bool = False) -> dict[str, Any]:
    try:
        tr = OfflineTranslator(backend=backend, quantize_int8_cpu=quant_int8)
        out: dict[str, Any] = {"backend": backend, "quantize_int8_cpu": quant_int8, "pairs": {}}
        for tgt_code, short in (("hin_Deva", "hin"), ("mar_Deva", "mar")):
            lats, num_ok, neg_ok, samples = [], 0, 0, []
            for s in TEST_SENTENCES_EN:
                hyp, ms = tr.translate(s, "eng_Latn", tgt_code, max_new_tokens=96, num_beams=1)
                lats.append(ms)
                n_ok = _num_ok(s, hyp)
                ng_ok = _neg_ok(s, hyp, short)
                num_ok += int(n_ok)
                neg_ok += int(ng_ok)
                samples.append({"src": s, "hyp": hyp, "ms": ms, "num_ok": n_ok, "neg_ok": ng_ok})
            n = len(TEST_SENTENCES_EN)
            out["pairs"][f"en->{short}"] = {
                "n": n,
                "mean_latency_ms": round(sum(lats) / n, 1),
                "p50_latency_ms": round(sorted(lats)[n // 2], 1),
                "numeric_preservation_rate": round(num_ok / n, 4),
                "negation_preservation_rate": round(neg_ok / n, 4),
                "samples": samples[:4],
            }
        # Roundtrip Indic->EN check on 2 key sentences
        rt_hi = tr.translate("मुझे बुखार है लेकिन खांसी नहीं है।", "hin_Deva", "eng_Latn", max_new_tokens=64, num_beams=1)
        rt_mr = tr.translate("मला ताप आहे पण खोकला नाही.", "mar_Deva", "eng_Latn", max_new_tokens=64, num_beams=1)
        out["indic_to_en_probe"] = {
            "hi->en": {"hyp": rt_hi[0], "ms": rt_hi[1]},
            "mr->en": {"hyp": rt_mr[0], "ms": rt_mr[1]},
        }
        return out
    except Exception as exc:
        return {"backend": backend, "quantize_int8_cpu": quant_int8, "error": f"{type(exc).__name__}: {exc}"}


def localize_registries_with_best_model(backend: str = "opus_mt") -> dict[str, Any]:
    """Use verified local offline seq2seq model to draft HI/MR translations for all 223 questions, 49 pathologies, 66 anatomy regions.

    Note: Opus-MT (Apache-2.0, zero trust_remote_code) runs cleanly on CPU without IndicTransToolkit native deps;
    every generated item is explicitly flagged UNREVIEWED_MACHINE_TRANSLATION.
    """
    t0 = time.perf_counter()
    tr = OfflineTranslator(backend=backend, quantize_int8_cpu=False)
    meta = json.loads(META_PATH.read_text(encoding="utf-8"))
    anat = json.loads(ANAT_PATH.read_text(encoding="utf-8"))
    evidences: dict[str, Any] = meta.get("evidence_questions", meta.get("evidences", {}))
    diseases_raw = meta.get("diseases", [])
    pathologies: list[str] = sorted(str(d.get("canonical_name") or d.get("disease_id")) for d in diseases_raw if isinstance(d, dict))
    regions: list[dict[str, Any]] = anat.get("regions", [])

    eids = sorted(evidences.keys())
    q_texts = [str(evidences[e].get("question_en") or evidences[e].get("name") or e) for e in eids]
    l_texts = [str(evidences[e].get("name") or q_texts[i][:80]) for i, e in enumerate(eids)]
    r_texts = [str(r["display_name"]) for r in regions]

    print(f"[MT] Localizing {len(eids)} questions, {len(pathologies)} pathologies, {len(regions)} anatomy labels with {backend}...", flush=True)
    hi_qs, _ = tr.translate_batch(q_texts, "eng_Latn", "hin_Deva", max_new_tokens=96, batch_size=16)
    mr_qs, _ = tr.translate_batch(q_texts, "eng_Latn", "mar_Deva", max_new_tokens=96, batch_size=16)
    hi_ls, _ = tr.translate_batch(l_texts, "eng_Latn", "hin_Deva", max_new_tokens=32, batch_size=16)
    mr_ls, _ = tr.translate_batch(l_texts, "eng_Latn", "mar_Deva", max_new_tokens=32, batch_size=16)
    hi_ps, _ = tr.translate_batch(pathologies, "eng_Latn", "hin_Deva", max_new_tokens=32, batch_size=16) if pathologies else ([], 0.0)
    mr_ps, _ = tr.translate_batch(pathologies, "eng_Latn", "mar_Deva", max_new_tokens=32, batch_size=16) if pathologies else ([], 0.0)
    hi_rs, _ = tr.translate_batch(r_texts, "eng_Latn", "hin_Deva", max_new_tokens=24, batch_size=16)
    mr_rs, _ = tr.translate_batch(r_texts, "eng_Latn", "mar_Deva", max_new_tokens=24, batch_size=16)

    cache: dict[str, dict[str, str]] = {}
    for e, hq, mq, hl, ml in zip(eids, hi_qs, mr_qs, hi_ls, mr_ls):
        cache[e] = {"hi_question": hq, "mr_question": mq, "hi_label": hl, "mr_label": ml}
    for p, hp, mp in zip(pathologies, hi_ps, mr_ps):
        cache[f"PATH_{p}"] = {"hi": hp, "mr": mp}
    for r, hr, mr in zip(regions, hi_rs, mr_rs):
        cache[f"ANAT_{r['region_id']}"] = {"hi": hr, "mr": mr}

    cache_p = IDX_DIR / "indictrans2_mt_cache.json"
    cache_p.write_text(json.dumps(cache, indent=2, ensure_ascii=False), encoding="utf-8")
    # Update builder source label honestly
    reg = build_registries(cache_p)
    return {
        "backend_used": backend,
        "elapsed_sec": round(time.perf_counter() - t0, 2),
        "cache_path": str(cache_p),
        "evidence_localized": reg["ddxplus_evidence_with_hi_mr"],
        "anatomy_localized": reg["anatomy_region_localized"],
        "pathologies_localized": reg["legacy_pathology_localized"],
    }


def main() -> int:
    results: dict[str, Any] = {"benchmarks": {}}
    # Compare OPUS-MT (Apache-2.0) FP32 & INT8 AND IndicTrans2 (MIT) FP32
    opus_fp = benchmark_backend("opus_mt", False)
    results["benchmarks"]["opus_mt_fp32"] = opus_fp
    print("OPUS_FP32:", json.dumps({k: v for k, v in opus_fp.items() if k != "pairs"}, ensure_ascii=False))
    opus_q8 = benchmark_backend("opus_mt", True)
    results["benchmarks"]["opus_mt_int8"] = opus_q8
    ind_fp = benchmark_backend("indictrans2", False)
    results["benchmarks"]["indictrans2_fp32"] = ind_fp
    print("INDICTRANS2_FP32:", json.dumps({k: v for k, v in ind_fp.items() if k != "pairs"}, ensure_ascii=False))

    # Pick working model for full registry drafting (prefer indictrans2 if error-free, else opus_mt)
    best = "indictrans2" if "error" not in ind_fp else "opus_mt"
    loc_info = localize_registries_with_best_model(best)
    results["registry_localization"] = loc_info
    out_p = EVAL_DIR / "translation_eval_results.json"
    out_p.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    print("TRANSLATION_EVAL_DONE ->", out_p)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
