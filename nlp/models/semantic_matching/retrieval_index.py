"""Local Dense Semantic Retrieval Index (NumPy L2-Normalized Cosine + Margin Abstention).

Strictly separates `unrestricted` terminology entries from `research_only` entries
and operates 100% offline using local Safetensors Transformer encoders.
"""
from __future__ import annotations

import hashlib
import json
import os
import time
from pathlib import Path
from typing import Any

os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"

import numpy as np
import torch
from nlp.training.utilities.wdac_compat import disable_runtime_hub_kernels, ensure_regex_compat

ensure_regex_compat()
from transformers import AutoModel, AutoTokenizer

disable_runtime_hub_kernels()


def mean_pool_and_normalize(last_hidden_state: torch.Tensor, attention_mask: torch.Tensor) -> torch.Tensor:
    mask_exp = attention_mask.unsqueeze(-1).expand(last_hidden_state.size()).float()
    summed = torch.sum(last_hidden_state * mask_exp, dim=1)
    counts = torch.clamp(mask_exp.sum(dim=1), min=1e-9)
    emb = summed / counts
    return torch.nn.functional.normalize(emb, p=2, dim=1)


class LocalBiEncoder:
    def __init__(self, model_dir: Path, device: str | None = None, max_length: int = 64) -> None:
        self.model_dir = Path(model_dir)
        self.max_length = max_length
        self.device = torch.device(device or ("cuda" if torch.cuda.is_available() else "cpu"))
        self.tokenizer = AutoTokenizer.from_pretrained(str(self.model_dir), local_files_only=True, trust_remote_code=False)
        self.model = AutoModel.from_pretrained(str(self.model_dir), local_files_only=True, trust_remote_code=False).to(self.device)
        self.model.eval()

    @torch.no_grad()
    def encode(self, texts: list[str], batch_size: int = 128) -> np.ndarray:
        if not texts:
            return np.zeros((0, int(self.model.config.hidden_size)), dtype=np.float32)
        outs: list[np.ndarray] = []
        use_amp = self.device.type == "cuda"
        for i in range(0, len(texts), batch_size):
            batch = texts[i : i + batch_size]
            enc = self.tokenizer(
                batch,
                padding=True,
                truncation=True,
                max_length=self.max_length,
                return_tensors="pt",
            ).to(self.device)
            with torch.amp.autocast("cuda", enabled=use_amp, dtype=torch.float16):
                out = self.model(input_ids=enc["input_ids"], attention_mask=enc["attention_mask"])
                emb = mean_pool_and_normalize(out.last_hidden_state, enc["attention_mask"])
            outs.append(emb.float().cpu().numpy())
        return np.vstack(outs).astype(np.float32)


