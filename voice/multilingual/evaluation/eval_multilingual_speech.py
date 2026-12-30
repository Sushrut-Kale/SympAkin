"""Evaluate authentic FLEURS speech (EN, HI, MR) + existing IndicTTS EN + Hindi/Marathi TTS + Streaming latency."""
from __future__ import annotations

import csv
import json
import os
import re
import sys
import time
import wave
from pathlib import Path
from typing import Any

import numpy as np

os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"

ROOT = Path(r"S:\SympAkin")
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

BASE = ROOT / "artifacts" / "multilingual_v7_1"
EVAL_DIR = BASE / "evaluation"
BENCH_DIR = BASE / "benchmarks"
EVAL_DIR.mkdir(parents=True, exist_ok=True)
BENCH_DIR.mkdir(parents=True, exist_ok=True)


def _norm_text(s: str) -> str:
    s = (s or "").lower()
    s = re.sub(r"[.,!?;:\"'।॥()\[\]-]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def _edit_dist(a: list[str], b: list[str]) -> int:
    if not a:
        return len(b)
    if not b:
        return len(a)
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i] + [0] * len(b)
        for j, cb in enumerate(b, 1):
            cur[j] = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (0 if ca == cb else 1))
        prev = cur
    return prev[-1]


def _wer_cer(ref: str, hyp: str) -> tuple[float, float, float, float]:
    rw, hw = ref.split(), hyp.split()
    wer_raw = _edit_dist(rw, hw) / max(1, len(rw))
    cer_raw = _edit_dist(list(ref), list(hyp)) / max(1, len(ref))
    rn, hn = _norm_text(ref), _norm_text(hyp)
    rnw, hnw = rn.split(), hn.split()
    wer_n = _edit_dist(rnw, hnw) / max(1, len(rnw))
    cer_n = _edit_dist(list(rn), list(hn)) / max(1, len(rn))
    return wer_raw, cer_raw, wer_n, cer_n


def _load_wav(path: Path) -> tuple[np.ndarray, int]:
    """Decode any WAV (incl. IEEE float32 format=3 used by google/fleurs) via signed PyAV."""
    import av

    container = av.open(str(path))
    chunks: list[np.ndarray] = []
    sr = 16000
    resampler = av.AudioResampler(format="flt", layout="mono", rate=16000)
    try:
        for frame in container.decode(audio=0):
            for out_f in resampler.resample(frame):
                chunks.append(out_f.to_ndarray().reshape(-1).astype(np.float32))
    finally:
        container.close()
    arr = np.concatenate(chunks, axis=0) if chunks else np.zeros(0, dtype=np.float32)
    return arr, sr


def _load_fleurs_samples(lang: str, limit: int = 12) -> list[dict[str, Any]]:
    f_root = BASE / "datasets" / "fleurs"
    tsv = f_root / "data" / lang / "dev.tsv"
    ex_dir = f_root / "extracted" / lang / "dev"
    if not tsv.is_file() or not ex_dir.is_dir():
        return []
    wav_map = {p.name: p for p in ex_dir.rglob("*.wav")}
    rows: list[dict[str, Any]] = []
    with tsv.open("r", encoding="utf-8", errors="replace") as fh:
        reader = csv.reader(fh, delimiter="\t")
        for r in reader:
            if len(r) < 3:
                continue
            fname = r[1].strip()
            text = r[2].strip()
            wp = wav_map.get(fname)
            if wp and text:
                rows.append({"file": fname, "path": wp, "reference": text, "gender": r[5] if len(r) > 5 else "unknown"})
                if len(rows) >= limit:
                    break
    return rows


