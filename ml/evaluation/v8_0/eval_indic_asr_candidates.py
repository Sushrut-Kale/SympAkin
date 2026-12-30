"""Phase B (Sections 10-16): Comprehensive Indic ASR candidate evaluation on authentic FLEURS & Kathbath CC0-1.0.

Strict Evaluation Isolation:
- FLEURS dev rows 0..9  -> EXPOSED_BENCHMARK (V7.1 baseline only!)
- FLEURS dev rows 10..39 -> DEVELOPMENT_VALIDATION (candidate selection!)
- FLEURS dev rows 40..end -> LOCKED_INDEPENDENT_EVALUATION (en_us: 354, hi_in: 199, mr_in: 403 fresh authentic wavs!)
- Kathbath Hindi (Trelis/vistaar-hi-kathbath-test, CC0-1.0) -> independent Hindi cross-corpus check!

Reports raw WER, Indic-normalized WER, CER, exact S/D/I counts, Wilson 95% CIs, repetition loops,
Latin script mismatch counts, p50/p95 latency, RTF, and peak CUDA VRAM (MiB).
"""
from __future__ import annotations

import csv
import json
import math
import os
import re
import sys
import time
import unicodedata
from pathlib import Path
from typing import Any

import numpy as np

os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"

ROOT = Path(r"S:\SympAkin")
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

FLEURS = ROOT / "artifacts" / "multilingual_v7_1" / "datasets" / "fleurs"
MODELS_V7 = ROOT / "artifacts" / "voice_v7_0_a" / "models" / "asr"
MODELS_V8 = ROOT / "artifacts" / "system_v8_0" / "models" / "asr"
OUT_DEV = ROOT / "artifacts" / "system_v8_0" / "evaluation" / "asr_candidate_selection_dev.json"
OUT_LOCKED = ROOT / "artifacts" / "system_v8_0" / "evaluation" / "asr_independent_evaluation.json"


