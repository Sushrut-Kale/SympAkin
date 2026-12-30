from __future__ import annotations

import hashlib
import json
import shutil
import urllib.request
from pathlib import Path
from typing import Any

from huggingface_hub import HfApi, hf_hub_download, snapshot_download

ROOT = Path(r"S:\SympAkin")
ART = ROOT / "artifacts" / "voice_v7_0_a"
ASR_DIR = ART / "models" / "asr"
TTS_DIR = ART / "models" / "tts"
VAD_DIR = ART / "models" / "vad"
AUTH_EVAL_DIR = ART / "evaluation" / "authentic"
MANIFEST_DIR = ART / "manifests"

for d in (ASR_DIR, TTS_DIR / "kokoro_v1_0", TTS_DIR / "piper", VAD_DIR, AUTH_EVAL_DIR, MANIFEST_DIR):
    d.mkdir(parents=True, exist_ok=True)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def record_dir_files(base: Path) -> list[dict[str, Any]]:
    items = []
    for p in sorted(base.rglob("*")):
        if p.is_file():
            items.append({
                "file": str(p.relative_to(ROOT)).replace("\\", "/"),
                "bytes": p.stat().st_size,
                "sha256": sha256_file(p),
            })
    return items


def download_file(url: str, dest: Path) -> Path:
    if dest.exists() and dest.stat().st_size > 1024:
        return dest
    req = urllib.request.Request(url, headers={"User-Agent": "SympAkin-V7-Asset-Downloader/1.0"})
    with urllib.request.urlopen(req, timeout=180) as r, dest.open("wb") as f:
        shutil.copyfileobj(r, f)
    return dest


def fetch_hf_rows(dataset: str, config: str, split: str, target_dir: Path, limit: int = 40) -> list[dict[str, Any]]:
    target_dir.mkdir(parents=True, exist_ok=True)
    meta_file = target_dir / "metadata.json"
    if meta_file.exists():
        existing = json.loads(meta_file.read_text(encoding="utf-8"))
        if len(existing) >= limit:
            return existing

    api_url = f"https://datasets-server.huggingface.co/rows?dataset={dataset}&config={config}&split={split}&offset=0&length={limit}"
    req = urllib.request.Request(api_url, headers={"User-Agent": "SympAkin-V7-Eval/1.0"})
    payload = json.loads(urllib.request.urlopen(req, timeout=60).read().decode("utf-8"))
    records: list[dict[str, Any]] = []
    for idx, item in enumerate(payload.get("rows", [])):
        row = item.get("row", {})
        audio_list = row.get("audio") or []
        if not audio_list:
            continue
        src_url = audio_list[0].get("src")
        if not src_url:
            continue
        ext = ".wav" if ".wav" in src_url.lower() else ".flac" if ".flac" in src_url.lower() else ".wav"
        wav_path = target_dir / f"sample_{idx:03d}{ext}"
        download_file(src_url, wav_path)
        text = row.get("text") or row.get("transcription") or row.get("sentence") or row.get("raw_transcription") or ""
        records.append({
            "id": f"{dataset.replace('/', '_')}_{idx:03d}",
            "dataset": dataset,
            "config": config,
            "split": split,
            "audio_path": str(wav_path.relative_to(ROOT)).replace("\\", "/"),
            "reference_text": str(text).strip(),
            "sha256": sha256_file(wav_path),
            "bytes": wav_path.stat().st_size,
        })
    meta_file.write_text(json.dumps(records, indent=2), encoding="utf-8")
    return records