def eval_asr() -> dict[str, Any]:
    from voice.stt.whisper_engine import LocalWhisperEngine

    out: dict[str, Any] = {"device_mode": "auto", "datasets": {}}
    en_dir = ROOT / "artifacts" / "voice_v7_0_a" / "models" / "asr" / "whisper-small.en"
    ml_dir = ROOT / "artifacts" / "voice_v7_0_a" / "models" / "asr" / "whisper-small"
    eng_ml = LocalWhisperEngine(ml_dir, model_label="whisper-small-multilingual")
    out["device_mode"] = eng_ml.device_str

    for lang_cfg, iso in (("en_us", "en"), ("hi_in", "hi"), ("mr_in", "mr")):
        samples = _load_fleurs_samples(lang_cfg, limit=10)
        if not samples:
            out["datasets"][lang_cfg] = {"available": False}
            continue
        wr_l, cr_l, wn_l, cn_l, lats, rtfs = [], [], [], [], [], []
        items = []
        for s in samples:
            arr, sr = _load_wav(s["path"])
            dur = len(arr) / sr
            res = eng_ml.transcribe_array(arr, sample_rate=sr, language=iso, bias_prompt=None)
            wr, cr, wn, cn = _wer_cer(s["reference"], res.text)
            wr_l.append(wr); cr_l.append(cr); wn_l.append(wn); cn_l.append(cn)
            lats.append(res.latency_ms); rtfs.append(res.real_time_factor)
            items.append({"file": s["file"], "ref": s["reference"], "hyp": res.text, "wer_norm": round(wn, 4), "cer_norm": round(cn, 4), "latency_ms": res.latency_ms})
        out["datasets"][f"fleurs_{lang_cfg}_forced_{iso}"] = {
            "source": "google/fleurs (CC-BY-4.0, authentic human read speech)",
            "model": "openai/whisper-small (multilingual, Apache-2.0)",
            "n_samples": len(samples),
            "mean_wer_raw": round(float(np.mean(wr_l)), 4),
            "mean_cer_raw": round(float(np.mean(cr_l)), 4),
            "mean_wer_norm": round(float(np.mean(wn_l)), 4),
            "mean_cer_norm": round(float(np.mean(cn_l)), 4),
            "p50_latency_ms": round(float(np.percentile(lats, 50)), 2),
            "p95_latency_ms": round(float(np.percentile(lats, 95)), 2),
            "mean_rtf": round(float(np.mean(rtfs)), 4),
            "samples": items[:5],
        }

    # Compare whisper-small.en regression on FLEURS en_us
    en_samples = _load_fleurs_samples("en_us", limit=10)
    if en_samples and en_dir.is_dir():
        eng_en = LocalWhisperEngine(en_dir, model_label="whisper-small.en")
        wn_l, cn_l, lats = [], [], []
        for s in en_samples:
            arr, sr = _load_wav(s["path"])
            res = eng_en.transcribe_array(arr, sample_rate=sr, language="en", bias_prompt=None)
            _, _, wn, cn = _wer_cer(s["reference"], res.text)
            wn_l.append(wn); cn_l.append(cn); lats.append(res.latency_ms)
        out["datasets"]["fleurs_en_us_whisper_small_en"] = {
            "source": "google/fleurs (CC-BY-4.0)",
            "model": "openai/whisper-small.en (Apache-2.0)",
            "n_samples": len(en_samples),
            "mean_wer_norm": round(float(np.mean(wn_l)), 4),
            "mean_cer_norm": round(float(np.mean(cn_l)), 4),
            "p50_latency_ms": round(float(np.percentile(lats, 50)), 2),
        }

    # Existing authentic Indian-accented English (IndicTTS)
    ind_meta = ROOT / "artifacts" / "voice_v7_0_a" / "evaluation" / "authentic" / "indian_english_indictts" / "metadata.json"
    if ind_meta.is_file():
        meta = json.loads(ind_meta.read_text(encoding="utf-8"))
        rows = meta if isinstance(meta, list) else meta.get("items", meta.get("samples", []))
        wn_l, lats = [], []
        for r in rows[:10]:
            ap = Path(r.get("audio_path") or r.get("path", ""))
            if not ap.is_absolute():
                ap = ind_meta.parent / ap
            if not ap.is_file():
                continue
            arr, sr = _load_wav(ap)
            ref = r.get("reference_text") or r.get("text", "")
            res = eng_ml.transcribe_array(arr, sample_rate=sr, language="en", bias_prompt=None)
            _, _, wn, _ = _wer_cer(ref, res.text)
            wn_l.append(wn); lats.append(res.latency_ms)
        if wn_l:
            out["datasets"]["indian_english_indictts_whisper_small"] = {
                "source": "IITM IndicTTS Indian English (preserved from V7.0-A)",
                "model": "openai/whisper-small (multilingual)",
                "n_samples": len(wn_l),
                "mean_wer_norm": round(float(np.mean(wn_l)), 4),
                "p50_latency_ms": round(float(np.percentile(lats, 50)), 2),
            }
    return out


