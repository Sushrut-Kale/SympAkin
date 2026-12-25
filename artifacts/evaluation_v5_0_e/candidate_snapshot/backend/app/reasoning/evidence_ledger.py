"""Stage 6: Unified Canonical Evidence Ledger with Confirmation & Correction Supersession (Sections 10, 11, 12)."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from typing import Any

from backend.app.reasoning.schemas import CanonicalEvidenceObservation, EvidenceState


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def build_ledger_from_session_payload(
    session_id: str,
    payload: dict[str, Any],
    revision: int,
    include_pending: bool = True,
) -> list[CanonicalEvidenceObservation]:
    """Construct complete deterministic CanonicalEvidenceObservation ledger from SQLite session state."""
    lic = str(payload.get("license_profile") or "unrestricted")
    observed: dict[str, dict[str, Any]] = payload.get("observed_answers") or {}
    pending_props: list[dict[str, Any]] = payload.get("pending_proposals") or []
    audit_log: list[dict[str, Any]] = payload.get("proposal_audit_log") or []

    # Check historical supersession & text provenance per evidence_id
    superseded_entries: list[CanonicalEvidenceObservation] = []
    corr_meta: dict[str, list[dict[str, Any]]] = {}
    for idx, al in enumerate(audit_log):
        eid = str(al.get("evidence_id") or "")
        act = str(al.get("action") or "")
        if act in ("CORRECT", "REJECT", "REJECT_ALL") and eid:
            corr_meta.setdefault(eid, []).append(al)
            superseded_entries.append(
                CanonicalEvidenceObservation(
                    observation_id=f"OBS_SUP_{session_id}_{idx}_{eid}",
                    session_id=session_id,
                    canonical_concept_id=eid,
                    original_source_concept=eid,
                    evidence_state=EvidenceState(str(al.get("final_assertion") or "UNKNOWN"))
                    if str(al.get("final_assertion") or "") in EvidenceState._value2member_map_
                    else EvidenceState.UNKNOWN,
                    original_text_span=al.get("trigger_text"),
                    confirmation_status="REJECTED" if "REJECT" in act else "SUPERSEDED",
                    provenance=f"proposal_audit:{act}",
                    mapping_reliability=1.0,
                    source_license=lic,
                    model_compatibility=["ddxplus_bayesian_eig_v3", "ddxplus_mixed_parent_nb_v5c"],
                    creation_revision=max(0, revision - 1),
                    correction_revision=revision,
                    timestamp=str(al.get("timestamp") or _utc_now()),
                    supersession_status="SUPERSEDED",
                )
            )

    active_entries: list[CanonicalEvidenceObservation] = []
    for eid in sorted(observed.keys()):
        obs = observed[eid]
        pst = str(obs.get("presence_status") or "UNKNOWN").upper()
        val = obs.get("value")
        compat = ["ddxplus_bayesian_eig_v3", "ddxplus_mixed_parent_nb_v5c", "association_engine"]
        if eid.startswith("NAMCS_RFV:") or eid == "CLINICAL:PAIN_SCORE":
            compat = ["nhamcs_ed_nb_v5c", "nhamcs_ed_logreg_v5c", "namcs_ambulatory_nb_v5c", "association_engine"]
        elif eid.startswith("HP:"):
            compat = ["phenopacket_conditional_phenotype_v5c", "association_engine"]

        active_entries.append(
            CanonicalEvidenceObservation(
                observation_id=f"OBS_ACT_{hashlib.sha1(f'{session_id}:{eid}'.encode()).hexdigest()[:12]}",
                session_id=session_id,
                canonical_concept_id=str(obs.get("canonical_symptom_id") or eid),
                original_source_concept=eid,
                evidence_state=EvidenceState(pst) if pst in EvidenceState._value2member_map_ else EvidenceState.UNKNOWN,
                original_text_span=obs.get("source_text"),
                confirmation_status="CONFIRMED",
                experiencer=str(obs.get("experiencer") or "PATIENT"),
                temporality=str(obs.get("temporality") or "CURRENT"),
                anatomical_location=str(val) if eid in ("E_55", "E_57", "E_130") and val is not None else obs.get("anatomical_location"),
                laterality=obs.get("laterality"),
                severity=str(val) if eid in ("E_56", "E_134") and val is not None else obs.get("severity"),
                duration=obs.get("duration"),
                frequency=obs.get("frequency"),
                onset=str(val) if eid == "E_59" and val is not None else obs.get("onset"),
                trigger=obs.get("trigger"),
                measurement_value=obs.get("measurement_value") if obs.get("measurement_value") is not None else (val if eid not in ("E_55", "E_57", "E_130", "E_56", "E_134", "E_59") else None),
                measurement_unit=obs.get("measurement_unit"),
                provenance=str(obs.get("provenance") or "confirmed_session_observation"),
                mapping_reliability=float(obs.get("mapping_reliability", 1.0)),
                source_license=lic,
                model_compatibility=compat,
                creation_revision=int(obs.get("creation_revision", 0)),
                correction_revision=revision if eid in corr_meta else obs.get("correction_revision"),
                timestamp=str(obs.get("timestamp") or _utc_now()),
                supersession_status="ACTIVE",
            )
        )

    if include_pending:
        for p in pending_props:
            if p.get("status") in ("AWAITING_CONFIRMATION", "PROPOSED"):
                eid = str(p.get("evidence_id") or p.get("canonical_concept_id") or p.get("canonical_id") or "UNMAPPED")
                pst = str(p.get("proposed_assertion") or "UNKNOWN").upper()
                attrs = p.get("clinical_attributes") if isinstance(p.get("clinical_attributes"), dict) else {}
                span = p.get("original_span") if isinstance(p.get("original_span"), dict) else {}
                conf_raw = p.get("mapping_confidence", p.get("confidence", 0.5))
                if isinstance(conf_raw, dict):
                    conf_val = float(conf_raw.get("overall", conf_raw.get("evidence_mapping", 0.5)))
                else:
                    conf_val = float(conf_raw if conf_raw is not None else 0.5)
                prov_raw = p.get("provenance")
                prov_str = (
                    f"{prov_raw.get('extraction_method', 'hybrid_nlp')}:{prov_raw.get('source_dataset', 'nlp')}"
                    if isinstance(prov_raw, dict)
                    else str(p.get("extractor_source") or prov_raw or "nlp_proposal")
                )
                active_entries.append(
                    CanonicalEvidenceObservation(
                        observation_id=str(p.get("proposal_id") or f"PROP_{hashlib.sha1(eid.encode()).hexdigest()[:10]}"),
                        session_id=session_id,
                        canonical_concept_id=str(p.get("canonical_concept_id") or p.get("canonical_id") or eid),
                        original_source_concept=eid,
                        evidence_state=EvidenceState(pst) if pst in EvidenceState._value2member_map_ else EvidenceState.UNKNOWN,
                        original_text_span=p.get("trigger_text") or span.get("text"),
                        confirmation_status="PENDING",
                        experiencer=str(attrs.get("experiencer") or p.get("experiencer") or "PATIENT"),
                        temporality=str(attrs.get("temporality") or p.get("temporality") or "CURRENT"),
                        anatomical_location=attrs.get("anatomical_location") or p.get("anatomical_location"),
                        laterality=attrs.get("laterality") or p.get("laterality"),
                        severity=attrs.get("severity") or p.get("severity"),
                        duration=attrs.get("duration") or p.get("duration"),
                        provenance=prov_str,
                        mapping_reliability=conf_val,
                        source_license=lic,
                        model_compatibility=[],
                        creation_revision=revision,
                        timestamp=str(p.get("created_at") or _utc_now()),
                        supersession_status="ACTIVE",
                    )
                )

    return active_entries + superseded_entries


def ledger_confirmed_only(ledger: list[CanonicalEvidenceObservation]) -> list[CanonicalEvidenceObservation]:
    """Strictly isolate active, CONFIRMED patient observations (PENDING/REJECTED/SUPERSEDED excluded!)."""
    return [
        obs
        for obs in ledger
        if obs.supersession_status == "ACTIVE" and obs.confirmation_status == "CONFIRMED"
    ]
