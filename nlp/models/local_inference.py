"""Unified Local-Only Inference Engine for SympAkin V4.0-C Trained Medical NLP Models.

Operates strictly offline (`HF_HUB_OFFLINE=1`, `local_files_only=True`, `trust_remote_code=False`)
after verifying model artifact SHA256 checksums via `verify_nlp_model_artifact`.
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Any

from nlp.training.utilities.wdac_compat import disable_runtime_hub_kernels, ensure_regex_compat

ensure_regex_compat()
os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"

import numpy as np
import torch
from transformers import (
    AutoModel,
    AutoModelForSequenceClassification,
    AutoModelForTokenClassification,
    AutoTokenizer,
)

disable_runtime_hub_kernels()

from nlp.models.registry.nlp_registry import verify_nlp_model_artifact
from nlp.models.semantic_matching.retrieval_index import LocalBiEncoder, LocalDenseRetrievalIndex
from nlp.training.datasets.ner_dataset import ID_TO_TAG
from nlp.training.metrics.nlp_metrics import spans_from_bio

PROJECT_ROOT = Path("S:/SympAkin")
DEFAULT_SELECTED_ROOT = PROJECT_ROOT / "artifacts" / "nlp_v4_0_c" / "selected_models"


class LocalMedicalNLPEngine:
    def __init__(
        self,
        selected_root: Path = DEFAULT_SELECTED_ROOT,
        device: str | None = None,
        quantize_int8_cpu: bool = False,
        license_tier: str = "unrestricted",
        ner_confidence_threshold: float = 0.45,
        load_retrieval_index: bool = True,
    ) -> None:
        self.selected_root = Path(selected_root)
        self.device = torch.device(device or ("cuda" if torch.cuda.is_available() else "cpu"))
        if quantize_int8_cpu and self.device.type != "cpu":
            raise ValueError("Dynamic INT8 quantization applies strictly to CPU inference.")
        self.quantize_int8_cpu = quantize_int8_cpu
        self.license_tier = license_tier
        self.ner_confidence_threshold = ner_confidence_threshold

        # 1. Verify & load NER model + temperature calibration
        ner_dir = self.selected_root / "ner_medical"
        self.ner_manifest = verify_nlp_model_artifact(ner_dir)
        self.ner_tokenizer = AutoTokenizer.from_pretrained(str(ner_dir), local_files_only=True, trust_remote_code=False)
        self.ner_model = AutoModelForTokenClassification.from_pretrained(
            str(ner_dir), local_files_only=True, trust_remote_code=False
        ).to(self.device)
        self.ner_model.eval()
        ner_cal = json.loads((ner_dir / "calibration.json").read_text(encoding="utf-8"))
        self.ner_temp = float(ner_cal.get("temperature", 1.0))

        # 2. Verify & load Semantic Bi-Encoder + optional Dense Retrieval Index (license-isolated)
        sem_dir = self.selected_root / "semantic_encoder"
        self.sem_manifest = verify_nlp_model_artifact(sem_dir)
        self.sem_encoder = LocalBiEncoder(sem_dir, device=str(self.device), max_length=64)
        idx_name = "retrieval_index_research" if license_tier == "research_only" else "retrieval_index_unrestricted"
        self.retrieval_index = (
            LocalDenseRetrievalIndex.load(self.selected_root / idx_name, encoder=self.sem_encoder)
            if load_retrieval_index
            else None
        )

        # 3. Verify & load Assertion Classifier
        ctx_dir = self.selected_root / "clinical_context_assertion"
        self.ctx_manifest = verify_nlp_model_artifact(ctx_dir)
        self.ctx_tokenizer = AutoTokenizer.from_pretrained(str(ctx_dir), local_files_only=True, trust_remote_code=False)
        self.ctx_model = AutoModelForSequenceClassification.from_pretrained(
            str(ctx_dir), local_files_only=True, trust_remote_code=False
        ).to(self.device)
        self.ctx_model.eval()
        ctx_cal = json.loads((ctx_dir / "calibration.json").read_text(encoding="utf-8"))
        self.ctx_temp = float(ctx_cal.get("temperature", 1.0))

        # 4. Verify & load Dialogue Answer Classifier
        ans_dir = self.selected_root / "dialogue_answer"
        self.ans_manifest = verify_nlp_model_artifact(ans_dir)
        self.ans_tokenizer = AutoTokenizer.from_pretrained(str(ans_dir), local_files_only=True, trust_remote_code=False)
        self.ans_model = AutoModelForSequenceClassification.from_pretrained(
            str(ans_dir), local_files_only=True, trust_remote_code=False
        ).to(self.device)
        self.ans_model.eval()
        ans_cal = json.loads((ans_dir / "calibration.json").read_text(encoding="utf-8"))
        self.ans_temp = float(ans_cal.get("temperature", 1.0))

        if self.quantize_int8_cpu:
            self.ner_model = torch.ao.quantization.quantize_dynamic(self.ner_model, {torch.nn.Linear}, dtype=torch.qint8)
            self.sem_encoder.model = torch.ao.quantization.quantize_dynamic(self.sem_encoder.model, {torch.nn.Linear}, dtype=torch.qint8)
            self.ctx_model = torch.ao.quantization.quantize_dynamic(self.ctx_model, {torch.nn.Linear}, dtype=torch.qint8)
            self.ans_model = torch.ao.quantization.quantize_dynamic(self.ans_model, {torch.nn.Linear}, dtype=torch.qint8)

    @torch.no_grad()
    def extract_entities(self, text: str) -> list[dict[str, Any]]:
        if not text.strip():
            return []
        enc = self.ner_tokenizer(
            text,
            truncation=True,
            max_length=256,
            return_offsets_mapping=True,
            return_tensors="pt",
        )
        offs = [tuple(int(x) for x in pair) for pair in enc.pop("offset_mapping")[0].tolist()]
        enc = {k: v.to(self.device) for k, v in enc.items()}
        use_amp = self.device.type == "cuda"
        with torch.amp.autocast("cuda", enabled=use_amp, dtype=torch.float16):
            logits = self.ner_model(**enc).logits
        probs = torch.softmax(logits.float() / max(self.ner_temp, 1e-4), dim=-1)[0].cpu().numpy()

        tags: list[str] = []
        confs: list[float] = []
        for idx, (cs, ce) in enumerate(offs):
            if ce <= cs:
                tags.append("O")
                confs.append(1.0)
            else:
                tid = int(np.argmax(probs[idx]))
                c = float(probs[idx, tid])
                if tid > 0 and c < self.ner_confidence_threshold:
                    tags.append("O")
                    confs.append(c)
                else:
                    tags.append(ID_TO_TAG[tid])
                    confs.append(c)

        spans = spans_from_bio(offs, tags)
        out: list[dict[str, Any]] = []
        for s, e, lbl in spans:
            tok_ps = [confs[i] for i, (ts, te) in enumerate(offs) if te > ts and max(ts, s) < min(te, e)]
            mean_c = round(float(np.mean(tok_ps)) if tok_ps else 0.0, 4)
            out.append({
                "start": s,
                "end": e,
                "text": text[s:e],
                "label": lbl,
                "confidence": mean_c,
                "abstained_low_conf": mean_c < self.ner_confidence_threshold,
            })
        return out

    @torch.no_grad()
    def classify_assertion(self, text: str, span_start: int, span_end: int) -> dict[str, Any]:
        lo = max(0, span_start - 160)
        hi = min(len(text), span_end + 160)
        win = f"{text[lo:span_start]} [ENT] {text[span_start:span_end]} [/ENT] {text[span_end:hi]}".strip()
        enc = self.ctx_tokenizer(win, truncation=True, max_length=160, return_tensors="pt").to(self.device)
        with torch.amp.autocast("cuda", enabled=(self.device.type == "cuda"), dtype=torch.float16):
            logits = self.ctx_model(**enc).logits
        probs = torch.softmax(logits.float() / max(self.ctx_temp, 1e-4), dim=-1)[0].cpu().numpy()
        pid = int(np.argmax(probs))
        lbl = self.ctx_model.config.id2label.get(pid, self.ctx_model.config.id2label.get(str(pid), "PRESENT"))
        return {"assertion": lbl, "confidence": round(float(probs[pid]), 4)}

    @torch.no_grad()
    def classify_dialogue_answer(self, doctor_question: str, patient_response: str) -> dict[str, Any]:
        combined = f"Q: {doctor_question.strip()[:180]} || A: {patient_response.strip()[:320]}"
        enc = self.ans_tokenizer(combined, truncation=True, max_length=160, return_tensors="pt").to(self.device)
        with torch.amp.autocast("cuda", enabled=(self.device.type == "cuda"), dtype=torch.float16):
            logits = self.ans_model(**enc).logits
        probs = torch.softmax(logits.float() / max(self.ans_temp, 1e-4), dim=-1)[0].cpu().numpy()
        pid = int(np.argmax(probs))
        lbl = self.ans_model.config.id2label.get(pid, self.ans_model.config.id2label.get(str(pid), "POSITIVE_OR_INFORMATIVE"))
        return {"category": lbl, "confidence": round(float(probs[pid]), 4)}

    def analyze_text(self, text: str, doctor_question: str | None = None, top_k: int = 3) -> dict[str, Any]:
        t0 = time.perf_counter()
        if not text or not isinstance(text, str):
            return {"entities": [], "dialogue_answer": None, "latency_ms": 0.0, "status": "EMPTY_INPUT"}

        entities = self.extract_entities(text)
        terms = [e["text"] for e in entities if e["label"] in ("SYMPTOM", "DISEASE", "CLINICAL_SIGN")]
        ret_res = self.retrieval_index.query(terms, top_k=top_k) if terms else []
        ret_iter = iter(ret_res)

        enriched: list[dict[str, Any]] = []
        for ent in entities:
            ctx = self.classify_assertion(text, ent["start"], ent["end"])
            cand = next(ret_iter) if ent["label"] in ("SYMPTOM", "DISEASE", "CLINICAL_SIGN") else None
            enriched.append({
                **ent,
                "assertion": ctx["assertion"],
                "assertion_confidence": ctx["confidence"],
                "semantic_candidates": cand["top_k"] if cand else [],
                "concept_abstained": cand["abstain"] if cand else False,
                "needs_clarification": cand["needs_clarification"] if cand else False,
            })

        ans_info = self.classify_dialogue_answer(doctor_question, text) if doctor_question else None
        return {
            "entities": enriched,
            "dialogue_answer": ans_info,
            "device": str(self.device),
            "quantized_int8": self.quantize_int8_cpu,
            "license_tier": self.license_tier,
            "latency_ms": round((time.perf_counter() - t0) * 1000.0, 2),
            "research_notice": "Language understanding output only; requires V3.1 Bayesian reasoning & independent safety rules.",
        }