def eval_tts_and_streaming() -> dict[str, Any]:
    from voice.multilingual.pronunciation.indic_pronunciation import segment_multilingual_clauses
    from voice.multilingual.tts.hindi_piper_or_kokoro import synthesize_hindi_with_kokoro
    from voice.multilingual.tts.marathi_kokoro import MarathiBolTtsEngine
    from voice.tts.tts_engine import KokoroTtsEngine, PiperTtsEngine

    res: dict[str, Any] = {}
    k_eng = KokoroTtsEngine(
        ROOT / "artifacts" / "voice_v7_0_a" / "models" / "tts" / "kokoro_v1_0" / "kokoro-v1.0.onnx",
        ROOT / "artifacts" / "voice_v7_0_a" / "models" / "tts" / "kokoro_v1_0" / "voices-v1.0.bin",
    )
    k_eng.warmup()

    # 1. Streaming chunk-0 First Playable Audio Latency vs monolithic multi-sentence EN
    en_multi = "Thank you for sharing those details. I have noted that you have fever and cough. Do you also have shortness of breath or chest discomfort?"
    t0 = time.perf_counter()
    full_en = k_eng.synthesize(en_multi, voice_id="am_michael")
    mono_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    clauses = segment_multilingual_clauses(en_multi)
    t0 = time.perf_counter()
    chunk0 = k_eng.synthesize(clauses[0], voice_id="am_michael")
    stream_ttfa_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    res["en_streaming_comparison"] = {
        "monolithic_full_ms": mono_ms,
        "monolithic_audio_sec": full_en.duration_seconds,
        "streaming_chunk0_ttfa_ms": stream_ttfa_ms,
        "chunk0_audio_sec": chunk0.duration_seconds,
        "clause_count": len(clauses),
        "ttfa_speedup_x": round(mono_ms / max(1.0, stream_ttfa_ms), 2),
        "threads": 8,
    }

    # 2. Hindi Kokoro (Apache-2.0) across clinical phrases
    hi_phrases = [
        "नमस्ते। कृपया अपने लक्षण अपनी भाषा में बताइए।",
        "क्या आपको बुखार, खांसी या सांस लेने में तकलीफ है?",
        "मैंने इसे अज्ञात दर्ज किया है, अनुपस्थित नहीं।",
        "अत्यावश्यक सुरक्षा सूचना: कृपया तुरंत आपातकालीन चिकित्सा सहायता लें।",
    ]
    hi_lats, hi_rtfs, hi_vis = [], [], set()
    for hp in hi_phrases:
        r = synthesize_hindi_with_kokoro(k_eng, hp, voice_id="hm_omega")
        hi_lats.append(r.latency_ms)
        hi_rtfs.append(r.latency_ms / 1000.0 / max(0.05, r.duration_seconds))
        for v in (r.speech_timeline or {}).get("visemes", []):
            hi_vis.add(v["viseme_id"])
    res["hindi_kokoro_hm_omega"] = {
        "license": "Apache-2.0",
        "alignment_status": "MODEL_DERIVED_DURATION",
        "utterances": len(hi_phrases),
        "p50_latency_ms": round(float(np.percentile(hi_lats, 50)), 2),
        "mean_rtf": round(float(np.mean(hi_rtfs)), 4),
        "distinct_visemes_covered": len(hi_vis),
        "visemes": sorted(hi_vis),
    }

    # 3. Marathi + Minglish Bol TTS (Apache-2.0) FP32 vs Q8
    bol_dir = BASE / "models" / "tts" / "bol_tts_marathi_onnx"
    if (bol_dir / "onnx" / "model.onnx").is_file():
        mr_phrases = [
            "नमस्कार. कृपया तुमची लक्षणे तुमच्या भाषेत सांगा.",
            "तुम्हाला ताप, खोकला किंवा धाप लागतेय का?",
            "मला chest pain आणि थोडा खोकला आहे.",
            "तातडीची सुरक्षा सूचना: कृपया त्वरित आपत्कालीन वैद्यकीय मदत घ्या.",
        ]
        for label, use_q8 in (("marathi_bol_fp32", False), ("marathi_bol_q8", True)):
            try:
                m_eng = MarathiBolTtsEngine(bol_dir, use_quantized=use_q8, default_voice="mm_vivek", intra_threads=8)
                m_eng.warmup()
                mlats, mrtfs, mvis = [], [], set()
                for mp in mr_phrases:
                    r = m_eng.synthesize(mp, voice_id="mm_vivek")
                    mlats.append(r.latency_ms)
                    mrtfs.append(r.latency_ms / 1000.0 / max(0.05, r.duration_seconds))
                    for v in (r.speech_timeline or {}).get("visemes", []):
                        mvis.add(v["viseme_id"])
                res[label] = {
                    "license": "Apache-2.0 (bol-tts-marathi-onnx; Rasa/IndicVoices-R/IndicTTS_Marathi)",
                    "alignment_status": "MODEL_DERIVED_DURATION",
                    "quantized_q8": use_q8,
                    "utterances": len(mr_phrases),
                    "p50_latency_ms": round(float(np.percentile(mlats, 50)), 2),
                    "mean_rtf": round(float(np.mean(mrtfs)), 4),
                    "distinct_visemes_covered": len(mvis),
                    "visemes": sorted(mvis),
                }
            except Exception as exc:
                res[label] = {"error": f"{type(exc).__name__}: {exc}"}

    # 4. Piper Indic backups (hi_IN-rohan-medium, mr_IN-google-medium)
    piper_dir = BASE / "models" / "tts" / "piper_indic"
    for lbl, rel, sample_t, lic in [
        ("piper_hi_rohan", "hi/hi_IN/rohan/medium/hi_IN-rohan-medium.onnx", "नमस्ते, कृपया अपने लक्षण बताइए।", "IITM IndicTTS license"),
        ("piper_mr_google", "mr/mr_IN/google/medium/mr_IN-google-medium.onnx", "नमस्कार, कृपया तुमची लक्षणे सांगा.", "CC-BY-SA-4.0 (OpenSLR 64)"),
    ]:
        p = piper_dir / rel
        if p.is_file():
            try:
                pe = PiperTtsEngine(p)
                r = pe.synthesize(sample_t)
                res[lbl] = {"license": lic, "latency_ms": r.latency_ms, "audio_sec": r.duration_seconds, "rtf": round(r.latency_ms / 1000.0 / max(0.05, r.duration_seconds), 4)}
            except Exception as exc:
                res[lbl] = {"error": f"{type(exc).__name__}: {exc}"}
    return res


def main() -> int:
    t0 = time.perf_counter()
    asr = eval_asr()
    tts = eval_tts_and_streaming()
    out = {"elapsed_sec": round(time.perf_counter() - t0, 2), "asr": asr, "tts_and_streaming": tts}
    out_p = EVAL_DIR / "multilingual_speech_eval.json"
    out_p.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print("SPEECH_EVAL_DONE ->", out_p, f"({out['elapsed_sec']}s)")
    print(json.dumps({k: {kk: vv for kk, vv in v.items() if kk != "samples"} for k, v in asr["datasets"].items()}, indent=2, ensure_ascii=False))
    print(json.dumps(tts, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
