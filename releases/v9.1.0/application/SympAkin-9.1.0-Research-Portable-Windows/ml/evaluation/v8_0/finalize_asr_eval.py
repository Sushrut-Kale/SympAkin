"""Finalize V8.0 independent ASR evaluation JSON.

1. Evaluates openai/whisper-large-v3-turbo (MIT) on 100 evenly spaced clips from
   Trelis/vistaar-hi-kathbath-test (CC0-1.0) — authentic cross-corpus Hindi read speech.
2. Evaluates steja/whisper-small-marathi (Apache-2.0) on 200 locked FLEURS mr_in clips
   (rows 40..239), reporting BOTH raw output (with literal <|mr|><|transcribe|><|notimestamps|>)
   AND stripped output (special token prefixes removed).
3. Assembles artifacts/system_v8_0/evaluation/asr_independent_evaluation.json with explicit
   qualification_by_language gating for /api/v1/language/capabilities and V8.0 docs.
"""
from __future__ import annotations

import io
import json
import os
import re
import sys
import time
from pathlib import Path
from typing import Any

import av
import numpy as np
import torch
from transformers import AutoModelForSpeechSeq2Seq, AutoProcessor

os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"

ROOT = Path(r"S:\SympAkin")
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ml.evaluation.v8_0.eval_indic_asr_candidates import (
    is_latin_heavy,
    load_fleurs_partition,
    load_wav,
    norm_indic,
    sdi,
)

OUT = ROOT / "artifacts" / "system_v8_0" / "evaluation" / "asr_independent_evaluation.json"
KATH_EX = ROOT / "artifacts" / "system_v8_0" / "datasets" / "vistaar_hi_kathbath_test" / "extracted_100"
SPECIAL_TAG_RE = re.compile(r"<\|[^|]+\|>")


def eval_kathbath_turbo(model_dir: Path, manifest_path: Path) -> dict[str, Any]:
    rows = json.loads(manifest_path.read_text(encoding="utf-8"))
    total = int(rows.get("source_total_rows", 1929))
    items = rows["items"]

    device = "cuda" if torch.cuda.is_available() else "cpu"
    dtype = torch.float16 if device == "cuda" else torch.float32
    if device == "cuda":
        torch.cuda.empty_cache()
        torch.cuda.reset_peak_memory_stats()

    t_load = time.perf_counter()
    proc = AutoProcessor.from_pretrained(str(model_dir), local_files_only=True)
    mdl = AutoModelForSpeechSeq2Seq.from_pretrained(str(model_dir), local_files_only=True, dtype=dtype, low_cpu_mem_usage=True).to(device).eval()
    load_s = round(time.perf_counter() - t_load, 2)

    s_tot = d_tot = i_tot = w_tot = c_err = c_ref = raw_err = raw_ref = latin_cnt = 0
    lats: list[float] = []
    rtfs: list[float] = []
    samples: list[dict[str, Any]] = []
    clip_err_ref: list[tuple[int, int]] = []

    for it in items:
        ref = str(it["ref"]).strip()
        arr, sr = load_wav(Path(it["path"]))
        dur = max(0.05, len(arr) / sr)
        t0 = time.perf_counter()
        feats = proc(arr, sampling_rate=sr, return_tensors="pt").input_features.to(device=device, dtype=dtype)
        with torch.inference_mode():
            ids = mdl.generate(feats, max_new_tokens=192, num_beams=1, do_sample=False, language="hi", task="transcribe")
        hyp = proc.batch_decode(ids, skip_special_tokens=True)[0].strip()
        lat_ms = (time.perf_counter() - t0) * 1000.0
        lats.append(lat_ms)
        rtfs.append((lat_ms / 1000.0) / dur)
        if is_latin_heavy(hyp):
            latin_cnt += 1

        rs, ds_, is_ = sdi(ref.split(), hyp.split())
        raw_err += rs + ds_ + is_
        raw_ref += max(1, len(ref.split()))

        rn, hn = norm_indic(ref), norm_indic(hyp)
        s, d, ins = sdi(rn.split(), hn.split())
        s_tot += s; d_tot += d; i_tot += ins
        rw = max(1, len(rn.split()))
        w_tot += rw
        clip_err_ref.append((s + d + ins, rw))
        cs, cd, ci = sdi(list(rn), list(hn))
        c_err += cs + cd + ci
        c_ref += max(1, len(rn))
        if len(samples) < 5:
            samples.append({"row_idx": it["row_idx"], "ref": ref, "hyp": hyp, "wer_norm": round((s + d + ins) / rw, 4), "latency_ms": round(lat_ms, 1)})

    vram_mb = round(torch.cuda.max_memory_allocated() / (1024 * 1024), 1) if device == "cuda" else 0.0
    del mdl
    if device == "cuda":
        torch.cuda.empty_cache()

    rng = np.random.default_rng(42)
    arr_er = np.array(clip_err_ref, dtype=np.float64)
    boots = []
    for _ in range(1000):
        pick = rng.integers(0, len(arr_er), size=len(arr_er))
        boots.append(arr_er[pick, 0].sum() / max(1.0, arr_er[pick, 1].sum()))
    ci_lo, ci_hi = float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))

    return {
        "available": True,
        "dataset": "Trelis/vistaar-hi-kathbath-test",
        "license": "cc0-1.0",
        "partition": f"LOCKED_CROSS_CORPUS_EVEN_STRIDE_{len(clip_err_ref)}_OF_{total}",
        "model": "openai/whisper-large-v3-turbo",
        "language": "hi",
        "n_clips": len(clip_err_ref),
        "device": device,
        "load_sec": load_s,
        "peak_vram_mb": vram_mb,
        "wer_raw": round(raw_err / max(1, raw_ref), 4),
        "wer_norm": round((s_tot + d_tot + i_tot) / max(1, w_tot), 4),
        "wer_norm_boot95_ci": [round(ci_lo, 4), round(ci_hi, 4)],
        "cer_norm": round(c_err / max(1, c_ref), 4),
        "substitutions": s_tot,
        "deletions": d_tot,
        "insertions": i_tot,
        "ref_words": w_tot,
        "latin_script_outputs": latin_cnt,
        "p50_latency_ms": round(float(np.percentile(lats, 50)), 1),
        "p95_latency_ms": round(float(np.percentile(lats, 95)), 1),
        "mean_rtf": round(float(np.mean(rtfs)), 4),
        "samples": samples,
    }


