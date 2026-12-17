"""Shared normalization, entity mapping, hashing, and quarantine utilities."""

from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from rapidfuzz import fuzz, process

REPO_ROOT = Path(r"S:\SympAkin\medical_data_repository")
STD_DIR = REPO_ROOT / "04_standardized"
QUARANTINE_DIR = REPO_ROOT / "05_integrated" / "unverified_quarantine"


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def clean_text(val: Any) -> str | None:
    if val is None:
        return None
    s = unicodedata.normalize("NFKC", str(val))
    s = re.sub(r"\s+", " ", s).strip()
    if s == "" or s.lower() in {"nan", "none", "null", "na", "n/a"}:
        return None
    return s


def norm_key(val: str) -> str:
    s = unicodedata.normalize("NFKC", val).lower().strip()
    s = re.sub(r"[^a-z0-9\s]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def make_id(prefix: str, *parts: Any) -> str:
    raw = "|".join(str(p) for p in parts)
    digest = hashlib.sha1(raw.encode("utf-8", errors="replace")).hexdigest()[:16]
    return f"{prefix}_{digest}"


def hash_record(obj: Any) -> str:
    raw = json.dumps(obj, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(raw.encode("utf-8", errors="replace")).hexdigest()[:24]


class EntityMapper:
    """Staged entity mapper using official MONDO/DOID/HPO/SYMP/ICD-10-CM terminologies."""

    def __init__(self, lookup_path: Path | None = None) -> None:
        path = lookup_path or (STD_DIR / "medical_terminology" / "terminology_lookup.json")
        if path.exists():
            data = json.loads(path.read_text(encoding="utf-8"))
        else:
            data = {"disease_by_norm_name": {}, "symptom_by_norm_name": {}, "icd10_descriptions": {}}

        self.disease_map: dict[str, dict[str, str]] = data.get("disease_by_norm_name", {})
        self.symptom_map: dict[str, dict[str, str]] = data.get("symptom_by_norm_name", {})
        self.icd10_desc: dict[str, str] = data.get("icd10_descriptions", {})
        self._disease_keys = list(self.disease_map.keys())
        self._symptom_keys = list(self.symptom_map.keys())
        self._cache_d: dict[str, tuple[dict[str, str] | None, float, str]] = {}
        self._cache_s: dict[str, tuple[dict[str, str] | None, float, str]] = {}

    def map_disease(self, term: str | None, icd10: str | None = None, fuzzy: bool = False) -> tuple[dict[str, str] | None, float, str]:
        if icd10:
            code = str(icd10).strip().upper().replace(".", "")
            if code in self.icd10_desc:
                return (
                    {
                        "disease_id": f"ICD10CM:{code}",
                        "canonical_name": self.icd10_desc[code],
                        "ICD10_code": code,
                    },
                    1.0,
                    "EXISTING_ICD10_CODE",
                )
        if not term:
            return None, 0.0, "UNRESOLVED"
        k = norm_key(term)
        if not k:
            return None, 0.0, "UNRESOLVED"
        if k in self._cache_d:
            return self._cache_d[k]

        if k in self.disease_map:
            res = (self.disease_map[k], 1.0, "EXACT_OR_SYNONYM_MATCH")
            self._cache_d[k] = res
            return res

        if fuzzy and len(k) >= 5 and self._disease_keys:
            hit = process.extractOne(k, self._disease_keys, scorer=fuzz.token_sort_ratio, score_cutoff=92)
            if hit:
                res = (self.disease_map[hit[0]], round(hit[1] / 100.0, 3), "FUZZY_CANDIDATE_NEEDS_REVIEW")
                self._cache_d[k] = res
                return res

        res = (None, 0.0, "UNRESOLVED")
        self._cache_d[k] = res
        return res

    def map_symptom(self, term: str | None, fuzzy: bool = False) -> tuple[dict[str, str] | None, float, str]:
        if not term:
            return None, 0.0, "UNRESOLVED"
        k = norm_key(term)
        if not k:
            return None, 0.0, "UNRESOLVED"
        if k in self._cache_s:
            return self._cache_s[k]

        if k in self.symptom_map:
            res = (self.symptom_map[k], 1.0, "EXACT_OR_SYNONYM_MATCH")
            self._cache_s[k] = res
            return res

        if fuzzy and len(k) >= 5 and self._symptom_keys:
            hit = process.extractOne(k, self._symptom_keys, scorer=fuzz.token_sort_ratio, score_cutoff=92)
            if hit:
                res = (self.symptom_map[hit[0]], round(hit[1] / 100.0, 3), "FUZZY_CANDIDATE_NEEDS_REVIEW")
                self._cache_s[k] = res
                return res

        res = (None, 0.0, "UNRESOLVED")
        self._cache_s[k] = res
        return res
