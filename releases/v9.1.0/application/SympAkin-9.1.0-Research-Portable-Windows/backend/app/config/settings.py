"""Central configuration loader from configs/v3_config.yaml and environment variables (zero hardcoded secrets)."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

import yaml

from backend.app.config.paths import get_runtime_data_dir, get_sympakin_root

ROOT = get_sympakin_root()


@dataclass(frozen=True)
class Settings:
    env: str
    dataset_snapshot_version: str
    model_dir: Path
    session_db_path: Path
    session_ttl_seconds: int
    default_max_questions: int
    min_eig_threshold: float
    entropy_abstention_threshold: float
    confidence_abstention_threshold: float
    max_body_bytes: int
    rate_limit_per_minute: int
    allowed_origins: tuple[str, ...]
    admin_key: str | None
    nlp_license_profile: str = "research_only"
    nlp_worker_url: str | None = None
    nlp_worker_token: str | None = None
    nlp_auto_spawn_worker: bool = False
    voice_worker_url: str | None = None
    voice_worker_token: str | None = None
    voice_auto_spawn_worker: bool = False
    max_voice_body_bytes: int = 15 * 1024 * 1024


def load_settings(config_path: Path | None = None) -> Settings:
    cfg_p = config_path or (ROOT / "configs" / "v3_config.yaml")
    raw = yaml.safe_load(cfg_p.read_text(encoding="utf-8")) if cfg_p.exists() else {}
    q_cfg = raw.get("questioning", {})
    b_cfg = raw.get("backend", {})

    db_env = os.environ.get("SYMPAKIN_SESSION_DB_PATH")
    if db_env:
        db_path = Path(db_env) if Path(db_env).is_absolute() else (ROOT / db_env)
    elif os.environ.get("SYMPAKIN_DATA_DIR"):
        db_path = get_runtime_data_dir() / "sessions" / "sympakin_sessions.db"
    else:
        rel_db = str(b_cfg.get("session_db_path", "artifacts/sessions/sympakin_sessions.db"))
        db_path = Path(rel_db) if Path(rel_db).is_absolute() else (ROOT / rel_db)

    origins_raw = os.environ.get(
        "SYMPAKIN_ALLOWED_ORIGINS",
        "http://127.0.0.1:3000,http://localhost:3000,http://127.0.0.1:5173,http://localhost:5173,http://127.0.0.1:4173,http://localhost:4173",
    )
    origins = tuple(o.strip() for o in origins_raw.split(",") if o.strip())

    return Settings(
        env=os.environ.get("SYMPAKIN_ENV", "research_dev"),
        dataset_snapshot_version=str(raw.get("dataset_snapshot_version", "V2_FROZEN_2026_12_24")),
        model_dir=ROOT / "artifacts" / "models" / "ddxplus_bayesian_eig_v3",
        session_db_path=db_path,
        session_ttl_seconds=int(os.environ.get("SYMPAKIN_SESSION_TTL_SECONDS", b_cfg.get("session_ttl_seconds", 3600))),
        default_max_questions=int(q_cfg.get("default_max_questions", 20)),
        min_eig_threshold=float(q_cfg.get("min_eig_threshold", 0.015)),
        entropy_abstention_threshold=float(q_cfg.get("entropy_abstention_threshold", 2.8)),
        confidence_abstention_threshold=float(q_cfg.get("confidence_abstention_threshold", 0.25)),
        max_body_bytes=int(b_cfg.get("max_body_bytes", 65536)),
        rate_limit_per_minute=int(os.environ.get("SYMPAKIN_RATE_LIMIT_PER_MIN", b_cfg.get("rate_limit_per_minute", 120))),
        allowed_origins=origins,
        admin_key=os.environ.get("SYMPAKIN_ADMIN_KEY") or None,
        nlp_license_profile=os.environ.get("SYMPAKIN_NLP_LICENSE_PROFILE", "research_only"),
        nlp_worker_url=os.environ.get("SYMPAKIN_NLP_WORKER_URL") or None,
        nlp_worker_token=os.environ.get("SYMPAKIN_NLP_WORKER_TOKEN") or None,
        nlp_auto_spawn_worker=os.environ.get("SYMPAKIN_NLP_AUTO_SPAWN", "0") == "1",
        voice_worker_url=os.environ.get("SYMPAKIN_VOICE_WORKER_URL") or None,
        voice_worker_token=os.environ.get("SYMPAKIN_VOICE_WORKER_TOKEN") or None,
        voice_auto_spawn_worker=os.environ.get("SYMPAKIN_VOICE_AUTO_SPAWN", "0") == "1",
        max_voice_body_bytes=int(os.environ.get("SYMPAKIN_MAX_VOICE_BODY_BYTES", 15 * 1024 * 1024)),
    )
