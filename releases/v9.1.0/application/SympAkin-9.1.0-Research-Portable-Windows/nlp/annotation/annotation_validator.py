"""Stage 10: Programmatic Validator for NLP Annotation Offsets, Labels & Provenance."""

from __future__ import annotations

from typing import Any

VALID_ENTITY_LABELS = frozenset({
    "SYMPTOM", "CLINICAL_SIGN", "DISEASE", "MEDICATION", "ALLERGY",
    "ANATOMY", "CLINICAL_MEASUREMENT", "MEDICAL_PROCEDURE", "RISK_FACTOR",
})
VALID_ASSERTIONS = frozenset({"PRESENT", "ABSENT", "UNCERTAIN", "UNKNOWN", "NOT_ASKED", "NOT_APPLICABLE"})
VALID_TEMPORALITY = frozenset({"CURRENT", "HISTORICAL", "FUTURE", "HYPOTHETICAL", "UNKNOWN"})
VALID_EXPERIENCER = frozenset({"PATIENT", "FAMILY_MEMBER", "OTHER_PERSON", "UNKNOWN"})


def validate_annotated_record(rec: dict[str, Any]) -> list[str]:
    """Return a list of schema/span validation error strings (empty list == valid)."""
    errs: list[str] = []
    txt = rec.get("text")
    if not isinstance(txt, str) or not txt.strip():
        errs.append("EMPTY_TEXT")
        return errs

    e_ids: set[str] = set()
    for ent in rec.get("entities") or []:
        s, e = ent.get("start"), ent.get("end")
        if not isinstance(s, int) or not isinstance(e, int) or s < 0 or e > len(txt) or s >= e:
            errs.append(f"BAD_ENTITY_BOUNDS:{ent.get('entity_id')}")
            continue
        if txt[s:e] != ent.get("text"):
            errs.append(f"OFFSET_TEXT_MISMATCH:{ent.get('entity_id')}:'{txt[s:e]}'!='{ent.get('text')}'")
        if ent.get("label") not in VALID_ENTITY_LABELS:
            errs.append(f"INVALID_ENTITY_LABEL:{ent.get('label')}")
        if ent.get("assertion") not in VALID_ASSERTIONS:
            errs.append(f"INVALID_ASSERTION:{ent.get('assertion')}")
        if ent.get("temporality") not in VALID_TEMPORALITY:
            errs.append(f"INVALID_TEMPORALITY:{ent.get('temporality')}")
        if ent.get("experiencer") not in VALID_EXPERIENCER:
            errs.append(f"INVALID_EXPERIENCER:{ent.get('experiencer')}")
        if ent.get("entity_id"):
            e_ids.add(str(ent["entity_id"]))

    a_ids: set[str] = set()
    for attr in rec.get("attributes") or []:
        s, e = attr.get("start"), attr.get("end")
        if not isinstance(s, int) or not isinstance(e, int) or s < 0 or e > len(txt) or s >= e:
            errs.append(f"BAD_ATTR_BOUNDS:{attr.get('attribute_id')}")
            continue
        if txt[s:e] != attr.get("text"):
            errs.append(f"ATTR_OFFSET_MISMATCH:{attr.get('attribute_id')}")
        if attr.get("attribute_id"):
            a_ids.add(str(attr["attribute_id"]))

    valid_ids = e_ids | a_ids
    for rel in rec.get("relations") or []:
        if rel.get("head_entity_id") not in valid_ids or rel.get("tail_attribute_id") not in valid_ids:
            errs.append(f"BROKEN_RELATION:{rel}")

    if not rec.get("annotation_origin"):
        errs.append("MISSING_ANNOTATION_ORIGIN")
    if not rec.get("license_tier"):
        errs.append("MISSING_LICENSE_TIER")
    return errs
