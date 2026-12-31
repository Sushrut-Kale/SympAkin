"""Offline local neural machine translation wrapper (IndicTrans2 MIT & OPUS-MT Apache-2.0).

Strictly loads from local disk with HF_HUB_OFFLINE=1 & TRANSFORMERS_OFFLINE=1.
Supports lazy residency, optional CPU INT8 dynamic quantization, and automatic CUDA/CPU placement.
"""
from __future__ import annotations

import os
import re
import threading
import time
from pathlib import Path
from typing import Any

os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")

ROOT = Path(r"S:\SympAkin")
TRANS_DIR = ROOT / "artifacts" / "multilingual_v7_1" / "models" / "translation"

_PLACEHOLDER_RE = re.compile(r"\b(?:E_\d+|V_\d+|\d+(?:\.\d+)?(?:\s*(?:°[FC]|mg|bpm|mmHg|%|kg))?)\b")


class _DirectIndicTransTokenizer:
    """Version-independent SentencePiece + JSON dict wrapper for Rotary IndicTrans2 (fixes transformers 5.x bug)."""

    def __init__(self, model_dir: Path) -> None:
        import json
        import sentencepiece as spm

        self.src_enc: dict[str, int] = json.loads((model_dir / "dict.SRC.json").read_text(encoding="utf-8"))
        self.tgt_enc: dict[str, int] = json.loads((model_dir / "dict.TGT.json").read_text(encoding="utf-8"))
        self.tgt_dec: dict[int, str] = {v: k for k, v in self.tgt_enc.items()}
        self.src_sp = spm.SentencePieceProcessor(model_file=str(model_dir / "model.SRC"))
        self.tgt_sp = spm.SentencePieceProcessor(model_file=str(model_dir / "model.TGT"))
        self.pad_id = self.src_enc.get("<pad>", 1)
        self.eos_id = self.src_enc.get("</s>", 2)
        self.unk_id = self.src_enc.get("<unk>", 3)

    def encode_batch(self, texts: list[str], src_lang: str, tgt_lang: str, max_length: int = 256) -> dict[str, Any]:
        import torch

        seqs: list[list[int]] = []
        for raw in texts:
            pieces = self.src_sp.encode(raw.strip(), out_type=str)
            toks = [src_lang, tgt_lang, *pieces, "</s>"][:max_length]
            ids = [self.src_enc.get(t, self.unk_id) for t in toks]
            seqs.append(ids)
        max_len = max(len(s) for s in seqs)
        padded = [s + [self.pad_id] * (max_len - len(s)) for s in seqs]
        masks = [[1] * len(s) + [0] * (max_len - len(s)) for s in seqs]
        return {
            "input_ids": torch.tensor(padded, dtype=torch.long),
            "attention_mask": torch.tensor(masks, dtype=torch.long),
        }

    def decode_batch(self, out_ids: Any) -> list[str]:
        rows = out_ids.tolist() if hasattr(out_ids, "tolist") else list(out_ids)
        out: list[str] = []
        for seq in rows:
            pieces = []
            for tid in seq:
                if tid in (self.pad_id, self.eos_id, 0):
                    if tid == self.eos_id and pieces:
                        break
                    continue
                tok = self.tgt_dec.get(int(tid), "")
                if tok in ("<s>", "</s>", "<pad>", "<unk>"):
                    continue
                pieces.append(tok)
            joined = "".join(pieces).replace("\u2581", " ").strip()
            out.append(joined)
        return out


