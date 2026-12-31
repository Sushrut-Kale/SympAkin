"""Configuration Loader for SympAkin V4.0-B Offline Medical NLP."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import yaml

from nlp.core.exceptions import ConfigurationError

import os as _os_root
ROOT = Path(_os_root.environ.get("SYMPAKIN_ROOT", Path(__file__).resolve().parents[2])).resolve()


@dataclass(frozen=True)
class NLPConfig:
    version: str = "4.0.0-b"
    max_input_chars: int = 8192
    max_tokens: int = 1500
    spelling_min_word_len: int = 5
    spelling_score_threshold: float = 82.0
    spelling_ambiguity_margin: float = 3.0
    clarification_confidence_threshold: float = 0.70
    allowed_license_tiers: tuple[str, ...] = ("unrestricted", "research_only")
    include_research_only_consumer_terms: bool = True
    max_disease_lexicon_index: int = 35000
    max_symptom_lexicon_index: int = 58000
    index_dir: Path = ROOT / "nlp" / "data" / "terminology" / "indexes"
    ddxplus_metadata_path: Path = ROOT / "artifacts" / "cache" / "ddxplus_prepared" / "ddxplus_metadata.json"
    offline_only: bool = True

    def validate(self) -> None:
        if self.max_input_chars <= 0 or self.max_tokens <= 0:
            raise ConfigurationError("max_input_chars and max_tokens must be positive integers.")
        if not (0.0 <= self.clarification_confidence_threshold <= 1.0):
            raise ConfigurationError("clarification_confidence_threshold must lie in [0, 1].")
        if not self.offline_only:
            raise ConfigurationError("offline_only must remain True per permanent architecture policy.")


def load_nlp_config(path: Path | None = None) -> NLPConfig:
    cfg_path = path or (ROOT / "nlp" / "configs" / "v4_0_b_config.yaml")
    if not cfg_path.is_file():
        cfg = NLPConfig()
        cfg.validate()
        return cfg
    raw = yaml.safe_load(cfg_path.read_text(encoding="utf-8")) or {}
    cfg = NLPConfig(
        version=str(raw.get("version", "4.0.0-b")),
        max_input_chars=int(raw.get("max_input_chars", 8192)),
        max_tokens=int(raw.get("max_tokens", 1500)),
        spelling_min_word_len=int(raw.get("spelling_min_word_len", 5)),
        spelling_score_threshold=float(raw.get("spelling_score_threshold", 82.0)),
        spelling_ambiguity_margin=float(raw.get("spelling_ambiguity_margin", 3.0)),
        clarification_confidence_threshold=float(raw.get("clarification_confidence_threshold", 0.70)),
        allowed_license_tiers=tuple(raw.get("allowed_license_tiers", ["unrestricted", "research_only"])),
        include_research_only_consumer_terms=bool(raw.get("include_research_only_consumer_terms", True)),
        max_disease_lexicon_index=int(raw.get("max_disease_lexicon_index", 35000)),
        max_symptom_lexicon_index=int(raw.get("max_symptom_lexicon_index", 58000)),
        index_dir=ROOT / str(raw.get("index_dir", "nlp/data/terminology/indexes")),
        ddxplus_metadata_path=ROOT / str(raw.get("ddxplus_metadata_path", "artifacts/cache/ddxplus_prepared/ddxplus_metadata.json")),
        offline_only=bool(raw.get("offline_only", True)),
    )
    cfg.validate()
    return cfg
