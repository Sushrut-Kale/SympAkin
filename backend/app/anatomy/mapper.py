"""Deterministic Ontology-Grounded Spatial Anatomy -> DDXPlus Evidence Mapper (V6.0-B).

Strictly forbids fabricating ontology IDs or DDXPlus evidence/location tokens.
Enforces Policy C (Confirmation-First): staged proposals never mutate observed_answers directly.
"""

from __future__ import annotations

import secrets
from dataclasses import dataclass, field
from typing import Any

from backend.app.anatomy.registry import AnatomicalRegionSpec, get_region_spec
from backend.app.core.exceptions import ValidationInputError


@dataclass
class MappedEvidenceCandidate:
    evidence_id: str
    presence_status: str
    value: Any
    canonical_concept_id: str
    mapping_confidence: float
    mapping_type: str
    trigger_text: str


@dataclass
class SpatialResolutionResult:
    region: AnatomicalRegionSpec
    resolved_laterality: str
    resolved_orientation: str
    mapping_status: str  # SUPPORTED | PARTIAL_BROADER | UNSUPPORTED
    unsupported_reason: str | None
    location_token: str | None
    candidates: list[MappedEvidenceCandidate] = field(default_factory=list)
    clarifications: list[dict[str, Any]] = field(default_factory=list)
    contradiction_warning: str | None = None
    duplicate_suppressed: bool = False
    safety_text_cues: list[str] = field(default_factory=list)


def _select_location_token(region: AnatomicalRegionSpec, lat: str, orientation: str) -> str | None:
    toks = region.ddxplus_location_tokens
    if not toks:
        return None
    if orientation == "POSTERIOR" and "POSTERIOR" in toks:
        return toks["POSTERIOR"]
    if lat in toks:
        return toks[lat]
    for fallback_k in ("CENTRAL", "LEFT", "RIGHT", "POSTERIOR", "ANTERIOR"):
        if fallback_k in toks:
            return toks[fallback_k]
    return next(iter(toks.values()), None)


def _severity_bucket_label(sev: int | None) -> str:
    if sev is None:
        return "unspecified"
    if sev <= 3:
        return "mild"
    if sev <= 6:
        return "moderate"
    return "severe"