class OfflineTranslator:
    """Lazy-loading local seq2seq translator with bounded thread safety."""

    def __init__(self, models_dir: Path | None = None, backend: str = "indictrans2", quantize_int8_cpu: bool = False) -> None:
        self.models_dir = Path(models_dir or TRANS_DIR)
        self.backend = backend  # "indictrans2" | "opus_mt"
        self.quantize_int8_cpu = quantize_int8_cpu
        self._lock = threading.Lock()
        self._loaded: dict[str, tuple[Any, Any, str]] = {}
        self.model_version = f"{backend}_{'int8' if quantize_int8_cpu else 'fp'}"

    def _resolve_dir(self, src_lang: str, tgt_lang: str) -> tuple[str, Path]:
        s = src_lang.lower()[:3]
        t = tgt_lang.lower()[:3]
        if self.backend == "opus_mt":
            if s == "eng" and t == "hin":
                return "en-hi", self.models_dir / "opus-mt-en-hi"
            if s == "hin" and t == "eng":
                return "hi-en", self.models_dir / "opus-mt-hi-en"
            if s == "eng" and t == "mar":
                return "en-mr", self.models_dir / "opus-mt-en-mr"
            if s == "mar" and t == "eng":
                return "mr-en", self.models_dir / "opus-mt-mr-en"
            raise ValueError(f"Unsupported OPUS-MT pair {src_lang}->{tgt_lang}")
        if s == "eng":
            return "en-indic", self.models_dir / "rotary-indictrans2-en-indic-dist-200M"
        return "indic-en", self.models_dir / "rotary-indictrans2-indic-en-dist-200M"

    def _ensure_loaded(self, src_lang: str, tgt_lang: str) -> tuple[Any, Any, str]:
        key, path = self._resolve_dir(src_lang, tgt_lang)
        if key in self._loaded:
            return self._loaded[key]
        if not path.is_dir():
            raise FileNotFoundError(f"Local translation model missing: {path}")

        import torch
        from transformers import AutoModelForSeq2SeqLM, AutoTokenizer

        device = "cuda" if torch.cuda.is_available() else "cpu"
        use_remote = self.backend == "indictrans2"
        tok: Any = (
            _DirectIndicTransTokenizer(path)
            if self.backend == "indictrans2"
            else AutoTokenizer.from_pretrained(str(path), local_files_only=True)
        )
        dtype = torch.float16 if device == "cuda" else torch.float32
        if self.backend == "indictrans2":
            # Compatibility shim: transformers 5.x passes recompute_mapping/missing_keys to custom tie_weights()
            import transformers.modeling_utils as _mu
            import json
            from pathlib import Path as _P
            cfg_obj = AutoModelForSeq2SeqLM.__dict__.get("__unused__")
            _ = cfg_obj
            import sys
            from transformers import AutoConfig
            # Pre-load remote class and patch tie_weights safely if needed (model weights untouched!)
            cfg = AutoConfig.from_pretrained(str(path), local_files_only=True, trust_remote_code=True)
            cls_ref = None
            from transformers.dynamic_module_utils import get_class_from_dynamic_module
            for ref in (getattr(cfg, "auto_map", {}) or {}).values():
                if isinstance(ref, str) and "ConditionalGeneration" in ref:
                    cls_ref = get_class_from_dynamic_module(ref, str(path), local_files_only=True)
                    break
            if cls_ref is not None and not getattr(cls_ref, "_v71_tw_patched", False):
                def _v8_safe_tie_weights(self_m: Any, *a: Any, **kw: Any) -> None:
                    # transformers 5.x removed PreTrainedModel._tie_or_clone_weights; tie directly safely!
                    dec = getattr(getattr(self_m, "model", None), "decoder", None)
                    emb = getattr(dec, "embed_tokens", None) if dec is not None else None
                    head = getattr(self_m, "lm_head", None)
                    if emb is not None and head is not None and getattr(self_m.config, "tie_word_embeddings", True):
                        if getattr(head, "weight", None) is not None and getattr(emb, "weight", None) is not None:
                            if head.weight.shape == emb.weight.shape:
                                head.weight = emb.weight
                cls_ref.tie_weights = _v8_safe_tie_weights
                cls_ref._v71_tw_patched = True
            model = AutoModelForSeq2SeqLM.from_pretrained(str(path), local_files_only=True, trust_remote_code=True, dtype=dtype)
        else:
            model = AutoModelForSeq2SeqLM.from_pretrained(
                str(path),
                local_files_only=True,
                trust_remote_code=False,
                dtype=dtype,
            )
        if device == "cpu" and self.quantize_int8_cpu:
            model = torch.quantization.quantize_dynamic(model, {torch.nn.Linear}, dtype=torch.qint8)
        else:
            model = model.to(device)
        model.eval()
        self._loaded[key] = (tok, model, device)
        return tok, model, device

    def translate(self, text: str, src_lang: str, tgt_lang: str, max_new_tokens: int = 128, num_beams: int = 1) -> tuple[str, float]:
        """Translate a single utterance offline; returns (translated_text, latency_ms)."""
        import torch

        cleaned = (text or "").strip()
        if not cleaned:
            return "", 0.0
        with self._lock:
            tok, model, device = self._ensure_loaded(src_lang, tgt_lang)
            t0 = time.perf_counter()
            if self.backend == "indictrans2":
                enc = {k: v.to(device) for k, v in tok.encode_batch([cleaned], src_lang, tgt_lang).items()}
                with torch.inference_mode():
                    out_ids = model.generate(**enc, max_new_tokens=max_new_tokens, num_beams=num_beams, use_cache=True)
                decoded = tok.decode_batch(out_ids)[0]
            else:
                inputs = tok(cleaned, return_tensors="pt", truncation=True, max_length=256).to(device)
                with torch.inference_mode():
                    out_ids = model.generate(**inputs, max_new_tokens=max_new_tokens, num_beams=num_beams)
                decoded = tok.batch_decode(out_ids, skip_special_tokens=True)[0].strip()
            dt = (time.perf_counter() - t0) * 1000.0
            return decoded, round(dt, 2)

    def translate_batch(self, texts: list[str], src_lang: str, tgt_lang: str, max_new_tokens: int = 128, num_beams: int = 1, batch_size: int = 8) -> tuple[list[str], float]:
        import torch

        if not texts:
            return [], 0.0
        with self._lock:
            tok, model, device = self._ensure_loaded(src_lang, tgt_lang)
            t0 = time.perf_counter()
            results: list[str] = []
            for i in range(0, len(texts), batch_size):
                chunk = texts[i : i + batch_size]
                if self.backend == "indictrans2":
                    enc = {k: v.to(device) for k, v in tok.encode_batch(chunk, src_lang, tgt_lang).items()}
                    with torch.inference_mode():
                        out_ids = model.generate(**enc, max_new_tokens=max_new_tokens, num_beams=num_beams, use_cache=True)
                    results.extend(tok.decode_batch(out_ids))
                else:
                    inputs = tok([c.strip() for c in chunk], return_tensors="pt", padding=True, truncation=True, max_length=256).to(device)
                    with torch.inference_mode():
                        out_ids = model.generate(**inputs, max_new_tokens=max_new_tokens, num_beams=num_beams, use_cache=True)
                    results.extend(d.strip() for d in tok.batch_decode(out_ids, skip_special_tokens=True))
            dt = (time.perf_counter() - t0) * 1000.0
            return results, round(dt, 2)

    def check_numeric_preservation(self, src: str, tgt: str) -> bool:
        s_nums = re.findall(r"\d+(?:\.\d+)?", src.translate(str.maketrans("०१२३४५६७८९", "0123456789")))
        t_nums = re.findall(r"\d+(?:\.\d+)?", tgt.translate(str.maketrans("०१२३४५६७८९", "0123456789")))
        return all(n in t_nums for n in s_nums)
