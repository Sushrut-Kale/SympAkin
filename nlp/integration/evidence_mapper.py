"""Stage 23: Explicit Mapping Between Canonical NLP Concepts & Backend DDXPlus Evidence Schemas."""

from __future__ import annotations

from typing import Any

from nlp.core.schemas import ExtractedObservation
from nlp.entity_recognition.trie_matcher import LocalTerminologyIndex

# Verified 1:1 concept mappings into the 49-pathology DDXPlus 223-evidence backend.
# Unsupported concepts NEVER get forced into unrelated E_* codes!
CANONICAL_TO_DDXPLUS: dict[str, tuple[str, str | None]] = {
    "HP:0001945": ("E_91", None),    # Fever / Pyrexia
    "HP:0012735": ("E_201", None),   # Cough
    "HP:0002094": ("E_66", None),    # Shortness of breath / Dyspnea
    "HP:0100749": ("E_55", "V_101"), # Chest pain -> E_55 chest V_101 (+ companion E_53 pain)
    "HP:0002315": ("E_53", None),    # Headache -> general pain presence E_53
    "HP:0002027": ("E_55", "V_187"), # Abdominal / stomach pain -> E_55 belly V_187 (+ companion E_53 pain)
    "DDXPLUS:SHOULDER_PAIN": ("E_53", None),
    "CURATED:REGIONAL_PAIN": ("E_53", None),
    "HP:0002018": ("E_148", None),   # Nausea
    "HP:0002013": ("E_148", None),   # Vomiting
    "HP:0002014": ("E_51", None),    # Diarrhea (E_51: diarrhea / stool frequency)
    "HP:0033050": ("E_97", None),    # Sore throat (E_97: sore throat)
    "HP:0012378": ("E_88", None),    # Fatigue
    "HP:0002321": ("E_76", None),    # Dizziness (E_76: slightly dizzy/lightheaded)
    "HP:0031417": ("E_181", None),   # Runny nose (E_181: nasal congestion / clear runny nose)
    "HP:0001742": ("E_181", None),   # Nasal congestion (E_181)
    "HP:0030828": ("E_214", None),   # Wheezing (E_214: wheezing sound on exhale)
    "HP:0001962": ("E_155", None),   # Palpitations (E_155: heart racing / palpitations)
    "HP:0000988": ("E_129", None),   # Skin rash
    "HP:0025143": ("E_94", None),    # Chills (E_94: chills or shivers)
}

SURFACE_TO_DDXPLUS: dict[str, tuple[str, str | None]] = {
    "chest pain": ("E_55", "V_101"),
    "headache": ("E_53", None),
    "fever": ("E_91", None),
    "cough": ("E_201", None),
    "coughing": ("E_201", None),
    "shortness of breath": ("E_66", None),
    "difficulty breathing": ("E_66", None),
    "short of breath": ("E_66", None),
    "trouble breathing": ("E_66", None),
    "breathe normally": ("E_66", None),
    "nausea": ("E_148", None),
    "vomiting": ("E_148", None),
    "diarrhea": ("E_51", None),
    "sore throat": ("E_97", None),
    "throat hurts": ("E_97", None),
    "fatigue": ("E_88", None),
    "dizziness": ("E_76", None),
    "nasal congestion": ("E_181", None),
    "nose is blocked": ("E_181", None),
    "blocked nose": ("E_181", None),
    "runny nose": ("E_181", None),
    "wheezing": ("E_214", None),
    "palpitations": ("E_155", None),
    "chills": ("E_94", None),
    "heartburn": ("E_173", None),
    "muscle pain": ("E_144", None),
    "sweating": ("E_50", None),
    "swelling": ("E_151", None),
    "rash": ("E_129", None),
    "skin rash": ("E_129", None),
    "abdominal pain": ("E_55", "V_187"),
    "stomach pain": ("E_55", "V_187"),
    "epigastric pain": ("E_55", "V_197"),
    "forehead pain": ("E_55", "V_89"),
    "right shoulder pain": ("E_55", "V_194"),
    "left shoulder pain": ("E_55", "V_195"),
    "shoulder hurts": ("E_53", None),
}


def map_observation_to_backend(obs: ExtractedObservation, index: LocalTerminologyIndex) -> ExtractedObservation:
    """Assign SUPPORTED / AMBIGUOUS / CLARIFICATION_REQUIRED / UNSUPPORTED / NOT_APPLICABLE cleanly."""
    if obs.clarification_required:
        obs.mapping_status = "CLARIFICATION_REQUIRED"
        return obs

    # Family history, other person, hypothetical, or direct disease diagnosis mentions do NOT map to active symptom inference!
    if obs.experiencer != "PATIENT" or obs.temporality == "HYPOTHETICAL" or obs.entity_type in ("DISEASE", "MEDICATION", "MEDICAL_PROCEDURE"):
        obs.mapping_status = "NOT_APPLICABLE"
        return obs

    if obs.temporality == "HISTORICAL" and obs.assertion == "PRESENT":
        # Preserved as historical; does NOT become active current symptom inference blindly
        obs.mapping_status = "NOT_APPLICABLE"
        return obs

    ev_id: str | None = None
    val_code: str | None = None

    cid = obs.canonical_id or ""
    if cid.startswith("E_") and cid in index.ddxplus_evidence_questions:
        ev_id = cid
    elif cid in CANONICAL_TO_DDXPLUS:
        cand_eid, cand_v = CANONICAL_TO_DDXPLUS[cid]
        if cand_eid in index.ddxplus_evidence_questions:
            ev_id, val_code = cand_eid, cand_v
    elif obs.normalized_text.lower() in SURFACE_TO_DDXPLUS:
        cand_eid, cand_v = SURFACE_TO_DDXPLUS[obs.normalized_text.lower()]
        if cand_eid in index.ddxplus_evidence_questions:
            ev_id, val_code = cand_eid, cand_v
    elif (obs.canonical_name or "").strip().lower() in SURFACE_TO_DDXPLUS:
        cand_eid, cand_v = SURFACE_TO_DDXPLUS[(obs.canonical_name or "").strip().lower()]
        if cand_eid in index.ddxplus_evidence_questions:
            ev_id, val_code = cand_eid, cand_v
    else:
        # Strip leading conjunctions / severity-temporal modifiers ("and cough" -> "cough", "severe headache" -> "headache")
        import re as _re
        clean_conj = _re.sub(r"^(?:and|or|plus|with|also)\s+", "", obs.normalized_text.lower()).strip()
        if clean_conj in SURFACE_TO_DDXPLUS:
            cand_eid, cand_v = SURFACE_TO_DDXPLUS[clean_conj]
            if cand_eid in index.ddxplus_evidence_questions:
                ev_id, val_code = cand_eid, cand_v
        else:
            base_surf = _re.sub(r"^(?:severe|mild|moderate|acute|chronic|sudden|bad)\s+", "", clean_conj).strip()
            if base_surf in SURFACE_TO_DDXPLUS:
                cand_eid, cand_v = SURFACE_TO_DDXPLUS[base_surf]
                if cand_eid in index.ddxplus_evidence_questions:
                    ev_id, val_code = cand_eid, cand_v

    if ev_id is not None:
        # Verify val_code against actual DDXPlus possible_values if set
        if val_code is not None:
            poss = [str(x) for x in (index.ddxplus_evidence_questions[ev_id].get("possible_values") or [])]
            if poss and val_code not in poss:
                val_code = None
        obs.backend_evidence_id = ev_id
        obs.mapped_value_code = val_code
        obs.mapping_status = "SUPPORTED"
    else:
        obs.mapping_status = "UNSUPPORTED"

    return obs