class LocalDenseRetrievalIndex:
    """Exact cosine retrieval over normalized float16/float32 concept vectors."""

    def __init__(
        self,
        embeddings: np.ndarray,
        metadata: list[dict[str, Any]],
        encoder: LocalBiEncoder | None = None,
        similarity_threshold: float = 0.62,
        margin_threshold: float = 0.03,
    ) -> None:
        self.embeddings = embeddings.astype(np.float32)
        self.metadata = metadata
        self.encoder = encoder
        self.similarity_threshold = similarity_threshold
        self.margin_threshold = margin_threshold

    def save(self, index_dir: Path, extra_manifest: dict[str, Any] | None = None) -> dict[str, Any]:
        index_dir.mkdir(parents=True, exist_ok=True)
        vec_path = index_dir / "vectors.npz"
        meta_path = index_dir / "concepts.jsonl"
        # Store compact float16 vectors (~2x smaller disk/RAM, negligible cosine drift <1e-3)
        np.savez_compressed(vec_path, vectors=self.embeddings.astype(np.float16))
        with meta_path.open("w", encoding="utf-8") as f:
            for item in self.metadata:
                f.write(json.dumps(item, ensure_ascii=False) + "\n")

        def _sha256(p: Path) -> str:
            h = hashlib.sha256()
            with p.open("rb") as f:
                while b := f.read(1024 * 1024):
                    h.update(b)
            return h.hexdigest()

        manifest = {
            "num_entries": len(self.metadata),
            "embedding_dim": int(self.embeddings.shape[1]) if self.embeddings.ndim == 2 else 0,
            "vector_dtype": "float16",
            "similarity_threshold": self.similarity_threshold,
            "margin_threshold": self.margin_threshold,
            "vectors_size_mb": round(vec_path.stat().st_size / (1024 * 1024), 3),
            "vectors_sha256": _sha256(vec_path),
            "concepts_sha256": _sha256(meta_path),
            **(extra_manifest or {}),
        }
        (index_dir / "index_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        return manifest

    @classmethod
    def load(cls, index_dir: Path, encoder: LocalBiEncoder | None = None) -> "LocalDenseRetrievalIndex":
        man = json.loads((index_dir / "index_manifest.json").read_text(encoding="utf-8"))
        vecs = np.load(index_dir / "vectors.npz")["vectors"].astype(np.float32)
        meta = [json.loads(ln) for ln in (index_dir / "concepts.jsonl").open("r", encoding="utf-8")]
        return cls(
            embeddings=vecs,
            metadata=meta,
            encoder=encoder,
            similarity_threshold=float(man.get("similarity_threshold", 0.62)),
            margin_threshold=float(man.get("margin_threshold", 0.03)),
        )

    def search_vectors(self, query_vecs: np.ndarray, top_k: int = 5) -> list[dict[str, Any]]:
        scores = query_vecs @ self.embeddings.T  # exact cosine (normalized vectors)
        k = min(top_k, scores.shape[1])
        results: list[dict[str, Any]] = []
        for row in scores:
            top_idx = np.argpartition(-row, k - 1)[:k]
            top_idx = top_idx[np.argsort(-row[top_idx])]
            hits = []
            for idx in top_idx:
                item = self.metadata[int(idx)]
                hits.append({
                    **item,
                    "cosine_similarity": round(float(row[idx]), 5),
                })
            # Check abstention / clarification condition on top-2 distinct concept IDs
            top1_score = hits[0]["cosine_similarity"] if hits else 0.0
            top1_cid = hits[0].get("concept_id") if hits else None
            second_diff_score = 0.0
            for h in hits[1:]:
                if h.get("concept_id") != top1_cid:
                    second_diff_score = h["cosine_similarity"]
                    break
            margin = round(top1_score - second_diff_score, 5)
            abstain = top1_score < self.similarity_threshold
            ambiguous = (not abstain) and (len(hits) > 1) and (margin < self.margin_threshold)
            results.append({
                "top_k": hits,
                "top1_score": top1_score,
                "top2_concept_margin": margin,
                "abstain": abstain,
                "needs_clarification": ambiguous,
            })
        return results

    def query(self, texts: list[str], top_k: int = 5) -> list[dict[str, Any]]:
        if self.encoder is None:
            raise RuntimeError("LocalDenseRetrievalIndex requires an encoder for raw text queries.")
        q_vecs = self.encoder.encode(texts, batch_size=64)
        return self.search_vectors(q_vecs, top_k=top_k)


def load_terminology_entries(
    symptom_cache_jsonl: Path,
    consumer_cache_jsonl: Path | None = None,
    license_filter: str = "unrestricted",
    max_research_consumer_terms: int = 30000,
) -> list[dict[str, Any]]:
    """Load unique deduplicated medical terminology surface strings with strict license separation."""
    entries: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()

    with symptom_cache_jsonl.open("r", encoding="utf-8") as f:
        for ln in f:
            r = json.loads(ln)
            lt = str(r.get("license_tier", "research_only"))
            if license_filter == "unrestricted" and lt != "unrestricted":
                continue
            cid = str(r.get("symptom_id", ""))
            cname = str(r.get("canonical_name", "")).strip()
            oname = str(r.get("original_name", "")).strip()
            for surf in {cname, oname}:
                if surf and surf.lower() != "none" and (cid, surf.lower()) not in seen:
                    seen.add((cid, surf.lower()))
                    entries.append({
                        "concept_id": cid,
                        "canonical_name": cname or surf,
                        "surface_text": surf,
                        "entity_type": "SYMPTOM",
                        "source_dataset_id": r.get("source_dataset_id", ""),
                        "license_tier": lt,
                    })

    if consumer_cache_jsonl is not None and consumer_cache_jsonl.exists():
        added_consumer = 0
        with consumer_cache_jsonl.open("r", encoding="utf-8") as f:
            for ln in f:
                r = json.loads(ln)
                lt = str(r.get("license_tier", "research_only"))
                if license_filter == "unrestricted" and lt != "unrestricted":
                    continue
                cterm = str(r.get("consumer_term", "")).strip()
                pterm = str(r.get("preferred_term", "")).strip() or cterm
                cid = str(r.get("target_code") or r.get("source_code") or cterm)
                if cterm and (cid, cterm.lower()) not in seen:
                    seen.add((cid, cterm.lower()))
                    entries.append({
                        "concept_id": cid,
                        "canonical_name": pterm,
                        "surface_text": cterm,
                        "entity_type": "CONSUMER_HEALTH_TERM",
                        "source_dataset_id": r.get("source_dataset_id", "chv"),
                        "license_tier": lt,
                    })
                    added_consumer += 1
                    if license_filter != "unrestricted" and added_consumer >= max_research_consumer_terms:
                        break
    return entries
