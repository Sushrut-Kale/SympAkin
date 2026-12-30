"""Evaluate downloaded openai/whisper-large-v3-turbo (MIT) on isolated FLEURS DEV & LOCKED partitions on RTX 5050 CUDA."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(r"S:\SympAkin")
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ml.evaluation.v8_0.eval_indic_asr_candidates import eval_model_on_rows, load_fleurs_partition

OUT = ROOT / "artifacts" / "system_v8_0" / "evaluation" / "whisper_large_v3_turbo_eval.json"


def main() -> int:
    turbo = ROOT / "artifacts/system_v8_0/models/asr/whisper-large-v3-turbo"
    out = {"model": "openai/whisper-large-v3-turbo", "license": "mit", "partitions": {}}
    for lg, cfg, n_lock in (("en", "en_us", 200), ("hi", "hi_in", 199), ("mr", "mr_in", 200)):
        print(f"[TURBO DEV] {lg} (30 clips) ...", flush=True)
        dr = eval_model_on_rows(turbo, "openai/whisper-large-v3-turbo", lg, load_fleurs_partition(cfg, "dev"), max_rows=30)
        print(f"  DEV  {lg}: wer_norm={dr['wer_norm']} cer={dr['cer_norm']} latin={dr['latin_script_outputs']} p50={dr['p50_latency_ms']}ms vram={dr['peak_vram_mb']}MB", flush=True)
        out["partitions"][f"{cfg}_dev_30"] = dr

        print(f"[TURBO LOCKED] {lg} ({n_lock} fresh clips) ...", flush=True)
        lr = eval_model_on_rows(turbo, "openai/whisper-large-v3-turbo", lg, load_fleurs_partition(cfg, "locked"), max_rows=n_lock)
        print(f"  LOCK {lg}: wer_norm={lr['wer_norm']} cer={lr['cer_norm']} latin={lr['latin_script_outputs']} p50={lr['p50_latency_ms']}ms p95={lr['p95_latency_ms']}ms rtf={lr['mean_rtf']} vram={lr['peak_vram_mb']}MB", flush=True)
        out["partitions"][f"{cfg}_locked_{lr['n_clips']}"] = lr

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print("TURBO_EVAL_DONE ->", OUT, flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
