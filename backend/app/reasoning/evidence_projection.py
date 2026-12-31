"""Stage 10: Authoritative Evidence Projection & Coverage Calculation Without Double Counting (Sections 23, 24)."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

import pandas as pd

from backend.app.reasoning.evidence_dependency_graph import check_parent_dependency, load_ddxplus_crosswalk_lookup
from backend.app.reasoning.evidence_ledger import ledger_confirmed_only
from backend.app.reasoning.schemas import (
    CanonicalEvidenceObservation,
    EngineCoverageReport,
    EvidenceState,
    ProjectedFeatureRecord,
)

import os as _os_root
ROOT = Path(_os_root.environ.get("SYMPAKIN_ROOT", Path(__file__).resolve().parents[3])).resolve()


@lru_cache(maxsize=1)
def _load_canonical_symptom_bridge_candidates() -> dict[str, list[str]]:
    """Map surface strings, HPO IDs & DDX E_* IDs to ordered candidate V5.0-A/B canonical symptom IDs."""
    sym_p = ROOT / "medical_data_repository" / "12_reasoning_v5_0_a" / "canonical_symptoms" / "canonical_symptom_registry.parquet"
    lk: dict[str, list[str]] = {}
    if sym_p.is_file():
        df = pd.read_parquet(sym_p, columns=["canonical_symptom_id", "preferred_name", "hpo_ids", "ddxplus_evidence_ids"])
        for cid, pname, hpos, eids in zip(df["canonical_symptom_id"], df["preferred_name"], df["hpo_ids"], df["ddxplus_evidence_ids"]):
            scid = str(cid)
            if pname and pd.notna(pname):
                k = str(pname).strip().lower()
                if scid not in lk.setdefault(k, []):
                    lk[k].append(scid)
            if hpos and pd.notna(hpos):
                for h in str(hpos).split("|"):
                    hs = h.strip()
                    if hs and scid not in lk.setdefault(hs, []):
                        lk[hs].append(scid)
            if eids and pd.notna(eids):
                for e in str(eids).split("|"):
                    ec = e.strip()
                    if ec and ec.lower() != "nan" and scid not in lk.setdefault(ec, []):
                        lk[ec].append(scid)
    cw_lk = load_ddxplus_crosswalk_lookup()
    for eid, rec in cw_lk["by_eid"].items():
        csids = rec.get("canonical_symptom_ids")
        if csids is not None:
            for c in csids:
                sc = str(c)
                if sc and sc not in lk.setdefault(eid, []):
                    lk[eid].append(sc)
    return lk


@lru_cache(maxsize=1)
def _load_canonical_symptom_bridge() -> dict[str, str]:
    """Map surface strings, HPO IDs & DDX E_* IDs to primary V5.0-A/B canonical symptom ID."""
    return {k: v[0] for k, v in _load_canonical_symptom_bridge_candidates().items() if v}


def project_ledger_for_engine(
    ledger: list[CanonicalEvidenceObservation],
    engine_id: str,
    target_license: str = "unrestricted",
    allow_partial_or_ambiguous_in_research: bool = False,
) -> dict[str, Any]:
    """Project CONFIRMED active clinical observations cleanly into an engine's exact feature schema."""
    confirmed = ledger_confirmed_only(ledger)
    cw_lk = load_ddxplus_crosswalk_lookup()
    canon_lk = _load_canonical_symptom_bridge()

    active_ddx_present = {
        obs.original_source_concept
        for obs in confirmed
        if obs.original_source_concept in cw_lk["by_eid"]
        and obs.evidence_state == EvidenceState.PRESENT
        and obs.temporality == "CURRENT"
        and obs.experiencer == "PATIENT"
    }
    explicit_ddx_absent = {
        obs.original_source_concept
        for obs in confirmed
        if obs.original_source_concept in cw_lk["by_eid"]
        and obs.evidence_state == EvidenceState.ABSENT
        and obs.temporality == "CURRENT"
        and obs.experiencer == "PATIENT"
    }

    records: list[ProjectedFeatureRecord] = []
    seen_targets: set[str] = set()
    sup_cnt = unsup_cnt = amb_cnt = part_cnt = neg_cnt = ctx_ok_cnt = 0

    for obs in confirmed:
        src = obs.original_source_concept
        is_ctx_ok = obs.temporality == "CURRENT" and obs.experiencer == "PATIENT"
        if is_ctx_ok:
            ctx_ok_cnt += 1
        if obs.evidence_state == EvidenceState.ABSENT:
            neg_cnt += 1

        # 1. DDXPlus Bayesian / V5.0-C DDXPlus models
        if engine_id in ("ddxplus_bayesian_eig_v3", "ddxplus_mixed_parent_nb_v5c", "ddxplus_logreg_v5c", "ddxplus_lightgbm_v5c"):
            rec_cw = cw_lk["by_eid"].get(src)
            if not is_ctx_ok and not (rec_cw and rec_cw.get("is_antecedent")):
                unsup_cnt += 1
                records.append(ProjectedFeatureRecord(
                    observation_id=obs.observation_id, target_engine=engine_id, mapping_method="CONTEXT_FILTER",
                    mapping_reliability=0.0, eligible=False, license_profile=target_license,
                    rejection_reason=f"NON_CURRENT_OR_NON_PATIENT:{obs.temporality}:{obs.experiencer}",
                ))
                continue
            if not rec_cw:
                unsup_cnt += 1
                records.append(ProjectedFeatureRecord(
                    observation_id=obs.observation_id, target_engine=engine_id, mapping_method="DDXPLUS_CROSSWALK",
                    mapping_reliability=0.0, eligible=False, license_profile=target_license, rejection_reason="NOT_IN_223_DDXPLUS_DEFINITIONS",
                ))
                continue

            bclass = str(rec_cw["bridge_classification"])
            if bclass == "AMBIGUOUS":
                amb_cnt += 1
            elif bclass == "PARTIAL_MAPPING":
                part_cnt += 1

            # Check parent-child prerequisite for qualifiers
            par_ok, par_err = check_parent_dependency(src, active_ddx_present, explicit_ddx_absent)
            if not par_ok and engine_id != "ddxplus_bayesian_eig_v3":
                unsup_cnt += 1
                records.append(ProjectedFeatureRecord(
                    observation_id=obs.observation_id, target_engine=engine_id, mapping_method="PARENT_DEPENDENCY_GATE",
                    mapping_reliability=float(rec_cw["mapping_reliability"]), eligible=False, license_profile=target_license,
                    dependency_group=rec_cw.get("parent_evidence"), rejection_reason=par_err,
                ))
                continue

            # Restrict PARTIAL_MAPPING / AMBIGUOUS when projected via loose canonical name rather than native verified E_* ID!
            if not obs.original_source_concept.startswith("E_") and bclass in ("PARTIAL_MAPPING", "AMBIGUOUS") and not allow_partial_or_ambiguous_in_research:
                unsup_cnt += 1
                records.append(ProjectedFeatureRecord(
                    observation_id=obs.observation_id, target_engine=engine_id, mapping_method=bclass,
                    mapping_reliability=float(rec_cw["mapping_reliability"]), eligible=False, license_profile=target_license,
                    rejection_reason=f"PARTIAL_OR_AMBIGUOUS_RESTRICTED:{bclass}",
                ))
                continue

            val_tok = obs.anatomical_location or obs.severity or obs.onset or obs.measurement_value
            tgt_feat = f"{src}@{val_tok}" if (val_tok is not None and obs.evidence_state == EvidenceState.PRESENT) else src
            if tgt_feat in seen_targets:
                records.append(ProjectedFeatureRecord(
                    observation_id=obs.observation_id, target_engine=engine_id, target_feature=tgt_feat,
                    mapping_method="DEDUP_SINGLE_CONTRIBUTION", mapping_reliability=1.0, eligible=False,
                    license_profile=target_license, rejection_reason="DUPLICATE_TARGET_FEATURE_PREVENTED",
                ))
                continue
            seen_targets.add(tgt_feat)
            sup_cnt += 1
            records.append(ProjectedFeatureRecord(
                observation_id=obs.observation_id, target_engine=engine_id, target_feature=tgt_feat,
                mapping_method=f"DDXPLUS_{bclass}", mapping_reliability=float(rec_cw["mapping_reliability"]),
                value_conversion=val_tok, eligible=True, license_profile=target_license,
                dependency_group=str(rec_cw.get("parent_evidence") or rec_cw.get("code_question")),
            ))

        # 2. NHAMCS / NAMCS encounter classifiers (strictly NAMCS_RFV / CLINICAL:PAIN_SCORE only!)
        elif engine_id.startswith("nhamcs_") or engine_id.startswith("namcs_"):
            if not is_ctx_ok:
                unsup_cnt += 1
                records.append(ProjectedFeatureRecord(
                    observation_id=obs.observation_id, target_engine=engine_id, mapping_method="CONTEXT_FILTER",
                    mapping_reliability=0.0, eligible=False, license_profile=target_license, rejection_reason="REQUIRES_CURRENT_PATIENT_CONTEXT",
                ))
                continue
            if src.startswith("NAMCS_RFV:") or src == "CLINICAL:PAIN_SCORE":
                tgt_feat = src if src in seen_targets else src
                if tgt_feat in seen_targets:
                    continue
                seen_targets.add(tgt_feat)
                sup_cnt += 1
                records.append(ProjectedFeatureRecord(
                    observation_id=obs.observation_id, target_engine=engine_id, target_feature=tgt_feat,
                    mapping_method="DIRECT_RFV_OR_CLINICAL_FEATURE", mapping_reliability=1.0,
                    eligible=True, license_profile=target_license,
                ))
            else:
                unsup_cnt += 1
                records.append(ProjectedFeatureRecord(
                    observation_id=obs.observation_id, target_engine=engine_id, mapping_method="SCOPE_CHECK",
                    mapping_reliability=0.0, eligible=False, license_profile=target_license,
                    rejection_reason="NON_RFV_FEATURE_NOT_SUPPORTED_BY_CDC_SURVEY_MODEL",
                ))

        # 3. Phenopacket Positive-Only Conditional Phenotype Estimator (HP:* only!)
        elif engine_id == "phenopacket_conditional_phenotype_v5c":
            hpo = src if src.startswith("HP:") else None
            if not hpo and src in cw_lk["by_eid"]:
                raw_cids = cw_lk["by_eid"][src].get("canonical_concept_ids")
                cids = list(raw_cids) if raw_cids is not None else []
                hpo = next((str(x) for x in cids if str(x).startswith("HP:")), None)
            if hpo and hpo not in seen_targets:
                seen_targets.add(hpo)
                sup_cnt += 1
                records.append(ProjectedFeatureRecord(
                    observation_id=obs.observation_id, target_engine=engine_id, target_feature=hpo,
                    mapping_method="HPO_CANONICAL_ANCHOR", mapping_reliability=0.95, eligible=True, license_profile=target_license,
                ))
            else:
                unsup_cnt += 1
                records.append(ProjectedFeatureRecord(
                    observation_id=obs.observation_id, target_engine=engine_id, mapping_method="HPO_LOOKUP",
                    mapping_reliability=0.0, eligible=False, license_profile=target_license, rejection_reason="NO_VERIFIED_HPO_MAPPING",
                ))

        # 4. V5.0-B Association & Knowledge Graph engines (canonical CANSYM_* symptoms)
        else:
            rec_cw = cw_lk["by_eid"].get(src)
            if rec_cw:
                par_ok, par_err = check_parent_dependency(src, active_ddx_present, explicit_ddx_absent)
                if not par_ok:
                    unsup_cnt += 1
                    records.append(ProjectedFeatureRecord(
                        observation_id=obs.observation_id, target_engine=engine_id, mapping_method="PARENT_DEPENDENCY_GATE",
                        mapping_reliability=float(rec_cw["mapping_reliability"]), eligible=False, license_profile=target_license,
                        dependency_group=rec_cw.get("parent_evidence"), rejection_reason=par_err,
                    ))
                    continue
                bclass = str(rec_cw["bridge_classification"])
                if bclass == "AMBIGUOUS":
                    amb_cnt += 1
                    unsup_cnt += 1
                    records.append(ProjectedFeatureRecord(
                        observation_id=obs.observation_id, target_engine=engine_id, mapping_method="AMBIGUOUS_CROSSWALK_FILTER",
                        mapping_reliability=float(rec_cw["mapping_reliability"]), eligible=False, license_profile=target_license,
                        rejection_reason="AMBIGUOUS_CROSSWALK_BLOCKED_ON_SECONDARY_ENGINE",
                    ))
                    continue
                if bclass == "PARTIAL_MAPPING":
                    part_cnt += 1
                    if not allow_partial_or_ambiguous_in_research:
                        unsup_cnt += 1
                        records.append(ProjectedFeatureRecord(
                            observation_id=obs.observation_id, target_engine=engine_id, mapping_method="PARTIAL_CROSSWALK_FILTER",
                            mapping_reliability=float(rec_cw["mapping_reliability"]), eligible=False, license_profile=target_license,
                            rejection_reason="PARTIAL_MAPPING_RESTRICTED_ON_SECONDARY_ENGINE",
                        ))
                        continue
            csid = (
                obs.canonical_concept_id
                if str(obs.canonical_concept_id).startswith("CANSYM_")
                else (canon_lk.get(src) or canon_lk.get(src.lower()))
            )
            if not is_ctx_ok:
                unsup_cnt += 1
                records.append(ProjectedFeatureRecord(
                    observation_id=obs.observation_id, target_engine=engine_id, mapping_method="CONTEXT_FILTER",
                    mapping_reliability=0.0, eligible=False, license_profile=target_license, rejection_reason="NON_ACTIVE_CONTEXT",
                ))
                continue
            if csid and csid not in seen_targets:
                seen_targets.add(csid)
                sup_cnt += 1
                records.append(ProjectedFeatureRecord(
                    observation_id=obs.observation_id, target_engine=engine_id, target_feature=csid,
                    mapping_method="CANONICAL_SYMPTOM_CROSSWALK", mapping_reliability=0.9, eligible=True, license_profile=target_license,
                ))
            elif csid in seen_targets:
                records.append(ProjectedFeatureRecord(
                    observation_id=obs.observation_id, target_engine=engine_id, target_feature=csid,
                    mapping_method="DEDUP_SINGLE_CONTRIBUTION", mapping_reliability=0.9, eligible=False,
                    license_profile=target_license, rejection_reason="DUPLICATE_CANONICAL_SYMPTOM_PREVENTED",
                ))
            else:
                unsup_cnt += 1
                records.append(ProjectedFeatureRecord(
                    observation_id=obs.observation_id, target_engine=engine_id, mapping_method="CANONICAL_SYMPTOM_LOOKUP",
                    mapping_reliability=0.0, eligible=False, license_profile=target_license, rejection_reason="NO_CANONICAL_SYMPTOM_NODE",
                ))

    n_conf = len(confirmed)
    cov = round(float(sup_cnt) / max(1, n_conf), 4) if n_conf > 0 else 0.0
    report = EngineCoverageReport(
        engine_id=engine_id,
        confirmed_observation_count=n_conf,
        supported_observation_count=sup_cnt,
        unsupported_observation_count=unsup_cnt,
        ambiguous_observation_count=amb_cnt,
        partial_mapping_count=part_cnt,
        required_feature_available=sup_cnt > 0,
        explicit_negative_count=neg_cnt,
        context_compatible_count=ctx_ok_cnt,
        projection_coverage=cov,
    )
    return {"records": records, "coverage": report}
