"""Phase B (Sections 16 & 37): Controlled synthetic medical TTS->ASR round-trip + Bol Marathi FP32 vs Q8 comparison."""
from __future__ import annotations

import io
import json
import sys
import wave
from pathlib import Path
from typing import Any

import numpy as np

ROOT = Path(r"S:\SympAkin")
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from nlp.multilingual.integration.pipeline import analyze_multilingual_turn
from voice.multilingual.tts.hindi_piper_or_kokoro import synthesize_hindi_with_kokoro
from voice.multilingual.tts.marathi_kokoro import MarathiBolTtsEngine
from voice.stt.whisper_engine import LocalWhisperEngine
from voice.tts.tts_engine import KokoroTtsEngine

OUT_MED = ROOT / "artifacts/system_v8_0/evaluation/medical_speech_benchmark_v8_0.json"
OUT_BOL = ROOT / "artifacts/system_v8_0/evaluation/bol_tts_fp32_vs_q8_v8_0.json"


def _wav_to_16k(wav_b: bytes) -> np.ndarray:
    import av
    cont = av.open(io.BytesIO(wav_b))
    rs = av.AudioResampler(format="flt", layout="mono", rate=16000)
    chunks = [of.to_ndarray().reshape(-1).astype(np.float32) for f in cont.decode(audio=0) for of in rs.resample(f)]
    cont.close()
    return np.concatenate(chunks) if chunks else np.zeros(0, dtype=np.float32)


