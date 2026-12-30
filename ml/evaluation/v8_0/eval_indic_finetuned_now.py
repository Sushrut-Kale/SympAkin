"""Evaluate already-downloaded Indic fine-tuned ASR models (Apex, Swift, steja/small-mr, durgesh10/medium-mr if ready)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(r"S:\SympAkin")
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ml.evaluation.v8_0.eval_indic_asr_candidates import eval_model_on_rows, load_fleurs_partition

M8 = ROOT / "artifacts/system_v8_0/models/asr"
OUT = ROOT / "artifacts/system_v8_0/evaluation/indic_finetuned_asr_eval.json"


def _ready(d: Path) -> bool:
    return d.is_dir() and (any(d.glob("*.safetensors")) or any(d.glob("*.bin")))


def main() -> int:
    hi_dev = load_fleurs_partition("hi_in", "dev")
    mr_dev = load_fleurs_partition("mr_in", "dev")
    hi_lock = load_fleurs_partition("hi_in", "locked")
    mr_lock = load_fleurs_partition("mr_in", "locked")

    results: dict[str, dict] = {"dev": {}, "locked": {}}
    jobs = [
        ("hi", "Oriserve/Whisper-Hindi2Hinglish-Apex", M8 / "whisper-hindi2hinglish-apex", hi_dev, hi_lock),
        ("hi", "Oriserve/Whisper-Hindi2Hinglish-Swift", M8 / "whisper-hindi2hinglish-swift", hi_dev, hi_lock),
        ("mr", "steja/whisper-small-marathi", M8 / "whisper-small-marathi", mr_dev, mr_lock),
        ("mr", "durgesh10/whisper-medium-marathi", M8 / "whisper-medium-marathi", mr_dev, mr_lock),
    ]
    for lg, lbl, mdir, d_rows, l_rows in jobs:
        if not _ready(mdir):
            print(f"[SKIP] {lbl} not completely downloaded yet", flush=True)
            continue
        print(f"[DEV] {lg} :: {lbl} ...", flush=True)
        dr = eval_model_on_rows(mdir, lbl, lg, d_rows, max_rows=30)
        results["dev"][lbl] = dr
        print(f"  DEV  {lbl}: wer_norm={dr['wer_norm']} cer={dr['cer_norm']} latin={dr['latin_script_outputs']} p50={dr['p50_latency_ms']}ms vram={dr['peak_vram_mb']}MB", flush=True)
        # Run locked evaluation for every model that improves substantially over whisper-small!
        if dr["wer_norm"] < 0.70:
            print(f"[LOCK] {lg} :: {lbl} ({min(200, len(l_rows))} fresh clips) ...", flush=True)
            lr = eval_model_on_rows(mdir, lbl, lg, l_rows, max_rows=200)
            results["locked"][lbl] = lr
            print(f"  LOCK {lbl}: wer_norm={lr['wer_norm']} cer={lr['cer_norm']} latin={lr['latin_script_outputs']} p50={lr['p50_latency_ms']}ms rtf={lr['mean_rtf']} vram={lr['peak_vram_mb']}MB", flush=True)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    print("INDIC_FT_EVAL_DONE ->", OUT, flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
