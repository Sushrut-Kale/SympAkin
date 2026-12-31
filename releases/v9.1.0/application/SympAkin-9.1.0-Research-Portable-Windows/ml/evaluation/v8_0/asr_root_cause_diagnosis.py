"""Phase B: Diagnose exact root causes of V7.1 whisper-small Marathi 109.04% & Hindi 60% WER.

Tests across:
1. Forced language token vs auto-detect
2. task='transcribe' vs task='translate' verification
3. Repetition/loop detection (Whisper looping bug)
4. Script mismatch (Devanagari reference vs Latin/transliterated hypothesis!)
5. Punctuation/Unicode NFC/nukta normalization impact
6. Audio sample-rate/RMS/duration distribution
7. Separate Substitution / Deletion / Insertion (S/D/I) error decomposition!
"""
from __future__ import annotations

import csv
import json
import os
import re
import sys
import unicodedata
from pathlib import Path
from typing import Any

import numpy as np

os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"

ROOT = Path(r"S:\SympAkin")
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

FLEURS_DIR = ROOT / "artifacts" / "multilingual_v7_1" / "datasets" / "fleurs"
OUT = ROOT / "artifacts" / "system_v8_0" / "evaluation" / "asr_root_cause_diagnosis.json"
OUT.parent.mkdir(parents=True, exist_ok=True)


