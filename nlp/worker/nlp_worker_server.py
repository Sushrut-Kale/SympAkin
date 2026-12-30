"""Persistent Loopback-Only Token-Authenticated NLP Inference Worker (Runs in .venv_nlp).

Exposes locally verified Safetensors models (`ner_medical`, `semantic_encoder`,
`clinical_context_assertion`, `dialogue_answer`) over `127.0.0.1` ONLY with constant-time
token authentication, bounded concurrency, strict payload limits, and zero patient-text logging.
"""
from __future__ import annotations

import argparse
import hmac
import json
import os
import secrets
import signal
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

ROOT = Path("S:/SympAkin")
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from nlp.training.utilities.wdac_compat import disable_runtime_hub_kernels, ensure_regex_compat

ensure_regex_compat()
os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"
disable_runtime_hub_kernels()

import numpy as np
import torch

from nlp.hybrid.license_policy import get_runtime_policy
from nlp.models.local_inference import LocalMedicalNLPEngine
from nlp.training.datasets.ner_dataset import ID_TO_TAG
from nlp.training.metrics.nlp_metrics import spans_from_bio

MAX_WORKER_BODY_BYTES = 65536


class WorkerRuntime:
    def __init__(self, license_profile: str = "research_only", device: str | None = None, max_concurrency: int = 4) -> None:
        self.policy = get_runtime_policy(license_profile)
        self.start_time = time.monotonic()
        self.semaphore = threading.BoundedSemaphore(max_concurrency)
        self.infer_lock = threading.Lock()
        self.state = "MODEL_LOADING"
        self.error_detail: str | None = None
        self.engine: LocalMedicalNLPEngine | None = None
        self.device_str = device or ("cuda" if torch.cuda.is_available() else "cpu")
        self._load_engine()

    def _load_engine(self) -> None:
        try:
            # Always verify artifacts; enforce license profile per method call
            self.engine = LocalMedicalNLPEngine(
                device=self.device_str,
                quantize_int8_cpu=False,  # Rejected naive INT8 permanently disabled
                license_tier=self.policy.profile_name,
                load_retrieval_index=False,
            )
            # Warm CUDA/CPU inference kernels before signaling READY (prevents cold-call timeout)
            if self.policy.allow_biomedbert_ner:
                with self.infer_lock:
                    self.engine.extract_entities("mild fever")
            self.state = "HYBRID_READY"
        except Exception as exc:
            self.state = "MODEL_UNAVAILABLE"
            self.error_detail = f"{type(exc).__name__}:{exc}"

    def health(self) -> dict[str, Any]:
        models = {}
        if self.engine is not None:
            models = {
                "ner_medical": self.engine.ner_manifest["model_id"] if self.policy.allow_biomedbert_ner else "DISABLED_BY_LICENSE_POLICY",
                "semantic_encoder": self.engine.sem_manifest["model_id"] if self.policy.allow_semantic_encoder else "DISABLED_BY_LICENSE_POLICY",
                "clinical_context_assertion": self.engine.ctx_manifest["model_id"],
                "dialogue_answer": self.engine.ans_manifest["model_id"],
            }
        return {
            "status": self.state,
            "license_profile": self.policy.profile_name,
            "device": str(self.engine.device) if self.engine else self.device_str,
            "uptime_seconds": round(time.monotonic() - self.start_time, 2),
            "models": models,
            "error": self.error_detail,
        }

    def infer_ner(self, text: str) -> dict[str, Any]:
        if not self.policy.allow_biomedbert_ner:
            raise PermissionError("ner_medical is blocked under unrestricted license profile.")
        if self.engine is None:
            raise RuntimeError(self.error_detail or "Engine unavailable")
        t0 = time.perf_counter()
        with self.infer_lock:
            spans = self.engine.extract_entities(text)
        return {"entities": spans, "latency_ms": round((time.perf_counter() - t0) * 1000.0, 2), "model_id": self.engine.ner_manifest["model_id"]}

    def infer_encode(self, texts: list[str]) -> dict[str, Any]:
        if not self.policy.allow_semantic_encoder:
            raise PermissionError("semantic_encoder is blocked under unrestricted license profile.")
        if self.engine is None:
            raise RuntimeError(self.error_detail or "Engine unavailable")
        t0 = time.perf_counter()
        clean_texts = [str(t)[:256] for t in texts[:64]]
        with self.infer_lock:
            vecs = self.engine.sem_encoder.encode(clean_texts, batch_size=32)
        return {
            "embeddings": np.round(vecs, 5).tolist(),
            "dim": int(vecs.shape[1]) if vecs.ndim == 2 else 0,
            "latency_ms": round((time.perf_counter() - t0) * 1000.0, 2),
            "model_id": self.engine.sem_manifest["model_id"],
        }

    def infer_assertion(self, items: list[dict[str, Any]]) -> dict[str, Any]:
        if self.engine is None:
            raise RuntimeError(self.error_detail or "Engine unavailable")
        t0 = time.perf_counter()
        results = []
        with self.infer_lock:
            for it in items[:32]:
                res = self.engine.classify_assertion(str(it["text"]), int(it["start"]), int(it["end"]))
                results.append(res)
        return {"assertions": results, "latency_ms": round((time.perf_counter() - t0) * 1000.0, 2), "model_id": self.engine.ctx_manifest["model_id"]}

    def infer_answer(self, doctor_question: str, patient_response: str) -> dict[str, Any]:
        if self.engine is None:
            raise RuntimeError(self.error_detail or "Engine unavailable")
        t0 = time.perf_counter()
        with self.infer_lock:
            res = self.engine.classify_dialogue_answer(doctor_question, patient_response)
        return {**res, "latency_ms": round((time.perf_counter() - t0) * 1000.0, 2), "model_id": self.engine.ans_manifest["model_id"]}


