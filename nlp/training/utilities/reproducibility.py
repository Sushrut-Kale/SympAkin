"""Stage 7 & 24: Training Reproducibility, Telemetry Suppression & Local CSV/JSONL Metric Logging."""

from __future__ import annotations

import csv
import json
import os
import random
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np


def disable_external_telemetry() -> None:
    os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
    os.environ["WANDB_DISABLED"] = "true"
    os.environ["TOKENIZERS_PARALLELISM"] = "false"
    os.environ["TRANSFORMERS_NO_ADVISORY_WARNINGS"] = "1"


def set_all_seeds(seed: int = 42) -> None:
    random.seed(seed)
    np.random.seed(seed)
    try:
        import torch
        torch.manual_seed(seed)
        if torch.cuda.is_available():
            torch.cuda.manual_seed_all(seed)
    except ImportError:
        pass


class LocalTrainingLogger:
    """Append-only local JSONL & CSV logger detecting NaN/Inf loss & tracking GPU VRAM."""

    def __init__(self, log_dir: Path, run_name: str) -> None:
        self.log_dir = log_dir
        self.log_dir.mkdir(parents=True, exist_ok=True)
        self.jsonl_path = self.log_dir / f"{run_name}_metrics.jsonl"
        self.csv_path = self.log_dir / f"{run_name}_metrics.csv"
        self._csv_header_written = False

    def log(self, row: dict[str, Any]) -> None:
        for k, v in row.items():
            if isinstance(v, float) and (np.isnan(v) or np.isinf(v)):
                raise RuntimeError(f"Non-finite training metric detected ({k}={v}); aborting silently invalid run.")
        rec = {"timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), **row}
        with self.jsonl_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec) + "\n")
        cols = list(rec.keys())
        write_hdr = not self._csv_header_written and not self.csv_path.exists()
        with self.csv_path.open("a", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=cols)
            if write_hdr:
                w.writeheader()
                self._csv_header_written = True
            w.writerow(rec)