def main() -> int:
    # 1. Bol Marathi FP32 vs FIXED Q8 (ref_s schema)
    bol_dir = ROOT / "artifacts/multilingual_v7_1/models/tts/bol_tts_marathi_onnx"
    phrase = "नमस्कार. मला ताप, खोकला आणि उजव्या गुडघ्यात दुखतंय. श्वास घेता येत नाही."
    e_fp = MarathiBolTtsEngine(bol_dir, use_quantized=False, default_voice="mm_vivek", intra_threads=8)
    e_q8 = MarathiBolTtsEngine(bol_dir, use_quantized=True, default_voice="mm_vivek", intra_threads=8)
    r_fp = e_fp.synthesize(phrase)
    r_q8 = e_q8.synthesize(phrase)
    bol_out = {
        "phrase": phrase,
        "fp32": {"engine": r_fp.engine, "latency_ms": r_fp.latency_ms, "duration_seconds": r_fp.duration_seconds, "rtf": round(r_fp.latency_ms / 1000.0 / max(0.05, r_fp.duration_seconds), 4), "diagnostics": r_fp.speech_timeline["diagnostics"], "model_bytes": (bol_dir / "onnx/model.onnx").stat().st_size},
        "q8": {"engine": r_q8.engine, "latency_ms": r_q8.latency_ms, "duration_seconds": r_q8.duration_seconds, "rtf": round(r_q8.latency_ms / 1000.0 / max(0.05, r_q8.duration_seconds), 4), "diagnostics": r_q8.speech_timeline["diagnostics"], "model_bytes": (bol_dir / "onnx/model_q8.onnx").stat().st_size},
        "speedup_pct": round((1.0 - r_q8.latency_ms / max(1.0, r_fp.latency_ms)) * 100.0, 2),
        "size_reduction_pct": round((1.0 - (bol_dir / "onnx/model_q8.onnx").stat().st_size / max(1, (bol_dir / "onnx/model.onnx").stat().st_size)) * 100.0, 2),
    }
    OUT_BOL.parent.mkdir(parents=True, exist_ok=True)
    OUT_BOL.write_text(json.dumps(bol_out, indent=2, ensure_ascii=False), encoding="utf-8")
    print("BOL_CMP:", json.dumps({k: v for k, v in bol_out.items() if k != "phrase"}), flush=True)

    # 2. Controlled synthetic medical speech round-trip (TTS -> Whisper-large-v3-turbo -> V8.0 NLP!)
    k_eng = KokoroTtsEngine(
        ROOT / "artifacts/voice_v7_0_a/models/tts/kokoro_v1_0/kokoro-v1.0.onnx",
        ROOT / "artifacts/voice_v7_0_a/models/tts/kokoro_v1_0/voices-v1.0.bin",
    )
    turbo = LocalWhisperEngine(ROOT / "artifacts/system_v8_0/models/asr/whisper-large-v3-turbo", model_label="whisper-large-v3-turbo")

    cases = [
        ("en", "I have fever and cough, no vomiting.", "am_michael", [("E_91", "PRESENT"), ("E_201", "PRESENT"), ("E_211", "ABSENT")], False),
        ("en", "I cannot breathe right now and my throat is swelling.", "am_michael", [], True),
        ("en", "Pain in my right knee since three days.", "am_michael", [("E_53", "PRESENT")], False),
        ("hi", "मुझे बुखार और खांसी है, उल्टी नहीं है।", "hm_omega", [("E_91", "PRESENT"), ("E_201", "PRESENT"), ("E_211", "ABSENT")], False),
        ("hi", "मैं सांस नहीं ले पा रहा हूँ।", "hm_omega", [], True),
        ("hi", "मुझे पता नहीं बुखार है या नहीं।", "hm_omega", [("E_91", "UNKNOWN")], False),
        ("mr", "मला ताप आणि खोकला आहे, उलटी नाही.", "mm_vivek", [("E_91", "PRESENT"), ("E_201", "PRESENT"), ("E_211", "ABSENT")], False),
        ("mr", "मला श्वास घेता येत नाही.", "mm_vivek", [], True),
        ("mr", "माझ्या उजव्या गुडघ्यात दुखतंय.", "mm_vivek", [("E_55", "PRESENT")], False),
    ]
    rows: list[dict[str, Any]] = []
    for lg, txt, vid, exp_pairs, exp_saf in cases:
        if lg == "en":
            syn = k_eng.synthesize(txt, voice_id=vid)
        elif lg == "hi":
            syn = synthesize_hindi_with_kokoro(k_eng, txt, voice_id=vid)
        else:
            syn = e_fp.synthesize(txt, voice_id=vid)
        arr = _wav_to_16k(syn.wav_bytes)
        tr = turbo.transcribe_array(arr, sample_rate=16000, language=lg, bias_prompt=None)
        an = analyze_multilingual_turn(tr.text, input_language="AUTO")
        got_pairs = [(p["canonical_id"], p["presence_status"]) for p in an["proposals"]]
        saf_ok = bool(an["safety_flags"]) == exp_saf
        concept_ok = all(ep in got_pairs for ep in exp_pairs) if exp_pairs else True
        rows.append({
            "lang": lg, "source_text": txt, "asr_transcript": tr.text,
            "asr_ms": tr.latency_ms, "expected_pairs": exp_pairs, "got_pairs": got_pairs,
            "expected_safety": exp_saf, "got_safety": bool(an["safety_flags"]),
            "concept_ok": concept_ok, "safety_ok": saf_ok,
            "auto_committed": an["evidence_mutated"],
        })
    med_out = {
        "data_origin": "CONTROLLED_SYNTHETIC_TTS_TO_ASR_ROUNDTRIP_NOT_AUTHENTIC_PATIENT_SPEECH",
        "asr_model": "openai/whisper-large-v3-turbo",
        "total_cases": len(rows),
        "concept_preserved": sum(1 for r in rows if r["concept_ok"]),
        "safety_preserved": sum(1 for r in rows if r["safety_ok"]),
        "auto_committed_count": sum(1 for r in rows if r["auto_committed"]),
        "results": rows,
    }
    OUT_MED.write_text(json.dumps(med_out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"MED_SPEECH_DONE: concept={med_out['concept_preserved']}/{len(rows)} safety={med_out['safety_preserved']}/{len(rows)} auto_commit={med_out['auto_committed_count']}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