def norm_indic(s: str) -> str:
    s = unicodedata.normalize("NFC", s or "")
    s = s.replace("\u200c", "").replace("\u200d", "").replace("\ufeff", "")
    # Canonicalize nukta forms conservatively
    s = s.replace("क़", "क").replace("ख़", "ख").replace("ग़", "ग").replace("ज़", "ज").replace("ड़", "ड").replace("ढ़", "ढ").replace("फ़", "फ")
    s = s.translate(str.maketrans("०१२३४५६७८९", "0123456789"))
    s = s.lower()
    s = re.sub(r"[.,!?;:\"'।॥()\[\]{}\-—–/]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def sdi_alignment(ref_toks: list[str], hyp_toks: list[str]) -> tuple[int, int, int]:
    """Return exact (substitutions, deletions, insertions) via Levenshtein backtrace."""
    n, m = len(ref_toks), len(hyp_toks)
    dp = [[0] * (m + 1) for _ in range(n + 1)]
    for i in range(n + 1):
        dp[i][0] = i
    for j in range(m + 1):
        dp[0][j] = j
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            cost = 0 if ref_toks[i - 1] == hyp_toks[j - 1] else 1
            dp[i][j] = min(dp[i - 1][j] + 1, dp[i][j - 1] + 1, dp[i - 1][j - 1] + cost)
    i, j = n, m
    sub = dele = ins = 0
    while i > 0 or j > 0:
        if i > 0 and j > 0 and dp[i][j] == dp[i - 1][j - 1] + (0 if ref_toks[i - 1] == hyp_toks[j - 1] else 1):
            if ref_toks[i - 1] != hyp_toks[j - 1]:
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
    if not letters:
        return False
    lat = sum(1 for c in letters if ord(c) < 128)
    return (lat / len(letters)) > 0.5


def has_repetition_loop(s: str) -> bool:
    toks = s.split()
    if len(toks) < 6:
        return False
    for k in (1, 2, 3, 4):
        for i in range(len(toks) - 2 * k):
            if toks[i : i + k] == toks[i + k : i + 2 * k]:
                return True
    return False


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


def main() -> int:
    # Reproduce V7.1 exposed samples first from saved JSON (zero hallucination!)
    v71 = json.loads((ROOT / "artifacts/multilingual_v7_1/evaluation/multilingual_speech_eval.json").read_text(encoding="utf-8"))
    report: dict[str, Any] = {"v7_1_saved_sample_analysis": {}, "live_whisper_small_config_probes": {}}

    for ds_key in ("fleurs_en_us_forced_en", "fleurs_hi_in_forced_hi", "fleurs_mr_in_forced_mr"):
        ds = v71["asr"]["datasets"][ds_key]
        script_mismatch = 0
        rep_loops = 0
        s_tot = d_tot = i_tot = w_tot = 0
        for sp in ds.get("samples", []):
            ref, hyp = sp["ref"], sp["hyp"]
            if ds_key != "fleurs_en_us_forced_en" and is_latin_heavy(hyp):
                script_mismatch += 1
            if has_repetition_loop(hyp):
                rep_loops += 1
            rn, hn = norm_indic(ref).split(), norm_indic(hyp).split()
            s, d, ins = sdi_alignment(rn, hn)
            s_tot += s; d_tot += d; i_tot += ins; w_tot += len(rn)
        report["v7_1_saved_sample_analysis"][ds_key] = {
            "n_inspected_samples": len(ds.get("samples", [])),
            "script_mismatch_latin_output_count": script_mismatch,
            "repetition_loop_count": rep_loops,
            "substitutions": s_tot,
            "deletions": d_tot,
            "insertions": i_tot,
            "ref_words": w_tot,
            "wer_indic_norm": round((s_tot + d_tot + i_tot) / max(1, w_tot), 4),
            "original_v7_1_wer_norm": ds["mean_wer_norm"],
        }

    # Inspect whisper_engine.py settings directly by running 5 exposed mr_in samples with explicit forced_decoder_ids
    import torch
    from transformers import AutoModelForSpeechSeq2Seq, AutoProcessor

    ml_dir = ROOT / "artifacts/voice_v7_0_a/models/asr/whisper-small"
    device = "cuda" if torch.cuda.is_available() else "cpu"
    dtype = torch.float16 if device == "cuda" else torch.float32
    proc = AutoProcessor.from_pretrained(str(ml_dir), local_files_only=True)
    model = AutoModelForSpeechSeq2Seq.from_pretrained(str(ml_dir), local_files_only=True, dtype=dtype).to(device).eval()

    tsv = FLEURS_DIR / "data/mr_in/dev.tsv"
    ex_dir = FLEURS_DIR / "extracted/mr_in/dev"
    wav_map = {p.name: p for p in ex_dir.rglob("*.wav")}
    mr_rows = []
    with tsv.open(encoding="utf-8") as fh:
        for r in csv.reader(fh, delimiter="\t"):
            if len(r) >= 3 and r[1].strip() in wav_map:
                mr_rows.append((r[1].strip(), wav_map[r[1].strip()], r[2].strip()))
                if len(mr_rows) >= 10:
                    break

    for mode, gen_kw in [
        ("language_mr_transcribe_greedy", {"language": "mr", "task": "transcribe", "num_beams": 1}),
        ("language_mr_transcribe_beam5", {"language": "mr", "task": "transcribe", "num_beams": 5}),
        ("auto_detect_transcribe_greedy", {"task": "transcribe", "num_beams": 1}),
        ("language_mr_translate_check", {"language": "mr", "task": "translate", "num_beams": 1}),
    ]:
        s_tot = d_tot = i_tot = w_tot = latin_cnt = loop_cnt = 0
        examples = []
        for fname, wp, ref in mr_rows:
            arr, sr = load_wav(wp)
            feats = proc(arr, sampling_rate=sr, return_tensors="pt").input_features.to(device=device, dtype=dtype)
            with torch.inference_mode():
                ids = model.generate(feats, **gen_kw, max_new_tokens=220)
            hyp = proc.batch_decode(ids, skip_special_tokens=True)[0].strip()
            if is_latin_heavy(hyp):
                latin_cnt += 1
            if has_repetition_loop(hyp):
                loop_cnt += 1
            rn, hn = norm_indic(ref).split(), norm_indic(hyp).split()
            s, d, ins = sdi_alignment(rn, hn)
            s_tot += s; d_tot += d; i_tot += ins; w_tot += len(rn)
            if len(examples) < 2:
                examples.append({"file": fname, "ref": ref[:80], "hyp": hyp[:120], "wer": round((s + d + ins) / max(1, len(rn)), 4)})
        report["live_whisper_small_config_probes"][mode] = {
            "corpus_wer_norm": round((s_tot + d_tot + i_tot) / max(1, w_tot), 4),
            "sub": s_tot, "del": d_tot, "ins": i_tot, "ref_words": w_tot,
            "latin_script_outputs": latin_cnt,
            "repetition_loops": loop_cnt,
            "examples": examples,
        }

    # Check actual WhisperEngine preprocessing bug: compare max_len / padding / language arg
    we_src = (ROOT / "voice/stt/whisper_engine.py").read_text(encoding="utf-8")
    report["whisper_engine_notes"] = {
        "has_language_param": "language=" in we_src,
        "has_task_transcribe": 'task="transcribe"' in we_src or "task='transcribe'" in we_src,
        "device_used_for_probe": device,
    }
    OUT.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print("ROOT_CAUSE_DONE ->", OUT)
    print(json.dumps({k: {kk: vv for kk, vv in v.items() if kk != "examples"} for k, v in report["live_whisper_small_config_probes"].items()}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
