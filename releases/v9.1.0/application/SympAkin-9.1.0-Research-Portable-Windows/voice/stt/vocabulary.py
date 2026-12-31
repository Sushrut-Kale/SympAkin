from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Any

ROOT = Path(r"S:\SympAkin")
TERM_DIR = ROOT / "nlp" / "data" / "terminology"
DDX_META = ROOT / "artifacts" / "models" / "ddxplus_bayesian_eig_v3" / "ddxplus_metadata.json"

CRITICAL_NEGATIONS = frozenset({"no", "not", "never", "denies", "deny", "without", "absent", "none"})
CRITICAL_LATERALITY = frozenset({"left", "right", "bilateral", "both"})
CRITICAL_SEVERITY = frozenset({"mild", "moderate", "severe", "crushing", "sharp", "dull", "burning"})
CRITICAL_TEMPORAL = frozenset({"today", "yesterday", "ago", "since", "days", "weeks", "months", "hours", "previous", "history"})

# Symptom-only prompt bias phrase (strictly avoids disease diagnosis labels)
SYMPTOM_BIAS_PROMPT = (
    "Patient symptom description: chest pain, chest pressure, shortness of breath, "
    "wheezing, fever, cough, headache, nausea, dizziness, fatigue, left, right, "
    "mild, moderate, severe, no fever, not experiencing, days ago, weeks."
)


@lru_cache(maxsize=1)
def load_medical_speech_glossary() -> dict[str, Any]:
    """Load verified consumer/symptom/anatomy terms strictly without introducing diagnosis biases."""
    symptom_terms: set[str] = set()
    anatomy_terms: set[str] = set()
    abbreviations: dict[str, str] = {}

    if DDX_META.is_file():
        meta = json.loads(DDX_META.read_text(encoding="utf-8"))
        for info in meta.get("evidence_questions", {}).values():
            q_en = str(info.get("question_en") or "").strip()
            if q_en:
                for w in re.findall(r"[A-Za-z][A-Za-z\-']{2,}", q_en.lower()):
                    if w not in {"have", "your", "with", "that", "this", "from", "does", "were"}:
                        symptom_terms.add(w)

    try:
        import pyarrow.parquet as pq  # optional in .venv_voice; fall back to duckdb in .venv if absent
    except Exception:
        pq = None

    if pq is not None:
        for fn, target in (("symptom_lexicon.parquet", symptom_terms), ("anatomy_lexicon.parquet", anatomy_terms)):
            fp = TERM_DIR / fn
            if fp.is_file():
                tbl = pq.read_table(fp, columns=["canonical_name"] if "canonical_name" in pq.read_schema(fp).names else None)
                col_name = tbl.column_names[0]
                for val in tbl[col_name].to_pylist()[:5000]:
                    if isinstance(val, str) and 2 < len(val) < 40:
                        target.add(val.lower().strip())

    # Guaranteed core symptom & anatomical descriptors
    symptom_terms.update({
        "chest pain", "chest pressure", "shortness of breath", "difficulty breathing",
        "wheezing", "fever", "cough", "headache", "nausea", "vomiting", "diarrhea",
        "palpitations", "dizziness", "sore throat", "runny nose", "rash", "swelling",
        "numbness", "tingling", "fatigue", "abdominal pain",
    })
    anatomy_terms.update({
        "left knee", "right knee", "left shoulder", "right shoulder", "left arm", "right arm",
        "upper chest", "lower abdomen", "lower back", "forehead", "throat", "ankle",
    })
    abbreviations.update({
        "sob": "shortness of breath",
        "bp": "blood pressure",
        "hr": "heart rate",
        "bpm": "beats per minute",
        "mg": "milligrams",
    })
    return {
        "symptom_terms": sorted(symptom_terms),
        "anatomy_terms": sorted(anatomy_terms),
        "abbreviations": abbreviations,
        "bias_prompt": SYMPTOM_BIAS_PROMPT,
    }


def extract_critical_medical_facets(text: str) -> dict[str, list[str]]:
    """Extract critical medical qualifiers from text for concept/negation/laterality/numeric auditing."""
    low = (text or "").lower()
    tokens = re.findall(r"[a-z0-9]+(?:\.[0-9]+)?", low)
    tok_set = set(tokens)
    numbers = re.findall(r"\b\d+(?:\.\d+)?\b", low)
    word_nums = [w for w in tokens if w in {"one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten"}]
    durations = re.findall(r"\b(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten)\s+(?:hour|hours|day|days|week|weeks|month|months|year|years)\b", low)
    concepts = [
        phrase
        for phrase in (
            "chest pain", "chest pressure", "wheezing", "difficulty breathing", "shortness of breath",
            "fever", "headache", "cough", "rash", "dizziness", "nausea", "swelling",
            "knee", "shoulder", "abdomen", "back", "throat", "ankle",
        )
        if phrase in low
    ]
    return {
        "negations": sorted(tok_set & CRITICAL_NEGATIONS),
        "laterality": sorted(tok_set & CRITICAL_LATERALITY),
        "severity": sorted(tok_set & CRITICAL_SEVERITY),
        "numbers": numbers + word_nums,
        "durations": durations,
        "concepts": sorted(concepts),
    }