def make_handler(runtime: WorkerRuntime, auth_token: str, server_ref: list[ThreadingHTTPServer]) -> type[BaseHTTPRequestHandler]:
    class _Handler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:
            # Privacy rule: suppress default verbose request logging; log metadata only if needed
            return

        def _send_json(self, code: int, payload: dict[str, Any]) -> None:
            raw = json.dumps(payload).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def _check_auth(self) -> bool:
            tok = self.headers.get("X-Worker-Token") or ""
            if not hmac.compare_digest(tok, auth_token):
                self._send_json(401, {"error_code": "UNAUTHORIZED_WORKER_CALL"})
                return False
            return True

        def do_GET(self) -> None:
            if self.path == "/health":
                if not self._check_auth():
                    return
                self._send_json(200, runtime.health())
                return
            self._send_json(404, {"error_code": "NOT_FOUND"})

        def do_POST(self) -> None:
            if not self._check_auth():
                return
            try:
                cl = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                self._send_json(400, {"error_code": "INVALID_CONTENT_LENGTH"})
                return
            if cl <= 0 or cl > MAX_WORKER_BODY_BYTES:
                self._send_json(413, {"error_code": "PAYLOAD_TOO_LARGE"})
                return
            body = self.rfile.read(cl)
            try:
                data = json.loads(body.decode("utf-8"))
            except Exception:
                self._send_json(400, {"error_code": "INVALID_JSON"})
                return

            if self.path == "/shutdown":
                self._send_json(200, {"status": "SHUTTING_DOWN"})
                threading.Thread(target=server_ref[0].shutdown, daemon=True).start()
                return

            if not runtime.semaphore.acquire(blocking=False):
                self._send_json(503, {"error_code": "WORKER_QUEUE_FULL"})
                return
            try:
                if self.path == "/infer/ner":
                    self._send_json(200, runtime.infer_ner(str(data.get("text", ""))))
                elif self.path == "/infer/encode":
                    self._send_json(200, runtime.infer_encode(list(data.get("texts") or [])))
                elif self.path == "/infer/assertion":
                    self._send_json(200, runtime.infer_assertion(list(data.get("items") or [])))
                elif self.path == "/infer/answer":
                    self._send_json(200, runtime.infer_answer(str(data.get("doctor_question", "")), str(data.get("patient_response", ""))))
                else:
                    self._send_json(404, {"error_code": "UNKNOWN_ENDPOINT"})
            except PermissionError as exc:
                self._send_json(403, {"error_code": "LICENSE_FORBIDDEN", "message": str(exc)})
            except Exception as exc:
                self._send_json(500, {"error_code": "WORKER_INFERENCE_ERROR", "message": type(exc).__name__})
            finally:
                runtime.semaphore.release()

    return _Handler


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--license-profile", default="research_only")
    parser.add_argument("--device", default=None)
    parser.add_argument("--ready-file", default=None)
    args = parser.parse_args()

    token = os.environ.get("SYMPAKIN_WORKER_TOKEN") or secrets.token_urlsafe(32)
    runtime = WorkerRuntime(license_profile=args.license_profile, device=args.device)
    srv_ref: list[ThreadingHTTPServer] = []
    handler = make_handler(runtime, token, srv_ref)
    server = ThreadingHTTPServer(("127.0.0.1", args.port), handler)
    srv_ref.append(server)
    actual_port = server.server_address[1]

    if args.ready_file:
        Path(args.ready_file).write_text(
            json.dumps({"port": actual_port, "health": runtime.health()}),
            encoding="utf-8",
        )
    print(f"[NLP-Worker] Listening on 127.0.0.1:{actual_port} state={runtime.state} device={runtime.device_str}", flush=True)
    try:
        server.serve_forever()
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
