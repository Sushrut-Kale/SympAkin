"""Self-contained synthetic demonstration model for Cloud Lite (zero restricted medical datasets).

This module deliberately contains ONLY a tiny, freshly authored synthetic Bayesian example
covering 8 illustrative research scenarios and 12 binary symptoms so public Cloud Lite never
redistributes restricted datasets or implies full clinical diagnostic coverage.
"""

from __future__ import annotations

import math
import re
from typing import Any

import numpy as np

DEMO_VERSION = "9.2.1-cloud-lite-demo"

DEMO_CONDITIONS: list[dict[str, str]] = [
    {"id": "DEMO_URI", "name": "Synthetic Upper Respiratory Pattern"},
    {"id": "DEMO_FLU", "name": "Synthetic Influenza-Like Pattern"},
    {"id": "DEMO_ALLERGY", "name": "Synthetic Allergic Rhinitis Pattern"},
    {"id": "DEMO_MIGRAINE", "name": "Synthetic Migraine-Like Pattern"},
    {"id": "DEMO_GASTRO", "name": "Synthetic Gastroenteritis-Like Pattern"},
    {"id": "DEMO_BRONCH", "name": "Synthetic Acute Bronchitis-Like Pattern"},
    {"id": "DEMO_SINUS", "name": "Synthetic Sinus Congestion Pattern"},
    {"id": "DEMO_TENSION", "name": "Synthetic Tension Headache Pattern"},
]

DEMO_SYMPTOMS: list[dict[str, Any]] = [
    {"id": "S_FEVER", "label": "Fever or elevated temperature", "question": "Have you noticed a fever or elevated temperature?", "terms": ["fever", "temperature", "febrile", "chills", "bukhar", "taap"]},
    {"id": "S_COUGH", "label": "Cough", "question": "Do you have a cough?", "terms": ["cough", "coughing", "khansi", "khokla"]},
    {"id": "S_SORE_THROAT", "label": "Sore throat", "question": "Do you have a sore or scratchy throat?", "terms": ["sore throat", "throat pain", "scratchy throat"]},
    {"id": "S_RUNNY_NOSE", "label": "Runny or stuffy nose", "question": "Do you have a runny or blocked nose?", "terms": ["runny nose", "stuffy nose", "nasal congestion", "congestion", "blocked nose"]},
    {"id": "S_SNEEZING", "label": "Frequent sneezing", "question": "Have you been sneezing frequently?", "terms": ["sneezing", "sneeze"]},
    {"id": "S_ITCHY_EYES", "label": "Itchy or watery eyes", "question": "Are your eyes itchy or watery?", "terms": ["itchy eyes", "watery eyes"]},
    {"id": "S_HEADACHE", "label": "Headache", "question": "Are you experiencing a headache?", "terms": ["headache", "head pain", "migraine", "sar dard", "dokhedukhi"]},
    {"id": "S_PHOTOPHOBIA", "label": "Sensitivity to light", "question": "Does bright light worsen your discomfort?", "terms": ["light sensitivity", "sensitive to light", "photophobia"]},
    {"id": "S_NAUSEA", "label": "Nausea", "question": "Do you feel nauseated or sick to your stomach?", "terms": ["nausea", "nauseated", "queasy"]},
    {"id": "S_DIARRHEA", "label": "Loose stools", "question": "Have you had loose stools or diarrhea?", "terms": ["diarrhea", "loose stools", "stomach upset"]},
    {"id": "S_FATIGUE", "label": "Fatigue or body aches", "question": "Do you feel unusually tired or have body aches?", "terms": ["fatigue", "tired", "body ache", "body aches", "weakness"]},
    {"id": "S_FACIAL_PRESSURE", "label": "Sinus or facial pressure", "question": "Do you feel pressure around your cheeks or forehead?", "terms": ["facial pressure", "sinus pressure", "forehead pressure"]},
]