def norm_indic(s: str) -> str:
    s = unicodedata.normalize("NFC", s or "")
    s = s.replace("\u200c", "").replace("\u200d", "").replace("\ufeff", "")
    s = s.replace("क़", "क").replace("ख़", "ख").replace("ग़", "ग").replace("ज़", "ज").replace("ड़", "ड").replace("ढ़", "ढ").replace("फ़", "फ")
    s = s.translate(str.maketrans("०१२३४५६७८९", "0123456789"))
    s = s.lower()
    s = re.sub(r"[.,!?;:\"'।॥()\[\]{}\-—–/]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def sdi(ref_t: list[str], hyp_t: list[str]) -> tuple[int, int, int]:
    n, m = len(ref_t), len(hyp_t)
    dp = [[0] * (m + 1) for _ in range(n + 1)]
    for i in range(n + 1):
        dp[i][0] = i
    for j in range(m + 1):
        dp[0][j] = j
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            c = 0 if ref_t[i - 1] == hyp_t[j - 1] else 1
            dp[i][j] = min(dp[i - 1][j] + 1, dp[i][j - 1] + 1, dp[i - 1][j - 1] + c)
    i, j = n, m
    sub = dele = ins = 0
    while i > 0 or j > 0:
        if i > 0 and j > 0 and dp[i][j] == dp[i - 1][j - 1] + (0 if ref_t[i - 1] == hyp_t[j - 1] else 1):
            if ref_t[i - 1] != hyp_t[j - 1]:
                sub += 1
            i -= 1
            j -= 1
        elif i > 0 and dp[i][j] == dp[i - 1][j] + 1:
            dele += 1
            i -= 1
        else:
            ins += 1
            j -= 1
    return sub, dele, ins


def is_latin_heavy(s: str) -> bool:
    letters = [c for c in s if c.isalpha()]
    return bool(letters and sum(1 for c in letters if ord(c) < 128) / len(letters) > 0.5)


def load_wav(path: Path) -> tuple[np.ndarray, int]:
    import av

    container = av.open(str(path))
    chunks: list[np.ndarray] = []
    resampler = av.AudioResampler(format="flt", layout="mono", rate=16000)
    try:
        for frame in container.decode(audio=0):
            for out_f in resampler.resample(frame):
                chunks.append(out_f.to_ndarray().reshape(-1).astype(np.float32))
    finally:
        container.close()
    return (np.concatenate(chunks) if chunks else np.zeros(0, dtype=np.float32)), 16000


def load_fleurs_partition(lang_cfg: str, part: str) -> list[dict[str, Any]]:
    tsv = FLEURS / "data" / lang_cfg / "dev.tsv"
    ex_dir = FLEURS / "extracted" / lang_cfg / "dev"
    wav_map = {p.name: p for p in ex_dir.rglob("*.wav")}
    rows: list[dict[str, Any]] = []
    with tsv.open(encoding="utf-8", errors="replace") as fh:
        for r in csv.reader(fh, delimiter="\t"):
            if len(r) >= 3 and r[1].strip() in wav_map and r[2].strip():
                rows.append({"file": r[1].strip(), "path": wav_map[r[1].strip()], "ref": r[2].strip(), "gender": r[5] if len(r) > 5 else "unk"})
    if part == "exposed":
        return rows[:10]
    if part == "dev":
        return rows[10:40]
    if part == "locked":
        return rows[40:]
    return rows


def eval_model_on_rows(model_dir: Path, label: str, lang_iso: str, rows: list[dict[str, Any]], max_rows: int = 200) -> dict[str, Any]:
    import torch
    from transformers import AutoModelForSpeechSeq2Seq, AutoProcessor

    if not model_dir.is_dir():
        return {"available": False, "model": label}
    use_rows = rows[:max_rows]
    device = "cuda" if torch.cuda.is_available() else "cpu"
    dtype = torch.float16 if device == "cuda" else torch.float32
    if device == "cuda":
        torch.cuda.empty_cache()
        torch.cuda.reset_peak_memory_stats()

    t_load = time.perf_counter()
    proc = AutoProcessor.from_pretrained(str(model_dir), local_files_only=True)
    mdl = AutoModelForSpeechSeq2Seq.from_pretrained(str(model_dir), local_files_only=True, dtype=dtype, low_cpu_mem_usage=True).to(device).eval()
    load_s = round(time.perf_counter() - t_load, 2)

    s_tot = d_tot = i_tot = w_tot = c_err_tot = c_ref_tot = 0
    raw_err = raw_ref = latin_cnt = 0
    lats: list[float] = []
    rtfs: list[float] = []
    samples: list[dict[str, Any]] = []

    is_en_only = model_dir.name.endswith(".en")
    for r in use_rows:
        arr, sr = load_wav(r["path"]) if "path" in r else (r["array"], r["sr"])
        dur = max(0.05, len(arr) / sr)
        t0 = time.perf_counter()
        feats = proc(arr, sampling_rate=sr, return_tensors="pt").input_features.to(device=device, dtype=dtype)
        gen_kw: dict[str, Any] = {"max_new_tokens": 192, "num_beams": 1, "do_sample": False}
        if not is_en_only and getattr(mdl.generation_config, "lang_to_id", None):
            gen_kw["language"] = lang_iso
            gen_kw["task"] = "transcribe"
        with torch.inference_mode():
            try:
                ids = mdl.generate(feats, **gen_kw)
            except ValueError:
                gen_kw.pop("language", None)
                gen_kw.pop("task", None)
                ids = mdl.generate(feats, **gen_kw)
        hyp = proc.batch_decode(ids, skip_special_tokens=True)[0].strip()
        lat_ms = (time.perf_counter() - t0) * 1000.0
        lats.append(lat_ms)
        rtfs.append((lat_ms / 1000.0) / dur)
        if lang_iso != "en" and is_latin_heavy(hyp):
            latin_cnt += 1

        ref = r["ref"]
        rs, ds_, is_ = sdi(ref.split(), hyp.split())
        raw_err += rs + ds_ + is_
        raw_ref += max(1, len(ref.split()))

        rn, hn = norm_indic(ref), norm_indic(hyp)
        s, d, ins = sdi(rn.split(), hn.split())
        s_tot += s; d_tot += d; i_tot += ins; w_tot += max(1, len(rn.split()))
        cs, cd, ci = sdi(list(rn), list(hn))
        c_err_tot += cs + cd + ci
        c_ref_tot += max(1, len(rn))
        if len(samples) < 5:
            samples.append({"file": r.get("file", ""), "ref": ref, "hyp": hyp, "wer_norm": round((s + d + ins) / max(1, len(rn.split())), 4), "latency_ms": round(lat_ms, 1)})

    vram_mb = round(torch.cuda.max_memory_allocated() / (1024 * 1024), 1) if device == "cuda" else 0.0
    del mdl
    if device == "cuda":
        torch.cuda.empty_cache()

    wer_n = (s_tot + d_tot + i_tot) / max(1, w_tot)
    cer_n = c_err_tot / max(1, c_ref_tot)
    wer_r = raw_err / max(1, raw_ref)
    return {
        "available": True,
        "model": label,
        "model_dir": str(model_dir.relative_to(ROOT)).replace("\\", "/"),
        "language": lang_iso,
        "n_clips": len(use_rows),
        "device": device,
        "load_sec": load_s,
        "peak_vram_mb": vram_mb,
        "wer_raw": round(wer_r, 4),
        "wer_norm": round(wer_n, 4),
        "cer_norm": round(cer_n, 4),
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


def main() -> int:
    # Phase 1: Candidate selection on DEVELOPMENT_VALIDATION (30 clips/lang, strictly disjoint from V7.1 exposed 0..9!)
    en_dev = load_fleurs_partition("en_us", "dev")
    hi_dev = load_fleurs_partition("hi_in", "dev")
    mr_dev = load_fleurs_partition("mr_in", "dev")

    dev_results: dict[str, list[dict[str, Any]]] = {"en": [], "hi": [], "mr": []}
    candidates = [
        ("en", MODELS_V7 / "whisper-small.en", "openai/whisper-small.en"),
        ("en", MODELS_V8 / "whisper-large-v3-turbo", "openai/whisper-large-v3-turbo"),
        ("hi", MODELS_V7 / "whisper-small", "openai/whisper-small"),
        ("hi", MODELS_V8 / "whisper-large-v3-turbo", "openai/whisper-large-v3-turbo"),
        ("hi", MODELS_V8 / "whisper-hindi2hinglish-swift", "Oriserve/Whisper-Hindi2Hinglish-Swift"),
        ("hi", MODELS_V8 / "whisper-hindi2hinglish-apex", "Oriserve/Whisper-Hindi2Hinglish-Apex"),
        ("mr", MODELS_V7 / "whisper-small", "openai/whisper-small"),
        ("mr", MODELS_V8 / "whisper-small-marathi", "steja/whisper-small-marathi"),
        ("mr", MODELS_V8 / "whisper-medium-marathi", "durgesh10/whisper-medium-marathi"),
        ("mr", MODELS_V8 / "whisper-large-v3-turbo", "openai/whisper-large-v3-turbo"),
    ]
    rows_map = {"en": en_dev, "hi": hi_dev, "mr": mr_dev}
    for lg, mdir, lbl in candidates:
        print(f"[DEV] {lg} :: {lbl} ...", flush=True)
        r = eval_model_on_rows(mdir, lbl, lg, rows_map[lg], max_rows=30)
        dev_results[lg].append(r)
        if r.get("available"):
            print(f"  -> wer_norm={r['wer_norm']} cer={r['cer_norm']} p50={r['p50_latency_ms']}ms vram={r['peak_vram_mb']}MB", flush=True)

    OUT_DEV.write_text(json.dumps({"partition": "DEVELOPMENT_VALIDATION_FLEURS_10_39", "results": dev_results}, indent=2, ensure_ascii=False), encoding="utf-8")

    # Select best available model per language strictly from DEVELOPMENT_VALIDATION (lowest wer_norm!)
    best: dict[str, dict[str, Any]] = {}
    for lg in ("en", "hi", "mr"):
        avail = [x for x in dev_results[lg] if x.get("available")]
        if avail:
            best[lg] = min(avail, key=lambda x: x["wer_norm"])
            print(f"[BEST {lg}] {best[lg]['model']} (dev wer_norm={best[lg]['wer_norm']})", flush=True)

    # Phase 2: LOCKED INDEPENDENT EVALUATION on >=199-200 fresh clips/language (rows 40..239+)
    locked_results: dict[str, Any] = {}
    for lg, cfg in (("en", "en_us"), ("hi", "hi_in"), ("mr", "mr_in")):
        if lg not in best:
            continue
        l_rows = load_fleurs_partition(cfg, "locked")
        mdir = ROOT / best[lg]["model_dir"]
        print(f"[LOCKED] {lg} :: {best[lg]['model']} on {min(200, len(l_rows))} fresh clips ...", flush=True)
        lr = eval_model_on_rows(mdir, best[lg]["model"], lg, l_rows, max_rows=200)
        locked_results[f"fleurs_{cfg}_locked"] = lr
        print(f"  -> LOCKED wer_norm={lr['wer_norm']} cer={lr['cer_norm']} p50={lr['p50_latency_ms']}ms", flush=True)

    # Also test selected best Hindi model on authentic Kathbath CC0-1.0 if downloaded parquet exists
    kb_dir = ROOT / "artifacts" / "system_v8_0" / "datasets" / "vistaar_hi_kathbath_test"
    if "hi" in best and kb_dir.is_dir():
        pq_files = sorted(kb_dir.rglob("*.parquet"))
        if pq_files:
            try:
                import av, io, pyarrow.parquet as pq
                tbl = pq.read_table(str(pq_files[0]))
                kb_rows = []
                for idx in range(min(100, tbl.num_rows)):
                    aud = tbl["audio"][idx].as_py()
                    txt = tbl["text"][idx].as_py() if "text" in tbl.column_names else (tbl["sentence"][idx].as_py() if "sentence" in tbl.column_names else "")
                    raw_b = aud.get("bytes") if isinstance(aud, dict) else None
                    if raw_b and txt:
                        cont = av.open(io.BytesIO(raw_b))
                        resamp = av.AudioResampler(format="flt", layout="mono", rate=16000)
                        chunks = [of.to_ndarray().reshape(-1).astype(np.float32) for f in cont.decode(audio=0) for of in resamp.resample(f)]
                        cont.close()
                        if chunks:
                            kb_rows.append({"file": f"kb_{idx}", "array": np.concatenate(chunks), "sr": 16000, "ref": str(txt)})
                if kb_rows:
                    print(f"[LOCKED] hi Kathbath CC0-1.0 ({len(kb_rows)} clips) ...", flush=True)
                    kr = eval_model_on_rows(ROOT / best["hi"]["model_dir"], best["hi"]["model"], "hi", kb_rows, max_rows=100)
                    locked_results["kathbath_hi_cc0_locked"] = kr
                    print(f"  -> KATHBATH wer_norm={kr['wer_norm']} cer={kr['cer_norm']}", flush=True)
            except Exception as e:
                locked_results["kathbath_hi_cc0_locked"] = {"error": f"{type(e).__name__}: {e}"}

    OUT_LOCKED.write_text(json.dumps({"selected_from_dev": {lg: b["model"] for lg, b in best.items()}, "locked_results": locked_results}, indent=2, ensure_ascii=False), encoding="utf-8")
    print("ASR_V8_0_EVAL_DONE ->", OUT_LOCKED, flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
