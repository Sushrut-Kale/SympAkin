"""Phase 7 Terminology Resolver: Maps free-text complaints/symptoms to DDXPlus & HPO/SYMP identifiers."""

from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Any

import duckdb
from rapidfuzz import fuzz, process

from backend.app.core.exceptions import RepositoryUnavailableError

import os as _os_root
ROOT = Path(_os_root.environ.get("SYMPAKIN_ROOT", Path(__file__).resolve().parents[3])).resolve()
DATA_REPO = ROOT / "medical_data_repository"


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9\s]", " ", text.lower())).strip()


# Curated synonym aliases for common layperson initial complaints -> DDXPlus evidence IDs (mapped to official DDXPlus E_* items)
COMMON_DDXPLUS_ALIASES: dict[str, str] = {
    "fever": "E_91",
    "high fever": "E_91",
    "cough": "E_201",
    "shortness of breath": "E_66",
    "difficulty breathing": "E_66",
    "dyspnea": "E_66",
    "chest pain": "E_53",
    "pain": "E_53",
    "headache": "E_53",
    "sore throat": "E_97",
    "fatigue": "E_88",
    "tiredness": "E_88",
    "nausea": "E_148",
    "vomiting": "E_148",
    "diarrhea": "E_51",
    "rash": "E_129",
    "skin rash": "E_129",
    "itching": "E_136",
    "dizziness": "E_76",
    "runny nose": "E_181",
    "nasal congestion": "E_181",
    "wheezing": "E_214",
    "palpitations": "E_155",
    "heart racing": "E_155",
    "swelling": "E_151",
    "chills": "E_94",
    "muscle pain": "E_144",
    "heartburn": "E_173",
    "joint pain": "E_53",
    "abdominal pain": "E_53",
}


class TerminologyResolver:
    """Preserves ambiguous terminology matches across DDXPlus and research-tier ontology tables."""

    def __init__(self, metadata_path: Path) -> None:
        meta = json.loads(metadata_path.read_text(encoding="utf-8"))
        self.evidence_questions: dict[str, dict[str, Any]] = meta["evidence_questions"]
        self._q_texts: dict[str, str] = {
            eid: _norm(str(obj.get("question_en") or eid))
            for eid, obj in self.evidence_questions.items()
        }
        self._ont_sym_path = (DATA_REPO / "04_standardized" / "medical_terminology" / "ontology_symptoms.parquet").as_posix()

    def resolve_ddxplus_evidence(self, query: str, top_k: int = 3) -> list[dict[str, Any]]:
        """Map a symptom string or E_* code to DDXPlus evidence IDs, returning multiple candidates if ambiguous."""
        q_clean = query.strip()
        if q_clean in self.evidence_questions:
            return [
                {
                    "evidence_id": q_clean,
                    "question_en": self.evidence_questions[q_clean].get("question_en"),
                    "match_method": "EXACT_ID",
                    "confidence": 1.0,
                }
            ]
        qn = _norm(q_clean)
        if not qn:
            return []

        if qn in COMMON_DDXPLUS_ALIASES:
            eid = COMMON_DDXPLUS_ALIASES[qn]
            if eid in self.evidence_questions:
                return [
                    {
                        "evidence_id": eid,
                        "question_en": self.evidence_questions[eid].get("question_en"),
                        "match_method": "CURATED_ALIAS",
                        "confidence": 0.95,
                    }
                ]

        # Fuzzy match against DDXPlus authored question phrasing
        choices = list(self._q_texts.items())
        scored = process.extract(
            qn,
            {eid: qt for eid, qt in choices},
            scorer=fuzz.token_set_ratio,
            limit=top_k,
        )
        matches = []
        for _, score, eid in scored:
            if score >= 65.0:
                matches.append(
                    {
                        "evidence_id": eid,
                        "question_en": self.evidence_questions[eid].get("question_en"),
                        "match_method": "FUZZY_QUESTION_MATCH",
                        "confidence": round(float(score) / 100.0, 3),
                    }
                )
        return matches

    @lru_cache(maxsize=512)
    def resolve_ontology_symptoms(self, query: str, limit: int = 5) -> list[dict[str, Any]]:
        """Lazy DuckDB lookup into standardized HPO/SYMP ontology terms (no bulk RAM load)."""
        qn = _norm(query)
        if not qn or len(qn) < 2:
            return []
        con = None
        try:
            con = duckdb.connect()
            rows = con.execute(
                f"""
                SELECT symptom_id, canonical_name, HPO_id
                FROM read_parquet('{self._ont_sym_path}')
                WHERE lower(canonical_name) LIKE '%' || ? || '%'
                ORDER BY length(canonical_name) ASC
                LIMIT ?
                """,
                [qn, limit],
            ).fetchall()
            return [
                {"symptom_id": str(r[0]), "canonical_name": str(r[1]), "hpo_id": r[2]}
                for r in rows
            ]
        except (duckdb.Error, OSError) as exc:
            raise RepositoryUnavailableError(f"Ontology lookup failed: {type(exc).__name__}") from exc
        finally:
            if con is not None:
                con.close()
