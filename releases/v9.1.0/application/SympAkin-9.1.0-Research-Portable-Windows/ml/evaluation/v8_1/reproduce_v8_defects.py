"""Phase 1 (V8.1): Reproduce V8_DEF_14 (Marathi Bol TTS latency/contention) & V8_DEF_15 (ASR config mismatch)
BEFORE making any code changes.
"""
from __future__ import annotations

import json
import sys
import threading
import time
from pathlib import Path
from typing import Any

import numpy as np

ROOT = Path(r"S:\SympAkin")
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from voice.configs.settings import load_voice_settings
from voice.multilingual.tts.marathi_kokoro import MarathiBolTtsEngine

OUT = ROOT / "artifacts" / "system_v8_1" / "evaluation" / "v8_1_defect_reproduction.json"
BOL_DIR = ROOT / "artifacts" / "multilingual_v7_1" / "models" / "tts" / "bol_tts_marathi_onnx"
PHRASE = "तातडीची सुरक्षा सूचना: कृपया त्वरित आपत्कालीन वैद्यकीय मदत घ्या."


def _cpu_burn(stop_ev: threading.Event) -> None:
    x = 1.0001
    while not stop_ev.is_set():
        for _ in range(50000):
            x = (x * 1.000001) % 997.0


def bench_bol(use_q8: bool, intra_threads: int, contend: bool) -> dict[str, Any]:
    stop_ev = threading.Event()
    burners: list[threading.Thread] = []
    if contend:
        for _ in range(4):
            t = threading.Thread(target=_cpu_burn, args=(stop_ev,), daemon=True)
            t.start()
            burners.append(t)
        time.sleep(0.1)
    try:
        t0 = time.perf_counter()
        eng = MarathiBolTtsEngine(BOL_DIR, use_quantized=use_q8, default_voice="mm_vivek", intra_threads=intra_threads)
        load_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        warm_ms = eng.warmup()
        t1 = time.perf_counter()
        res1 = eng.synthesize(PHRASE, voice_id="mm_vivek")
        call1_ms = round((time.perf_counter() - t1) * 1000.0, 2)
        t2 = time.perf_counter()
        res2 = eng.synthesize(PHRASE, voice_id="mm_vivek")
        call2_ms = round((time.perf_counter() - t2) * 1000.0, 2)
        return {
            "use_quantized": use_q8,
            "intra_threads": intra_threads,
            "cpu_contention": contend,
            "load_ms": load_ms,
            "warmup_ms": warm_ms,
            "cold_first_request_total_ms": round(load_ms + warm_ms + call1_ms, 2),
            "warm_call1_ms": call1_ms,
            "warm_call2_ms": call2_ms,
            "audio_duration_sec": res2.duration_seconds,
            "rtf_warm": round((call2_ms / 1000.0) / max(0.05, res2.duration_seconds), 4),
        }
    finally:
        stop_ev.set()
        for t in burners:
            t.join(timeout=1.0)


def main() -> int:
    vs = load_voice_settings()
    asr_eval = json.loads((ROOT / "artifacts/system_v8_0/evaluation/asr_independent_evaluation.json").read_text(encoding="utf-8"))
    v8_def_15 = {
        "defect_id": "V8_DEF_15",
        "configured_asr_model_dir": str(vs.asr_model_dir),
        "configured_asr_label": vs.asr_model_dir.name,
        "qualified_v8_0_en_model": asr_eval["qualification_by_language"]["en"]["model"],
        "qualified_v8_0_en_dir": str(ROOT / "artifacts/system_v8_0/models/asr/whisper-large-v3-turbo"),
        "reproduced_mismatch": vs.asr_model_dir.name != "whisper-large-v3-turbo",
        "root_cause": "voice/configs/settings.py hardcodes VOICE_MODELS_DIR / 'asr' / 'whisper-small.en', while /api/v1/language/capabilities reads asr_independent_evaluation.json.",
    }
    print("V8_DEF_15:", json.dumps(v8_def_15, indent=2), flush=True)

    # Reproduce V8_DEF_14 across configurations
    runs = []
    for args in [
        (False, 8, False),
        (False, 8, True),
        (False, 4, True),
        (True, 8, True),
        (True, 4, True),
        (True, 2, True),
        (True, 4, False),
    ]:
        r = bench_bol(*args)
        runs.append(r)
        print("BOL:", r, flush=True)

    out = {
        "reproduced_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "v8_def_15": v8_def_15,
        "v8_def_14_benchmarks": runs,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print("SAVED ->", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
