from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np
import soundfile as sf

ROOT = Path(r"S:\SympAkin")
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"

import psutil
import torch

from voice.audio.preprocessing import preprocess_audio
from voice.configs.settings import VOICE_ARTIFACTS_DIR, VOICE_MODELS_DIR
from voice.evaluation.medical_benchmark import build_medical_speech_benchmark_cases
from voice.evaluation.metrics import evaluate_asr_predictions
from voice.integration.pronunciation_suite import audit_pronunciation_normalization, MEDICAL_PRONUNCIATION_CASES
from voice.stt.vocabulary import SYMPTOM_BIAS_PROMPT
from voice.stt.whisper_engine import LocalWhisperEngine
from voice.tts.tts_engine import KokoroTtsEngine, PiperTtsEngine
from voice.vad.vad_engine import SileroOnnxVad, WebRtcVadDetector

EVAL_DIR = VOICE_ARTIFACTS_DIR / "evaluation"
SYNTH_DIR = EVAL_DIR / "synthetic_medical"
BENCH_DIR = VOICE_ARTIFACTS_DIR / "benchmarks"
SYNTH_DIR.mkdir(parents=True, exist_ok=True)
BENCH_DIR.mkdir(parents=True, exist_ok=True)


def load_audio_mono_16k(path: Path) -> np.ndarray:
    samples, sr = sf.read(str(path), dtype="float32", always_2d=True)
    mono = samples.mean(axis=1) if samples.shape[1] > 1 else samples[:, 0]
    prep = preprocess_audio(mono, int(sr), target_sample_rate=16000)
    return prep.samples_16k


def prepare_synthetic_medical_audio(cases: list[Any], piper_model: Path) -> tuple[Path, Path]:
    clean_meta = SYNTH_DIR / "clean_metadata.json"
    noisy_meta = SYNTH_DIR / "noisy_metadata.json"
    if clean_meta.exists() and noisy_meta.exists():
        c_rows = json.loads(clean_meta.read_text(encoding="utf-8"))
        n_rows = json.loads(noisy_meta.read_text(encoding="utf-8"))
        if len(c_rows) == len(cases) and len(n_rows) >= 40:
            return clean_meta, noisy_meta

    piper = PiperTtsEngine(piper_model)
    piper.warmup()
    rng = np.random.default_rng(42)
    clean_rows = []
    noisy_rows = []
    for i, c in enumerate(cases):
        wav_path = SYNTH_DIR / f"{c.case_id}.wav"
        res = piper.synthesize(c.utterance, speed=1.0)
        wav_path.write_bytes(res.wav_bytes)
        clean_rows.append({
            "id": c.case_id,
            "category": c.category,
            "critical_pair_group": c.critical_pair_group,
            "reference_text": c.utterance,
            "audio_path": str(wav_path.relative_to(ROOT)).replace("\\", "/"),
        })
        if i < 40:
            arr, sr = sf.read(str(wav_path), dtype="float32")
            sig_rms = float(np.sqrt(np.mean(arr**2) + 1e-12))
            noise_rms = sig_rms / (10.0 ** (15.0 / 20.0))  # 15 dB SNR ambient background noise
            noisy = np.clip(arr + rng.normal(0.0, noise_rms, size=arr.shape).astype(np.float32), -1.0, 1.0)
            n_path = SYNTH_DIR / f"{c.case_id}_noisy15db.wav"
            sf.write(str(n_path), noisy, sr, subtype="PCM_16")
            noisy_rows.append({
                "id": f"{c.case_id}_NOISY",
                "category": c.category,
                "critical_pair_group": c.critical_pair_group,
                "reference_text": c.utterance,
                "audio_path": str(n_path.relative_to(ROOT)).replace("\\", "/"),
            })
    clean_meta.write_text(json.dumps(clean_rows, indent=2), encoding="utf-8")
    noisy_meta.write_text(json.dumps(noisy_rows, indent=2), encoding="utf-8")
    return clean_meta, noisy_meta