# Shape: (n_symptoms, n_conditions) — purely illustrative synthetic likelihoods P(symptom | condition)
DEMO_LIKELIHOODS = np.array([
    # URI   FLU   ALLG  MIGR  GAST  BRNC  SINS  TENS
    [0.55, 0.88, 0.05, 0.04, 0.45, 0.35, 0.30, 0.03],  # S_FEVER
    [0.78, 0.72, 0.25, 0.03, 0.05, 0.90, 0.38, 0.03],  # S_COUGH
    [0.75, 0.55, 0.30, 0.03, 0.05, 0.35, 0.32, 0.05],  # S_SORE_THROAT
    [0.80, 0.48, 0.85, 0.05, 0.04, 0.30, 0.82, 0.04],  # S_RUNNY_NOSE
    [0.55, 0.22, 0.92, 0.04, 0.02, 0.15, 0.35, 0.02],  # S_SNEEZING
    [0.12, 0.08, 0.88, 0.10, 0.02, 0.05, 0.18, 0.04],  # S_ITCHY_EYES
    [0.35, 0.75, 0.28, 0.95, 0.20, 0.25, 0.72, 0.94],  # S_HEADACHE
    [0.05, 0.15, 0.06, 0.88, 0.04, 0.03, 0.10, 0.18],  # S_PHOTOPHOBIA
    [0.08, 0.25, 0.03, 0.70, 0.88, 0.08, 0.08, 0.10],  # S_NAUSEA
    [0.05, 0.12, 0.02, 0.05, 0.85, 0.04, 0.03, 0.02],  # S_DIARRHEA
    [0.45, 0.90, 0.25, 0.40, 0.60, 0.55, 0.38, 0.35],  # S_FATIGUE
    [0.25, 0.18, 0.30, 0.22, 0.03, 0.12, 0.92, 0.18],  # S_FACIAL_PRESSURE
], dtype=np.float64)

DEMO_SYMPTOM_BY_ID = {s["id"]: (idx, s) for idx, s in enumerate(DEMO_SYMPTOMS)}
LOG_PRIOR = np.full(len(DEMO_CONDITIONS), -math.log(len(DEMO_CONDITIONS)), dtype=np.float64)

PREDEFINED_SCENARIOS: list[dict[str, str]] = [
    {
        "id": "demo_respiratory",
        "title": "Fever without cough",
        "input": "I have fever and sore throat but no cough.",
        "note": "Tests contrastive negation staging into separate reviewable proposals.",
    },
    {
        "id": "demo_allergy",
        "title": "Seasonal allergy cues",
        "input": "I have sneezing and itchy eyes with runny nose.",
        "note": "Synthetic pattern illustrating non-febrile differentiation.",
    },
    {
        "id": "demo_headache",
        "title": "Headache and uncertainty",
        "input": "I have a headache and nausea, not sure about fever.",
        "note": "Demonstrates UNCERTAIN distinct from ABSENT.",
    },
    {
        "id": "demo_safety",
        "title": "Urgent red-flag cue",
        "input": "I have crushing chest pain and trouble breathing right now.",
        "note": "Demonstrates safety screening interrupting normal questioning.",
    },
]

_SAFETY_PATTERNS = (
    r"crushing\s+chest\s+pain",
    r"chest\s+pain.{0,25}(breath|breathing|sweat|arm)",
    r"trouble\s+breathing",
    r"unable\s+to\s+breathe",
    r"cannot\s+breathe",
    r"severe\s+bleeding",
    r"unconscious",
    r"stroke",
    r"suicid",
)

_NEG_PREFIX = re.compile(r"\b(no|not|without|never|deny|denies|denied)\b\s+(?:\w+\s+){0,2}$")
_UNC_PREFIX = re.compile(r"\b(not\s+sure|unsure|maybe|possibly|don'?t\s+know|uncertain)\b\s*(?:about|whether|if)?\s*(?:\w+\s+){0,3}$")
_HIST_CUE = re.compile(r"\b(last\s+year|years?\s+ago|used\s+to|previously|in\s+20\d\d)\b")
_FAMILY_CUE = re.compile(r"\b(my\s+(?:father|mother|brother|sister|dad|mom|uncle|aunt|grandmother|grandfather|parent))\b")