def main() -> None:
    api = HfApi()
    manifest: dict[str, Any] = {"asr_models": {}, "tts_models": {}, "vad_models": {}, "authentic_eval_datasets": {}}

    # 1. ASR Safetensors models
    asr_specs = [
        ("whisper-tiny.en", "openai/whisper-tiny.en", "apache-2.0"),
        ("whisper-base.en", "openai/whisper-base.en", "apache-2.0"),
        ("whisper-small.en", "openai/whisper-small.en", "apache-2.0"),
        ("distil-small.en", "distil-whisper/distil-small.en", "mit"),
        ("whisper-small", "openai/whisper-small", "apache-2.0"),
    ]
    for local_name, repo_id, lic in asr_specs:
        dest = ASR_DIR / local_name
        info = api.repo_info(repo_id)
        snapshot_download(
            repo_id=repo_id,
            local_dir=str(dest),
            ignore_patterns=["*.bin", "*.msgpack", "*.h5", "*.ot", "flax_model*", "tf_model*"],
        )
        manifest["asr_models"][local_name] = {
            "repo_id": repo_id,
            "revision_sha": info.sha,
            "license": lic,
            "local_dir": str(dest.relative_to(ROOT)).replace("\\", "/"),
            "files": record_dir_files(dest),
        }
        print(f"ASR OK: {local_name} -> {len(manifest['asr_models'][local_name]['files'])} files")

    # 2. TTS Kokoro v1.0 ONNX (Apache-2.0)
    kokoro_dir = TTS_DIR / "kokoro_v1_0"
    kokoro_files = {
        "kokoro-v1.0.onnx": "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.1/kokoro-v1.0.onnx",
        "voices-v1.0.bin": "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.1/voices-v1.0.bin",
    }
    for fname, url in kokoro_files.items():
        download_file(url, kokoro_dir / fname)
    manifest["tts_models"]["kokoro_v1_0"] = {
        "repo_id": "thewh1teagle/kokoro-onnx (hexgrad/Kokoro-82M weights)",
        "revision_tag": "model-files-v1.1",
        "license": "apache-2.0",
        "local_dir": str(kokoro_dir.relative_to(ROOT)).replace("\\", "/"),
        "files": record_dir_files(kokoro_dir),
    }
    print("TTS OK: kokoro_v1_0")

    # 3. TTS Piper voices (MIT)
    piper_dir = TTS_DIR / "piper"
    piper_info = api.repo_info("rhasspy/piper-voices")
    piper_paths = [
        "en/en_US/ryan/medium/en_US-ryan-medium.onnx",
        "en/en_US/ryan/medium/en_US-ryan-medium.onnx.json",
        "en/en_US/lessac/medium/en_US-lessac-medium.onnx",
        "en/en_US/lessac/medium/en_US-lessac-medium.onnx.json",
        "en/en_GB/alan/medium/en_GB-alan-medium.onnx",
        "en/en_GB/alan/medium/en_GB-alan-medium.onnx.json",
    ]
    for rp in piper_paths:
        dl = hf_hub_download(repo_id="rhasspy/piper-voices", filename=rp)
        shutil.copy2(dl, piper_dir / Path(rp).name)
    manifest["tts_models"]["piper_voices"] = {
        "repo_id": "rhasspy/piper-voices",
        "revision_sha": piper_info.sha,
        "license": "mit",
        "local_dir": str(piper_dir.relative_to(ROOT)).replace("\\", "/"),
        "files": record_dir_files(piper_dir),
    }
    print("TTS OK: piper_voices")

    # 4. Silero VAD ONNX (MIT)
    import importlib.resources
    vad_src = next(importlib.resources.files("silero_vad").rglob("silero_vad.onnx"))
    shutil.copy2(str(vad_src), VAD_DIR / "silero_vad.onnx")
    manifest["vad_models"]["silero_vad"] = {
        "package": "silero-vad==6.3",
        "license": "mit",
        "files": record_dir_files(VAD_DIR),
    }
    print("VAD OK: silero_vad")

    # 5. Authentic Human Public Speech Evaluation Subsets (bounded, un-gated CC-BY-4.0 / public)
    eval_specs = [
        ("librispeech_test_clean", "openslr/librispeech_asr", "clean", "test", "cc-by-4.0", 50),
        ("fleurs_en_us_test", "google/fleurs", "en_us", "test", "cc-by-4.0", 25),
        ("indian_english_indictts", "SPRINGLab/IndicTTS-English", "default", "train", "cc-by-4.0", 25),
    ]
    for ds_key, ds_id, cfg, split, lic, cnt in eval_specs:
        try:
            recs = fetch_hf_rows(ds_id, cfg, split, AUTH_EVAL_DIR / ds_key, limit=cnt)
            manifest["authentic_eval_datasets"][ds_key] = {
                "dataset_id": ds_id,
                "config": cfg,
                "split": split,
                "license": lic,
                "count": len(recs),
            }
            print(f"AUTH EVAL OK: {ds_key} -> {len(recs)} samples")
        except Exception as exc:
            manifest["authentic_eval_datasets"][ds_key] = {"dataset_id": ds_id, "error": str(exc)}
            print(f"AUTH EVAL WARN: {ds_key} -> {exc}")

    (MANIFEST_DIR / "acquired_assets.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print("SAVED MANIFEST:", MANIFEST_DIR / "acquired_assets.json")


if __name__ == "__main__":
    main()