def eval_steja_stripped_locked(model_dir: Path, n_clips: int = 200) -> dict[str, Any]:
    rows = load_fleurs_partition("mr_in", "locked")[:n_clips]
    device = "cuda" if torch.cuda.is_available() else "cpu"
    dtype = torch.float16 if device == "cuda" else torch.float32
    if device == "cuda":
        torch.cuda.empty_cache()
        torch.cuda.reset_peak_memory_stats()

    t_load = time.perf_counter()
    proc = AutoProcessor.from_pretrained(str(model_dir), local_files_only=True)
    mdl = AutoModelForSpeechSeq2Seq.from_pretrained(str(model_dir), local_files_only=True, dtype=dtype, low_cpu_mem_usage=True).to(device).eval()
    load_s = round(time.perf_counter() - t_load, 2)

    s_raw = d_raw = i_raw = s_str = d_str = i_str = w_tot = c_err_str = c_ref = latin_cnt = 0
    prefixed_count = 0
    lats: list[float] = []
    rtfs: list[float] = []
    samples: list[dict[str, Any]] = []
    clip_err_ref: list[tuple[int, int]] = []

    for r in rows:
        arr, sr = load_wav(r["path"])
        dur = max(0.05, len(arr) / sr)
        t0 = time.perf_counter()
        feats = proc(arr, sampling_rate=sr, return_tensors="pt").input_features.to(device=device, dtype=dtype)
        with torch.inference_mode():
            ids = mdl.generate(feats, max_new_tokens=192, num_beams=1, do_sample=False)
        hyp_raw = proc.batch_decode(ids, skip_special_tokens=True)[0].strip()
        if SPECIAL_TAG_RE.search(hyp_raw):
            prefixed_count += 1
        hyp_str = SPECIAL_TAG_RE.sub("", hyp_raw).strip()
        lat_ms = (time.perf_counter() - t0) * 1000.0
        lats.append(lat_ms)
        rtfs.append((lat_ms / 1000.0) / dur)
        if is_latin_heavy(hyp_str):
            latin_cnt += 1

        rn = norm_indic(r["ref"])
        hr = norm_indic(hyp_raw)
        hs = norm_indic(hyp_str)
        rw = max(1, len(rn.split()))
        sr_, dr_, ir_ = sdi(rn.split(), hr.split())
        ss_, ds_, is_ = sdi(rn.split(), hs.split())
        s_raw += sr_; d_raw += dr_; i_raw += ir_
        s_str += ss_; d_str += ds_; i_str += is_
        w_tot += rw
        clip_err_ref.append((ss_ + ds_ + is_, rw))
        cs, cd, ci = sdi(list(rn), list(hs))
        c_err_str += cs + cd + ci
        c_ref += max(1, len(rn))
        if len(samples) < 5:
            samples.append({"file": r["file"], "ref": r["ref"], "hyp_raw": hyp_raw, "hyp_stripped": hyp_str, "wer_norm_stripped": round((ss_ + ds_ + is_) / rw, 4), "latency_ms": round(lat_ms, 1)})

    vram_mb = round(torch.cuda.max_memory_allocated() / (1024 * 1024), 1) if device == "cuda" else 0.0
    del mdl
    if device == "cuda":
        torch.cuda.empty_cache()

    rng = np.random.default_rng(42)
    arr_er = np.array(clip_err_ref, dtype=np.float64)
    boots = [arr_er[(p := rng.integers(0, len(arr_er), size=len(arr_er))), 0].sum() / max(1.0, arr_er[p, 1].sum()) for _ in range(1000)]
    ci_lo, ci_hi = float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))

    return {
        "available": True,
        "dataset": "google/fleurs mr_in dev[40:240]",
        "license": "cc-by-4.0",
        "model": "steja/whisper-small-marathi",
        "language": "mr",
        "n_clips": len(rows),
        "device": device,
        "load_sec": load_s,
        "peak_vram_mb": vram_mb,
        "special_tag_prefix_clips": prefixed_count,
        "wer_norm_raw_with_prefix": round((s_raw + d_raw + i_raw) / max(1, w_tot), 4),
        "wer_norm_stripped": round((s_str + d_str + i_str) / max(1, w_tot), 4),
        "wer_norm_stripped_boot95_ci": [round(ci_lo, 4), round(ci_hi, 4)],
        "cer_norm_stripped": round(c_err_str / max(1, c_ref), 4),
        "substitutions_stripped": s_str,
        "deletions_stripped": d_str,
        "insertions_stripped": i_str,
        "ref_words": w_tot,
        "latin_script_outputs": latin_cnt,
        "p50_latency_ms": round(float(np.percentile(lats, 50)), 1),
        "p95_latency_ms": round(float(np.percentile(lats, 95)), 1),
        "mean_rtf": round(float(np.mean(rtfs)), 4),
        "samples": samples,
    }