def eval_vad(libri_rows: list[dict[str, Any]], cases_rows: list[dict[str, Any]]) -> dict[str, Any]:
    silero = SileroOnnxVad(VOICE_MODELS_DIR / "vad" / "silero_vad.onnx")
    webrtc = WebRtcVadDetector(aggressiveness=2)

    rng = np.random.default_rng(7)
    silence_clips = [np.zeros(32000, dtype=np.float32) for _ in range(10)]
    low_noise_clips = [rng.normal(0.0, 0.0005, size=32000).astype(np.float32) for _ in range(10)]
    speech_clips = [load_audio_mono_16k(ROOT / r["audio_path"]) for r in libri_rows[:20]]

    # Mid-sentence 350ms pause test (must keep continuous or single joined dialogue tolerance without false silence rejection)
    pause_test = np.concatenate([speech_clips[0][:16000], np.zeros(5600, dtype=np.float32), speech_clips[0][16000:]])

    out = {}
    for name, det in (("silero_vad_onnx", silero), ("webrtcvad", webrtc)):
        t0 = time.perf_counter()
        sp_ok = sum(1 for s in speech_clips if det.detect(s, 16000).has_speech)
        sil_rej = sum(1 for z in (silence_clips + low_noise_clips) if not det.detect(z, 16000).has_speech)
        pause_res = det.detect(pause_test, 16000)
        ms = round((time.perf_counter() - t0) * 1000.0, 2)
        out[name] = {
            "speech_recall": round(sp_ok / len(speech_clips), 4),
            "silence_rejection_rate": round(sil_rej / (len(silence_clips) + len(low_noise_clips)), 4),
            "pause_350ms_has_speech": pause_res.has_speech,
            "pause_350ms_segments": len(pause_res.segments),
            "batch_40_clips_ms": ms,
        }
    return out


def eval_tts() -> dict[str, Any]:
    results = {}
    kokoro_dir = VOICE_MODELS_DIR / "tts" / "kokoro_v1_0"
    piper_dir = VOICE_MODELS_DIR / "tts" / "piper"

    short_txt = "Are you currently experiencing fever or chills?"
    med_txt = "Based on your confirmed observations, does your cough produce colored sputum or worsen at night?"

    # Kokoro benchmark across candidate doctor voices
    t0 = time.perf_counter()
    k_eng = KokoroTtsEngine(kokoro_dir / "kokoro-v1.0.onnx", kokoro_dir / "voices-v1.0.bin", default_voice="am_michael")
    k_load_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    k_warm_ms = k_eng.warmup()
    for v in ("am_michael", "bm_george", "af_heart"):
        s_res = k_eng.synthesize(short_txt, voice_id=v)
        m_res = k_eng.synthesize(med_txt, voice_id=v)
        results[f"kokoro_{v}"] = {
            "engine": "kokoro_v1_0_onnx",
            "voice": v,
            "license": "apache-2.0",
            "load_ms": k_load_ms,
            "warmup_ms": k_warm_ms,
            "short_ttfa_ms": s_res.time_to_first_audio_ms,
            "short_latency_ms": s_res.latency_ms,
            "short_duration_s": s_res.duration_seconds,
            "med_ttfa_ms": m_res.time_to_first_audio_ms,
            "med_latency_ms": m_res.latency_ms,
            "med_duration_s": m_res.duration_seconds,
            "sample_rate": m_res.sample_rate,
        }

    # Piper benchmark across candidate voices
    for pv in ("en_US-ryan-medium.onnx", "en_GB-alan-medium.onnx"):
        t1 = time.perf_counter()
        p_eng = PiperTtsEngine(piper_dir / pv)
        p_load_ms = round((time.perf_counter() - t1) * 1000.0, 2)
        p_warm_ms = p_eng.warmup()
        s_res = p_eng.synthesize(short_txt)
        m_res = p_eng.synthesize(med_txt)
        results[f"piper_{pv}"] = {
            "engine": "piper_onnx",
            "voice": pv,
            "license": "mit",
            "load_ms": p_load_ms,
            "warmup_ms": p_warm_ms,
            "short_ttfa_ms": s_res.time_to_first_audio_ms,
            "short_latency_ms": s_res.latency_ms,
            "short_duration_s": s_res.duration_seconds,
            "med_ttfa_ms": m_res.time_to_first_audio_ms,
            "med_latency_ms": m_res.latency_ms,
            "med_duration_s": m_res.duration_seconds,
            "sample_rate": m_res.sample_rate,
        }

    # Synthesize & save pronunciation check audio via Kokoro am_michael for downstream verification
    pron_rows = audit_pronunciation_normalization()
    pron_wav_dir = BENCH_DIR / "pronunciation_samples"
    pron_wav_dir.mkdir(exist_ok=True)
    for row in pron_rows:
        res = k_eng.synthesize(row["original"], voice_id="am_michael")
        p = pron_wav_dir / f"{row['id']}.wav"
        p.write_bytes(res.wav_bytes)
        row["audio_duration_s"] = res.duration_seconds
        row["tts_latency_ms"] = res.latency_ms
        row["wav_file"] = str(p.relative_to(ROOT)).replace("\\", "/")

    return {"engines": results, "pronunciation_checks": pron_rows}