def screen_safety(text: str) -> dict[str, Any]:
    low = text.lower()
    matched = [pat for pat in _SAFETY_PATTERNS if re.search(pat, low)]
    if matched:
        return {
            "triggered": True,
            "severity": "URGENT",
            "message": "Urgent symptom cue detected in this synthetic demonstration. In a real emergency, contact local emergency services immediately.",
        }
    return {"triggered": False, "severity": "NONE", "message": None}


def extract_demo_proposals(text: str) -> tuple[list[dict[str, str]], list[str]]:
    """Bounded deterministic clause-aware symptom proposal extractor (confirmation-first)."""
    clauses = re.split(r"[,;.]|\b(?:but|however|although|while|except)\b", text.lower())
    seen: dict[str, dict[str, str]] = {}
    notes: list[str] = []

    for raw_clause in clauses:
        clause = raw_clause.strip()
        if not clause:
            continue
        if _FAMILY_CUE.search(clause):
            notes.append("Ignored family-history clause for current-patient findings.")
            continue
        if _HIST_CUE.search(clause):
            notes.append("Ignored remote historical clause for current-patient findings.")
            continue
        for sym in DEMO_SYMPTOMS:
            for term in sorted(sym["terms"], key=len, reverse=True):
                m = re.search(r"\b" + re.escape(term) + r"\b", clause)
                if not m:
                    continue
                prefix = clause[: m.start()]
                if _UNC_PREFIX.search(prefix):
                    assertion = "UNCERTAIN"
                elif _NEG_PREFIX.search(prefix):
                    assertion = "ABSENT"
                else:
                    assertion = "PRESENT"
                seen[sym["id"]] = {
                    "evidence_id": sym["id"],
                    "label": sym["label"],
                    "proposed_assertion": assertion,
                    "source_phrase": m.group(0),
                }
                break
    return list(seen.values()), notes


def compute_posterior(confirmed: dict[str, str]) -> np.ndarray:
    """Log-space normalized Bayesian posterior over synthetic demo conditions."""
    ll = LOG_PRIOR.copy()
    for eid, status in confirmed.items():
        if eid not in DEMO_SYMPTOM_BY_ID:
            continue
        idx, _ = DEMO_SYMPTOM_BY_ID[eid]
        p = np.clip(DEMO_LIKELIHOODS[idx], 1e-4, 1.0 - 1e-4)
        if status == "PRESENT":
            ll = ll + np.log(p)
        elif status == "ABSENT":
            ll = ll + np.log(1.0 - p)
        # UNCERTAIN and UNKNOWN leave likelihood unchanged intentionally
    ll = ll - np.max(ll)
    probs = np.exp(ll)
    return probs / np.sum(probs)


def entropy_bits(probs: np.ndarray) -> float:
    p = np.clip(probs, 1e-12, 1.0)
    return float(-np.sum(probs * np.log2(p)))


def select_next_demo_question(probs: np.ndarray, asked_or_confirmed: set[str]) -> dict[str, Any] | None:
    """Select next synthetic question maximizing expected information gain (bits)."""
    h_cur = entropy_bits(probs)
    best: dict[str, Any] | None = None
    best_eig = 0.01
    for idx, sym in enumerate(DEMO_SYMPTOMS):
        if sym["id"] in asked_or_confirmed:
            continue
        p_yes_given_d = np.clip(DEMO_LIKELIHOODS[idx], 1e-4, 1.0 - 1e-4)
        p_yes = float(np.sum(probs * p_yes_given_d))
        p_no = 1.0 - p_yes

        post_yes = probs * p_yes_given_d
        post_yes = post_yes / max(np.sum(post_yes), 1e-12)
        post_no = probs * (1.0 - p_yes_given_d)
        post_no = post_no / max(np.sum(post_no), 1e-12)

        eig = h_cur - (p_yes * entropy_bits(post_yes) + p_no * entropy_bits(post_no))
        if eig > best_eig:
            best_eig = eig
            best = {
                "evidence_id": sym["id"],
                "question_text": sym["question"],
                "question_type": "B",
                "options": ["PRESENT", "ABSENT", "UNKNOWN", "UNCERTAIN"],
                "expected_information_gain_bits": round(float(eig), 4),
                "reason": "Highest expected reduction in synthetic pattern uncertainty.",
            }
    return best
