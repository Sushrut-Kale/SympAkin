"""Acquire and verify compact open-license pretrained encoders locally for SympAkin V4.0-C.

Downloads permitted models using Hugging Face Hub (`trust_remote_code=False`),
prefers Safetensors weights, verifies strict offline reload (`local_files_only=True`),
and writes `artifacts/nlp_v4_0_c/manifests/pretrained_models_manifest.json`.
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

# Disable any HF/telemetry outbound calls after download
os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
os.environ.setdefault("DO_NOT_TRACK", "1")
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")

PROJECT_ROOT = Path("S:/SympAkin")
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from nlp.training.utilities.wdac_compat import ensure_regex_compat

_REGEX_STATUS = ensure_regex_compat()

from huggingface_hub import HfApi, snapshot_download
from transformers import AutoConfig, AutoModel, AutoTokenizer

PRETRAINED_ROOT = PROJECT_ROOT / "artifacts" / "nlp_v4_0_c" / "pretrained"
MANIFEST_PATH = PROJECT_ROOT / "artifacts" / "nlp_v4_0_c" / "manifests" / "pretrained_models_manifest.json"

CANDIDATE_MODELS: list[dict[str, str]] = [
    {
        "alias": "distilbert-base-uncased",
        "repo_id": "distilbert/distilbert-base-uncased",
        "declared_license": "Apache-2.0",
        "intended_tasks": "ner,clinical_context,dialogue_understanding",
    },
    {
        "alias": "biomedbert-base-uncased",
        "repo_id": "microsoft/BiomedNLP-BiomedBERT-base-uncased-abstract-fulltext",
        "declared_license": "MIT",
        "intended_tasks": "ner,clinical_context",
    },
    {
        "alias": "all-MiniLM-L6-v2",
        "repo_id": "sentence-transformers/all-MiniLM-L6-v2",
        "declared_license": "Apache-2.0",
        "intended_tasks": "semantic_matching,retrieval_index",
    },
    {
        "alias": "bge-small-en-v1.5",
        "repo_id": "BAAI/bge-small-en-v1.5",
        "declared_license": "MIT",
        "intended_tasks": "semantic_matching,retrieval_index",
    },
]


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while chunk := f.read(1024 * 1024):
            h.update(chunk)
    return h.hexdigest()


def _dir_size_bytes(path: Path) -> int:
    return sum(p.stat().st_size for p in path.rglob("*") if p.is_file())


def main() -> int:
    PRETRAINED_ROOT.mkdir(parents=True, exist_ok=True)
    MANIFEST_PATH.parent.mkdir(parents=True, exist_ok=True)
    api = HfApi()

    manifest: dict[str, Any] = {
        "manifest_version": "4.0-c",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "trust_remote_code": False,
        "models": [],
    }

    for spec in CANDIDATE_MODELS:
        alias = spec["alias"]
        repo_id = spec["repo_id"]
        target_dir = PRETRAINED_ROOT / alias
        print(f"[acquire] Inspecting {repo_id} -> {target_dir}", flush=True)

        info = api.model_info(repo_id)
        commit_sha = info.sha
        siblings = {s.rfilename for s in (info.siblings or [])}
        has_safetensors = any(f.endswith(".safetensors") for f in siblings)

        # Ignore legacy .bin/.msgpack/.h5/.ot/onnx weights during download when safetensors exist
        ignore_patterns = ["*.msgpack", "*.h5", "*.ot", "*.tflite", "*.onnx", "*.onnx_data"]
        if has_safetensors:
            ignore_patterns.extend(["*.bin", "pytorch_model.bin*"])

        snapshot_download(
            repo_id=repo_id,
            revision=commit_sha,
            local_dir=str(target_dir),
            ignore_patterns=ignore_patterns,
        )

        # Ensure zero pickle files exist in downloaded directory
        unsafe_files = [
            str(p.relative_to(target_dir))
            for p in target_dir.rglob("*")
            if p.is_file() and p.suffix.lower() in {".pkl", ".pickle"}
        ]
        if unsafe_files:
            raise RuntimeError(f"Unsafe pickle files found in {target_dir}: {unsafe_files}")

        safetensors_files = sorted(
            [p for p in target_dir.rglob("*.safetensors") if p.is_file()]
        )
        # If upstream repo lacked pre-converted safetensors (fallback), convert locally and remove .bin
        if not safetensors_files:
            print(f"[acquire] No prebuilt safetensors for {repo_id}, converting locally...", flush=True)
            snapshot_download(
                repo_id=repo_id,
                revision=commit_sha,
                local_dir=str(target_dir),
                allow_patterns=["pytorch_model.bin", "*.json", "*.txt"],
            )
            tmp_model = AutoModel.from_pretrained(str(target_dir), local_files_only=True, trust_remote_code=False)
            tmp_model.save_pretrained(str(target_dir), safe_serialization=True)
            for bin_file in target_dir.rglob("*.bin"):
                bin_file.unlink()
            safetensors_files = sorted(
                [p for p in target_dir.rglob("*.safetensors") if p.is_file()]
            )

        # Strict offline reload verification
        os.environ["HF_HUB_OFFLINE"] = "1"
        os.environ["TRANSFORMERS_OFFLINE"] = "1"
        cfg = AutoConfig.from_pretrained(str(target_dir), local_files_only=True, trust_remote_code=False)
        tok = AutoTokenizer.from_pretrained(str(target_dir), local_files_only=True, trust_remote_code=False)
        mdl = AutoModel.from_pretrained(str(target_dir), local_files_only=True, trust_remote_code=False)
        param_count = int(sum(p.numel() for p in mdl.parameters()))

        # Restore online flag only for subsequent Hub snapshot downloads inside this dev acquisition script
        os.environ.pop("HF_HUB_OFFLINE", None)
        os.environ.pop("TRANSFORMERS_OFFLINE", None)

        file_hashes = {}
        for p in sorted(target_dir.rglob("*")):
            if p.is_file() and ".cache" not in p.parts:
                rel = str(p.relative_to(target_dir)).replace("\\", "/")
                file_hashes[rel] = {"size_bytes": p.stat().st_size, "sha256": _sha256_file(p)}

        entry = {
            "alias": alias,
            "repo_id": repo_id,
            "commit_sha": commit_sha,
            "declared_license": spec["declared_license"],
            "card_tags": list(info.tags or [])[:25],
            "intended_tasks": spec["intended_tasks"].split(","),
            "local_dir": str(target_dir).replace("\\", "/"),
            "model_type": getattr(cfg, "model_type", "unknown"),
            "vocab_size": int(getattr(tok, "vocab_size", 0)),
            "hidden_size": int(getattr(cfg, "hidden_size", getattr(cfg, "dim", 0))),
            "parameter_count": param_count,
            "safetensors_files": [str(p.relative_to(target_dir)).replace("\\", "/") for p in safetensors_files],
            "total_disk_mb": round(_dir_size_bytes(target_dir) / (1024 * 1024), 3),
            "offline_reload_verified": True,
            "files": file_hashes,
        }
        manifest["models"].append(entry)
        print(
            f"[acquire] OK {alias}: params={param_count:,}, disk={entry['total_disk_mb']} MB, "
            f"safetensors={len(safetensors_files)}, commit={commit_sha[:12]}",
            flush=True,
        )

    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"[acquire] Wrote manifest to {MANIFEST_PATH}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