def run_asr_eval_on_dataset(engine: LocalWhisperEngine, rows: list[dict[str, Any]], use_prompt: bool) -> list[dict[str, Any]]:
    preds = []
    prompt = SYMPTOM_BIAS_PROMPT if use_prompt else None
    for row in rows:
        arr = load_audio_mono_16k(ROOT / row["audio_path"])
        try:
            r = engine.transcribe_array(arr, sample_rate=16000, language="en", bias_prompt=prompt)
            preds.append({
                "id": row["id"],
                "category": row.get("category", "general"),
                "critical_pair_group": row.get("critical_pair_group"),
                "reference": row["reference_text"],
                "hypothesis": r.text,
                "latency_ms": r.latency_ms,
                "real_time_factor": r.real_time_factor,
                "confidence_signal": r.confidence_signal,
                "failed": False,
            })
        except Exception as exc:
            preds.append({
                "id": row["id"],
                "reference": row["reference_text"],
                "hypothesis": "",
                "latency_ms": 0.0,
                "real_time_factor": 0.0,
                "failed": True,
                "error": str(exc),
            })
    return preds


def main() -> None:
    cases = build_medical_speech_benchmark_cases()
    clean_meta, noisy_meta = prepare_synthetic_medical_audio(
        cases,
        VOICE_MODELS_DIR / "tts" / "piper" / "en_US-lessac-medium.onnx",
    )
    libri_rows = json.loads((EVAL_DIR / "authentic" / "librispeech_test_clean" / "metadata.json").read_text(encoding="utf-8"))
    indic_rows = json.loads((EVAL_DIR / "authentic" / "indian_english_indictts" / "metadata.json").read_text(encoding="utf-8"))
    med_clean_rows = json.loads(clean_meta.read_text(encoding="utf-8"))
    med_noisy_rows = json.loads(noisy_meta.read_text(encoding="utf-8"))

    print(f"Datasets ready: LibriSpeech={len(libri_rows)}, IndicTTS_EN={len(indic_rows)}, MedClean={len(med_clean_rows)}, MedNoisy={len(med_noisy_rows)}")

    vad_bench = eval_vad(libri_rows, med_clean_rows)
    tts_bench = eval_tts()

    asr_models = [
        ("whisper-tiny.en", "cuda"),
        ("whisper-base.en", "cuda"),
        ("whisper-small.en", "cuda"),
        ("distil-small.en", "cuda"),
        ("whisper-small", "cuda"),
        ("whisper-small.en", "cpu"),  # CPU comparison for chosen compact candidate
    ]

    asr_summary: dict[str, Any] = {}
    detailed_med_records: dict[str, Any] = {}

    for m_name, dev in asr_models:
        key = f"{m_name}_{dev}"
        partial_path = BENCH_DIR / f"partial_{key}.json"
        if partial_path.exists() and not (m_name == "whisper-small.en" and dev == "cuda"):
            asr_summary[key] = json.loads(partial_path.read_text(encoding="utf-8"))
            print(f"ASR BENCH CACHED: {key}")
            continue

        if dev == "cuda" and torch.cuda.is_available():
            torch.cuda.empty_cache()
            torch.cuda.reset_peak_memory_stats()
        t0 = time.perf_counter()
        eng = LocalWhisperEngine(VOICE_MODELS_DIR / "asr" / m_name, device=dev, model_label=m_name)
        cold_load_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        warmup_ms = eng.warmup()
        rss_mb = round(psutil.Process().memory_info().rss / 1048576.0, 2)
        vram_mb = round(torch.cuda.max_memory_allocated() / 1048576.0, 2) if dev == "cuda" and torch.cuda.is_available() else 0.0

        # Evaluate authentic general (LibriSpeech 50), authentic Indian English (IndicTTS 25), and medical clean/noisy
        libri_sub = libri_rows if dev == "cuda" else libri_rows[:8]
        indic_sub = indic_rows if dev == "cuda" else indic_rows[:8]
        med_subset = med_clean_rows if dev == "cuda" else med_clean_rows[:8]

        p_libri = run_asr_eval_on_dataset(eng, libri_sub, use_prompt=False)
        p_indic = run_asr_eval_on_dataset(eng, indic_sub, use_prompt=False)
        p_med_noprompt = run_asr_eval_on_dataset(eng, med_subset, use_prompt=False)
        p_med_prompt = run_asr_eval_on_dataset(eng, med_subset, use_prompt=True) if m_name == "whisper-small.en" and dev == "cuda" else None
        p_noisy = run_asr_eval_on_dataset(eng, med_noisy_rows, use_prompt=False) if dev == "cuda" else None

        asr_summary[key] = {
            "model": m_name,
            "device": dev,
            "cold_load_ms": cold_load_ms,
            "warmup_ms": warmup_ms,
            "process_rss_mb": rss_mb,
            "cuda_peak_alloc_mb": vram_mb,
            "authentic_librispeech": evaluate_asr_predictions(p_libri),
            "authentic_indian_english": evaluate_asr_predictions(p_indic),
            "synthetic_medical_clean": evaluate_asr_predictions(p_med_noprompt),
            **({"synthetic_medical_prompted": evaluate_asr_predictions(p_med_prompt)} if p_med_prompt else {}),
            **({"synthetic_medical_noisy_15db": evaluate_asr_predictions(p_noisy)} if p_noisy else {}),
        }
        partial_path.write_text(json.dumps(asr_summary[key], indent=2), encoding="utf-8")
        if m_name == "whisper-small.en" and dev == "cuda":
            detailed_med_records["whisper_small_en_cuda_clean"] = p_med_noprompt
            detailed_med_records["whisper_small_en_cuda_prompted"] = p_med_prompt
            detailed_med_records["whisper_small_en_cuda_noisy"] = p_noisy
            detailed_med_records["whisper_small_en_cuda_librispeech"] = p_libri
            detailed_med_records["whisper_small_en_cuda_indic"] = p_indic

        del eng
        if dev == "cuda" and torch.cuda.is_available():
            torch.cuda.empty_cache()
        print(f"ASR BENCH DONE: {key} | LibriWER={asr_summary[key]['authentic_librispeech']['wer']} | IndicWER={asr_summary[key]['authentic_indian_english']['wer']} | MedWER={asr_summary[key]['synthetic_medical_clean']['wer']} | p50={asr_summary[key]['synthetic_medical_clean']['latency_p50_ms']}ms")

    (BENCH_DIR / "speech_benchmark_results.json").write_text(
        json.dumps({"vad": vad_bench, "tts": tts_bench, "asr": asr_summary}, indent=2),
        encoding="utf-8",
    )
    (BENCH_DIR / "asr_detailed_predictions.json").write_text(
        json.dumps(detailed_med_records, indent=2),
        encoding="utf-8",
    )
    print("SAVED BENCHMARK RESULTS:", BENCH_DIR / "speech_benchmark_results.json")


if __name__ == "__main__":
    main()