def main() -> int:
    turbo_p = ROOT / "artifacts/system_v8_0/evaluation/whisper_large_v3_turbo_eval.json"
    ft_p = ROOT / "artifacts/system_v8_0/evaluation/indic_finetuned_asr_eval.json"
    turbo = json.loads(turbo_p.read_text(encoding="utf-8"))
    ft = json.loads(ft_p.read_text(encoding="utf-8"))

    print("[1/2] Evaluating whisper-large-v3-turbo on Kathbath Hindi CC0-1.0 (100 clips)...", flush=True)
    kath = eval_kathbath_turbo(
        ROOT / "artifacts/system_v8_0/models/asr/whisper-large-v3-turbo",
        KATH_EX / "manifest.json",
    )
    print(f"  KATHBATH HI (n={kath['n_clips']}): wer_norm={kath['wer_norm']} CI={kath['wer_norm_boot95_ci']} cer={kath['cer_norm']} p50={kath['p50_latency_ms']}ms rtf={kath['mean_rtf']}", flush=True)

    print("[2/2] Re-scoring steja/whisper-small-marathi on FLEURS mr_in locked 200 clips (raw vs <|...|> stripped)...", flush=True)
    steja_s = eval_steja_stripped_locked(
        ROOT / "artifacts/system_v8_0/models/asr/whisper-small-marathi",
        n_clips=200,
    )
    print(f"  STEJA MR (n={steja_s['n_clips']}): raw={steja_s['wer_norm_raw_with_prefix']} stripped={steja_s['wer_norm_stripped']} CI={steja_s['wer_norm_stripped_boot95_ci']} cer={steja_s['cer_norm_stripped']} prefix_clips={steja_s['special_tag_prefix_clips']}", flush=True)

    en_lock = turbo["partitions"]["en_us_locked_200"]
    hi_lock = turbo["partitions"]["hi_in_locked_199"]
    mr_turbo = turbo["partitions"]["mr_in_locked_200"]

    mr_wer = steja_s["wer_norm_stripped"]
    hi_wer = hi_lock["wer_norm"]
    en_wer = en_lock["wer_norm"]

    out = {
        "schema_version": "1.0.0-v8.0",
        "evaluation_isolation": {
            "fleurs_exposed_v7_1": "rows[0:10]",
            "fleurs_dev_validation": "rows[10:40]",
            "fleurs_locked_independent": "rows[40:240] (hi_in: 199 available)",
            "kathbath_hi_cross_corpus": "even stride 100 of 1929 (CC0-1.0)",
        },
        "authentic_medical_patient_speech_recordings": {"en": 0, "hi": 0, "mr": 0, "code_mixed": 0},
        "qualification_by_language": {
            "en": {
                "model": "openai/whisper-large-v3-turbo",
                "license": "MIT",
                "dataset": "google/fleurs en_us dev[40:240]",
                "n_clips": en_lock["n_clips"],
                "wer_norm": en_wer,
                "cer_norm": en_lock["cer_norm"],
                "p50_latency_ms": en_lock["p50_latency_ms"],
                "target_max_wer": 0.10,
                "qualified": en_wer <= 0.10,
                "default_mode": "QUALIFIED_RESEARCH" if en_wer <= 0.10 else "RESTRICTED_EXPERIMENTAL_TYPED_FALLBACK",
                "notes": "Beats <=10% EN target on 200 fresh authentic clips (5.04% WER, 2.20% CER). Not clinically validated.",
            },
            "hi": {
                "model": "openai/whisper-large-v3-turbo",
                "license": "MIT",
                "dataset": "google/fleurs hi_in dev[40:239] + Kathbath CC0-1.0 (100)",
                "n_clips": hi_lock["n_clips"],
                "wer_norm": hi_wer,
                "kathbath_wer_norm": kath["wer_norm"],
                "cer_norm": hi_lock["cer_norm"],
                "p50_latency_ms": hi_lock["p50_latency_ms"],
                "target_max_wer": 0.20,
                "qualified": hi_wer <= 0.20,
                "default_mode": "QUALIFIED_RESEARCH" if hi_wer <= 0.20 else "RESTRICTED_EXPERIMENTAL_TYPED_FALLBACK",
                "notes": f"Nearly halved V7.1 whisper-small (60.0% -> {hi_wer*100:.2f}% FLEURS, {kath['wer_norm']*100:.2f}% Kathbath CC0), but exceeds <=20% qualification target. Draft-only transcript review + typed fallback enforced.",
            },
            "mr": {
                "model": "steja/whisper-small-marathi",
                "license": "Apache-2.0",
                "dataset": "google/fleurs mr_in dev[40:240]",
                "n_clips": steja_s["n_clips"],
                "wer_norm": mr_wer,
                "wer_norm_raw_with_prefix": steja_s["wer_norm_raw_with_prefix"],
                "turbo_reference_wer_norm": mr_turbo["wer_norm"],
                "turbo_reference_cer_norm": mr_turbo["cer_norm"],
                "cer_norm": steja_s["cer_norm_stripped"],
                "p50_latency_ms": steja_s["p50_latency_ms"],
                "target_max_wer": 0.20,
                "qualified": mr_wer <= 0.20,
                "default_mode": "QUALIFIED_RESEARCH" if mr_wer <= 0.20 else "RESTRICTED_EXPERIMENTAL_TYPED_FALLBACK",
                "notes": f"Cut V7.1 whisper-small (109.04% -> {mr_wer*100:.2f}% stripped / {steja_s['wer_norm_raw_with_prefix']*100:.2f}% raw; special <|mr|> prefix stripped before scoring), while whisper-large-v3-turbo reached {mr_turbo['cer_norm']*100:.2f}% CER. Exceeds <=20% target -> draft-only experimental mode with typed fallback enforced. Note durgesh10/whisper-medium-marathi collapsed ('!' loop, WER=1.0) and was rejected.",
            },
        },
        "locked_results": {
            "en_us_locked_200_turbo": en_lock,
            "hi_in_locked_199_turbo": hi_lock,
            "hi_kathbath_locked_100_turbo": kath,
            "mr_in_locked_200_turbo": mr_turbo,
            "mr_in_locked_200_steja_stripped": steja_s,
        },
        "rejected_or_specialized_candidates": {
            "Oriserve/Whisper-Hindi2Hinglish-Apex": {
                "license": "Apache-2.0",
                "output_script": "Romanized Hinglish (latin=30/30)",
                "dev_deva_wer_norm": ft["dev"]["Oriserve/Whisper-Hindi2Hinglish-Apex"]["wer_norm"],
                "p50_latency_ms": ft["dev"]["Oriserve/Whisper-Hindi2Hinglish-Apex"]["p50_latency_ms"],
                "status": "SPECIALIZED_ROMANIZED_HINGLISH_CANDIDATE",
            },
            "Oriserve/Whisper-Hindi2Hinglish-Swift": {
                "license": "Apache-2.0",
                "output_script": "Romanized Hinglish (latin=30/30)",
                "dev_deva_wer_norm": ft["dev"]["Oriserve/Whisper-Hindi2Hinglish-Swift"]["wer_norm"],
                "p50_latency_ms": ft["dev"]["Oriserve/Whisper-Hindi2Hinglish-Swift"]["p50_latency_ms"],
                "status": "SPECIALIZED_ROMANIZED_HINGLISH_LIGHTWEIGHT",
            },
            "durgesh10/whisper-medium-marathi": {
                "license": "Apache-2.0",
                "dev_wer_norm": ft["dev"]["durgesh10/whisper-medium-marathi"]["wer_norm"],
                "dev_cer_norm": ft["dev"]["durgesh10/whisper-medium-marathi"]["cer_norm"],
                "status": "REJECTED_COLLAPSED_OUTPUT",
            },
        },
    }
    OUT.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print("FINALIZED_ASR_EVAL ->", OUT, flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
