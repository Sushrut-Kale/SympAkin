"""Stage 9a: Diagnosis Label Harmonization Preserving Provenance & Billing Semantics (Section 18)."""

from __future__ import annotations

from typing import Any


NHAMCS_TOP13_ICD = [
    "ICD10CM:U071",
    "ICD10:M255",
    "ICD10CM:J069",
    "ICD10CM:N390",
    "ICD10:M796",
    "ICD10CM:B349",
    "ICD10CM:I10",
    "ICD10:F101",
    "ICD10:K590",
    "ICD10:M545",
    "ICD10:L031",
    "ICD10CM:K529",
    "ICD10CM:J029",
]

NHAMCS_CODE_DESCRIPTIONS = {
    "ICD10CM:U071": "COVID-19",
    "ICD10:M255": "Pain in joint",
    "ICD10CM:J069": "Acute upper respiratory infection, unspecified",
    "ICD10CM:N390": "Urinary tract infection, site not specified",
    "ICD10:M796": "Pain in limb",
    "ICD10CM:B349": "Viral infection, unspecified",
    "ICD10CM:I10": "Essential (primary) hypertension",
    "ICD10:F101": "Alcohol abuse",
    "ICD10:K590": "Constipation",
    "ICD10:M545": "Low back pain",
    "ICD10:L031": "Cellulitis of other parts of limb",
    "ICD10CM:K529": "Noninfective gastroenteritis and colitis, unspecified",
    "ICD10CM:J029": "Acute pharyngitis, unspecified",
    "OTHER_ED_DIAGNOSIS": "Other ED encounter diagnosis (comparator pool)",
}

NAMCS_TOP3_ICD = ["ICD10CM:I10", "ICD10CM:E119", "ICD10CM:F329"]

NAMCS_CODE_DESCRIPTIONS = {
    "ICD10CM:I10": "Essential (primary) hypertension",
    "ICD10CM:E119": "Type 2 diabetes mellitus without complications",
    "ICD10CM:F329": "Major depressive disorder, single episode, unspecified",
    "OTHER_AMB_DIAGNOSIS": "Other ambulatory encounter diagnosis (comparator pool)",
}


def harmonize_nhamcs_label(raw_dx: str | None) -> str:
    dx = str(raw_dx or "").strip()
    if dx in NHAMCS_TOP13_ICD:
        return dx
    return "OTHER_ED_DIAGNOSIS"


def harmonize_namcs_label(raw_dx: str | None) -> str:
    dx = str(raw_dx or "").strip()
    if dx in NAMCS_TOP3_ICD:
        return dx
    return "OTHER_AMB_DIAGNOSIS"