def resolve_spatial_observation(
    *,
    region_id: str,
    symptom_type: str,
    presence_status: str,
    requested_laterality: str | None,
    requested_orientation: str | None,
    severity: int | None,
    duration: str | None,
    onset: str | None,
    radiation_region_id: str | None,
    selected_structure_id: str | None,
    layer: str,
    observed_answers: dict[str, dict[str, Any]],
    existing_spatial_obs: list[dict[str, Any]],
    evidence_questions: dict[str, dict[str, Any]],
) -> SpatialResolutionResult:
    region = get_region_spec(region_id)
    if region is None:
        raise ValidationInputError(f"Unknown anatomical region_id '{region_id}'.")

    # Validate explicit laterality compatibility with unilateral region specs
    res_lat = requested_laterality or region.laterality
    if region.laterality in ("LEFT", "RIGHT") and requested_laterality in ("LEFT", "RIGHT"):
        if requested_laterality != region.laterality:
            raise ValidationInputError(
                f"Laterality contradiction: region '{region_id}' is anatomically {region.laterality}, cannot specify '{requested_laterality}'."
            )
    if region.laterality in ("LEFT", "RIGHT") and requested_laterality == "CENTRAL":
        raise ValidationInputError(
            f"Laterality contradiction: unilateral region '{region_id}' ({region.laterality}) cannot use 'CENTRAL'."
        )

    res_orient = requested_orientation or region.surface_orientation
    loc_token = _select_location_token(region, res_lat, res_orient)
    rad_token: str | None = None
    if radiation_region_id:
        rad_reg = get_region_spec(radiation_region_id)
        if rad_reg is None:
            raise ValidationInputError(f"Unknown radiation_region_id '{radiation_region_id}'.")
        rad_token = _select_location_token(rad_reg, rad_reg.laterality, rad_reg.surface_orientation)

    # Preserve UNSUPPORTED subregions and unsupported symptom types cleanly with zero fabrication
    if region.backend_mapping_status == "UNSUPPORTED" or region_id.endswith("_internal") or symptom_type == "other":
        reason = (
            f"Anatomical region '{region.display_name}' ({region.ontology_concept_id or region_id}) has no validated diagnostic evidence token in DDXPlus."
            if region.backend_mapping_status == "UNSUPPORTED"
            else f"Symptom category '{symptom_type}' on '{region.display_name}' is preserved for structured clinical notes only (no validated DDXPlus evidence code)."
        )
        return SpatialResolutionResult(
            region=region,
            resolved_laterality=res_lat,
            resolved_orientation=res_orient,
            mapping_status="UNSUPPORTED",
            unsupported_reason=reason,
            location_token=None,
            candidates=[],
        )

    raw_candidates: list[MappedEvidenceCandidate] = []
    span_desc = f"{symptom_type.replace('_', ' ')} at {region.display_name}"
    if selected_structure_id:
        span_desc += f" ({selected_structure_id})"

    # Safety-screen cues when chest/jaw/left arm/head/throat high-risk anatomy is localized clinically
    safety_cues: list[str] = []
    if region_id in ("chest_upper", "chest_lower", "chest_left") and symptom_type in ("pain", "discomfort", "burning_sensation"):
        if severity is not None and severity >= 7:
            safety_cues.append("severe chest pain chest tightness")
    if region_id == "throat" and symptom_type in ("swelling",) and presence_status == "PRESENT":
        safety_cues.append("throat swelling airway concern")

    if symptom_type in ("pain", "discomfort", "tenderness", "burning_sensation"):
        if loc_token and "E_55" in evidence_questions:
            mtype = "EXACT" if symptom_type == "pain" and region.mapping_type in ("EXACT", "EQUIVALENT") else "PARTIAL_BROADER"
            # Do not re-propose E_53 PRESENT if already CONFIRMED PRESENT
            if observed_answers.get("E_53", {}).get("presence_status") != "PRESENT" and presence_status == "PRESENT":
                raw_candidates.append(
                    MappedEvidenceCandidate(
                        evidence_id="E_53",
                        presence_status="PRESENT",
                        value=None,
                        canonical_concept_id="DDX:E_53",
                        mapping_confidence=0.96 if symptom_type == "pain" else 0.88,
                        mapping_type=mtype,
                        trigger_text=span_desc,
                    )
                )
            if presence_status == "ABSENT":
                raw_candidates.append(
                    MappedEvidenceCandidate(
                        evidence_id="E_55",
                        presence_status="ABSENT",
                        value=loc_token,
                        canonical_concept_id="DDX:E_55",
                        mapping_confidence=0.94,
                        mapping_type=region.mapping_type,
                        trigger_text=f"No {span_desc}",
                    )
                )
            else:
                raw_candidates.append(
                    MappedEvidenceCandidate(
                        evidence_id="E_55",
                        presence_status=presence_status,
                        value=loc_token,
                        canonical_concept_id=region.ontology_concept_id or "DDX:E_55",
                        mapping_confidence=0.95 if region.mapping_type in ("EXACT", "EQUIVALENT") else 0.86,
                        mapping_type=mtype,
                        trigger_text=span_desc,
                    )
                )
            if rad_token and "E_57" in evidence_questions and presence_status == "PRESENT":
                raw_candidates.append(
                    MappedEvidenceCandidate(
                        evidence_id="E_57",
                        presence_status="PRESENT",
                        value=rad_token,
                        canonical_concept_id="DDX:E_57",
                        mapping_confidence=0.92,
                        mapping_type="EXACT",
                        trigger_text=f"radiating to {radiation_region_id}",
                    )
                )
            if severity is not None and "E_56" in evidence_questions and presence_status == "PRESENT":
                raw_candidates.append(
                    MappedEvidenceCandidate(
                        evidence_id="E_56",
                        presence_status="PRESENT",
                        value=str(int(severity)),
                        canonical_concept_id="DDX:E_56",
                        mapping_confidence=0.98,
                        mapping_type="EXACT",
                        trigger_text=f"pain intensity {severity}/10 ({_severity_bucket_label(severity)})",
                    )
                )
    elif symptom_type in ("rash", "itching"):
        if region_id in ("eye_left", "eye_right") and symptom_type == "itching" and "E_170" in evidence_questions:
            raw_candidates.append(
                MappedEvidenceCandidate(
                    evidence_id="E_170",
                    presence_status=presence_status,
                    value=None,
                    canonical_concept_id=region.ontology_concept_id or "DDX:E_170",
                    mapping_confidence=0.94,
                    mapping_type="EXACT",
                    trigger_text=span_desc,
                )
            )
        elif region_id in ("nose", "throat") and symptom_type == "itching" and "E_169" in evidence_questions:
            raw_candidates.append(
                MappedEvidenceCandidate(
                    evidence_id="E_169",
                    presence_status=presence_status,
                    value=None,
                    canonical_concept_id=region.ontology_concept_id or "DDX:E_169",
                    mapping_confidence=0.91,
                    mapping_type="EQUIVALENT",
                    trigger_text=span_desc,
                )
            )
        elif loc_token and "E_133" in evidence_questions:
            if observed_answers.get("E_129", {}).get("presence_status") != "PRESENT" and presence_status == "PRESENT":
                raw_candidates.append(
                    MappedEvidenceCandidate(
                        evidence_id="E_129",
                        presence_status="PRESENT",
                        value=None,
                        canonical_concept_id="DDX:E_129",
                        mapping_confidence=0.93 if symptom_type == "rash" else 0.85,
                        mapping_type="EXACT" if symptom_type == "rash" else "PARTIAL_BROADER",
                        trigger_text=span_desc,
                    )
                )
            raw_candidates.append(
                MappedEvidenceCandidate(
                    evidence_id="E_133",
                    presence_status=presence_status,
                    value=loc_token,
                    canonical_concept_id=region.ontology_concept_id or "DDX:E_133",
                    mapping_confidence=0.93 if symptom_type == "rash" else 0.84,
                    mapping_type=region.mapping_type if symptom_type == "rash" else "PARTIAL_BROADER",
                    trigger_text=span_desc,
                )
            )
            if symptom_type == "itching" and severity is not None and "E_136" in evidence_questions and presence_status == "PRESENT":
                raw_candidates.append(
                    MappedEvidenceCandidate(
                        evidence_id="E_136",
                        presence_status="PRESENT",
                        value=str(int(severity)),
                        canonical_concept_id="DDX:E_136",
                        mapping_confidence=0.96,
                        mapping_type="EXACT",
                        trigger_text=f"itching severity {severity}/10",
                    )
                )
    elif symptom_type == "swelling":
        if loc_token and "E_152" in evidence_questions:
            if observed_answers.get("E_151", {}).get("presence_status") != "PRESENT" and presence_status == "PRESENT":
                raw_candidates.append(
                    MappedEvidenceCandidate(
                        evidence_id="E_151",
                        presence_status="PRESENT",
                        value=None,
                        canonical_concept_id="DDX:E_151",
                        mapping_confidence=0.94,
                        mapping_type="EXACT",
                        trigger_text=span_desc,
                    )
                )
            raw_candidates.append(
                MappedEvidenceCandidate(
                    evidence_id="E_152",
                    presence_status=presence_status,
                    value=loc_token,
                    canonical_concept_id=region.ontology_concept_id or "DDX:E_152",
                    mapping_confidence=0.94,
                    mapping_type=region.mapping_type,
                    trigger_text=span_desc,
                )
            )
    elif symptom_type == "weakness":
        if region_id in ("face_left", "face_right") and "E_156" in evidence_questions:
            raw_candidates.append(
                MappedEvidenceCandidate(
                    evidence_id="E_156",
                    presence_status=presence_status,
                    value=None,
                    canonical_concept_id=region.ontology_concept_id or "DDX:E_156",
                    mapping_confidence=0.89,
                    mapping_type="RELATED",
                    trigger_text=span_desc,
                )
            )
        elif "E_176" in evidence_questions:
            raw_candidates.append(
                MappedEvidenceCandidate(
                    evidence_id="E_176",
                    presence_status=presence_status,
                    value=None,
                    canonical_concept_id=region.ontology_concept_id or "DDX:E_176",
                    mapping_confidence=0.90,
                    mapping_type="PARTIAL_BROADER",
                    trigger_text=span_desc,
                )
            )
    elif symptom_type in ("numbness", "tingling") and "E_177" in evidence_questions:
        raw_candidates.append(
            MappedEvidenceCandidate(
                evidence_id="E_177",
                presence_status=presence_status,
                value=None,
                canonical_concept_id=region.ontology_concept_id or "DDX:E_177",
                mapping_confidence=0.91,
                mapping_type="EQUIVALENT",
                trigger_text=span_desc,
            )
        )
    elif symptom_type == "stiffness":
        if region_id in ("neck_left", "neck_right", "neck_posterior") and "E_192" in evidence_questions:
            raw_candidates.append(
                MappedEvidenceCandidate(
                    evidence_id="E_192",
                    presence_status=presence_status,
                    value=None,
                    canonical_concept_id=region.ontology_concept_id or "DDX:E_192",
                    mapping_confidence=0.91,
                    mapping_type="EQUIVALENT",
                    trigger_text=span_desc,
                )
            )
        elif region_id == "jaw" and "E_205" in evidence_questions:
            raw_candidates.append(
                MappedEvidenceCandidate(
                    evidence_id="E_205",
                    presence_status=presence_status,
                    value=None,
                    canonical_concept_id=region.ontology_concept_id or "DDX:E_205",
                    mapping_confidence=0.89,
                    mapping_type="RELATED",
                    trigger_text=span_desc,
                )
            )
        elif "E_216" in evidence_questions:
            raw_candidates.append(
                MappedEvidenceCandidate(
                    evidence_id="E_216",
                    presence_status=presence_status,
                    value=None,
                    canonical_concept_id=region.ontology_concept_id or "DDX:E_216",
                    mapping_confidence=0.80,
                    mapping_type="PARTIAL_BROADER",
                    trigger_text=span_desc,
                )
            )

    if not raw_candidates:
        return SpatialResolutionResult(
            region=region,
            resolved_laterality=res_lat,
            resolved_orientation=res_orient,
            mapping_status="UNSUPPORTED",
            unsupported_reason=f"No validated DDXPlus evidence mapping exists for '{symptom_type}' localized to '{region.display_name}'.",
            location_token=loc_token,
            candidates=[],
        )

    # Check exact duplication & clinical contradictions (prior denials / contralateral limbs)
    clarifications: list[dict[str, Any]] = []
    contradiction_warning: str | None = None
    filtered_candidates: list[MappedEvidenceCandidate] = []
    suppressed_any = False

    for c in raw_candidates:
        existing_obs = observed_answers.get(c.evidence_id)
        if existing_obs is not None:
            ex_pst = str(existing_obs.get("presence_status") or "").upper()
            ex_val = existing_obs.get("value")
            if ex_pst == c.presence_status and (c.value is None or str(ex_val) == str(c.value)):
                suppressed_any = True
                continue
            if ex_pst in ("ABSENT", "PRESENT") and ex_pst != c.presence_status:
                contradiction_warning = (
                    f"Prior confirmed observation for {c.evidence_id} is {ex_pst}, whereas new Body Map selection proposes {c.presence_status}."
                )
                clarifications.append({
                    "clarification_id": f"clar_anat_{secrets.token_hex(4)}",
                    "reason": "CONTRADICTION_BODY_MAP_VS_CONFIRMED",
                    "trigger_text": span_desc,
                    "prompt": f"You previously marked this symptom group ({c.evidence_id}) as {ex_pst}. Should the Body Map observation ({c.presence_status} at {region.display_name}) supersede it upon confirmation?",
                    "evidence_id": c.evidence_id,
                    "candidate_concepts": [c.evidence_id],
                    "priority": "high",
                })
        filtered_candidates.append(c)

    # Detect contralateral limb pain conflict note (does not block multi-region bilateral symptoms, flags transparency)
    base_region_stem = region_id.rsplit("_", 1)[0] if region.laterality in ("LEFT", "RIGHT") else None
    if base_region_stem:
        opp_lat = "RIGHT" if region.laterality == "LEFT" else "LEFT"
        for prev in existing_spatial_obs:
            if prev.get("confirmation_status") in ("CONFIRMED", "PENDING_CONFIRMATION") and prev.get("symptom_type") == symptom_type:
                prev_rid = str(prev.get("region_id") or "")
                if prev_rid.startswith(base_region_stem + "_") and prev.get("laterality") == opp_lat:
                    contradiction_warning = (
                        contradiction_warning
                        or f"Both {opp_lat.lower()} and {region.laterality.lower()} {base_region_stem.replace('_', ' ')} now reported for {symptom_type}; confirm bilateral involvement."
                    )

    all_dup = len(raw_candidates) > 0 and len(filtered_candidates) == 0 and suppressed_any
    mstatus = "PARTIAL_BROADER" if any(c.mapping_type in ("PARTIAL_BROADER", "BROADER", "RELATED") for c in raw_candidates) else "SUPPORTED"
    return SpatialResolutionResult(
        region=region,
        resolved_laterality=res_lat,
        resolved_orientation=res_orient,
        mapping_status=mstatus,
        unsupported_reason=None,
        location_token=loc_token,
        candidates=filtered_candidates,
        clarifications=clarifications,
        contradiction_warning=contradiction_warning,
        duplicate_suppressed=all_dup,
        safety_text_cues=safety_cues,
    )
