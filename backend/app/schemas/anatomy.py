"""Pydantic schemas for V6.0-B Interactive 3D Patient Anatomy & Spatial Localization API."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


SpatialSymptomType = Literal[
    "pain",
    "discomfort",
    "swelling",
    "itching",
    "rash",
    "numbness",
    "tingling",
    "stiffness",
    "weakness",
    "burning_sensation",
    "tenderness",
    "other",
]

AnatomicalLaterality = Literal["LEFT", "RIGHT", "BILATERAL", "CENTRAL", "NONE"]
SurfaceOrientation = Literal["ANTERIOR", "POSTERIOR", "LATERAL", "MEDIAL", "SUPERIOR", "INFERIOR", "MIXED", "INTERNAL"]
AnatomyLayerId = Literal["surface", "skeletal", "muscular", "organs"]
ObservationPresence = Literal["PRESENT", "ABSENT", "UNCERTAIN"]


class AnatomyObserveRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    region_id: str = Field(min_length=1, max_length=64)
    symptom_type: SpatialSymptomType
    presence_status: ObservationPresence = "PRESENT"
    laterality: AnatomicalLaterality | None = None
    surface_orientation: SurfaceOrientation | None = None
    severity: int | None = Field(default=None, ge=0, le=10)
    duration: str | None = Field(default=None, max_length=120)
    onset: str | None = Field(default=None, max_length=64)
    frequency: str | None = Field(default=None, max_length=64)
    radiation_region_id: str | None = Field(default=None, max_length=64)
    layer: AnatomyLayerId = "surface"
    selected_structure_id: str | None = Field(default=None, max_length=128)
    notes: str | None = Field(default=None, max_length=300)
    expected_revision: int | None = Field(default=None, ge=1)
    idempotency_key: str | None = Field(default=None, min_length=1, max_length=128)


class SpatialObservationRecord(BaseModel):
    spatial_observation_id: str
    region_id: str
    display_name: str
    anatomical_system: str
    layer: AnatomyLayerId
    selected_structure_id: str | None = None
    laterality: str
    surface_orientation: str
    symptom_type: str
    presence_status: ObservationPresence
    severity: int | None = None
    duration: str | None = None
    onset: str | None = None
    frequency: str | None = None
    radiation_region_id: str | None = None
    ontology_source: str
    ontology_concept_id: str | None = None
    ontology_label: str | None = None
    mapping_type: str
    mapping_status: Literal["SUPPORTED", "PARTIAL_BROADER", "UNSUPPORTED"]
    confirmation_status: Literal["PENDING_CONFIRMATION", "CONFIRMED", "REJECTED", "SUPERSEDED", "UNSUPPORTED"]
    mapped_evidence_ids: list[str] = Field(default_factory=list)
    mapped_location_token: str | None = None
    contradiction_warning: str | None = None
    duplicate_suppressed: bool = False
    unsupported_reason: str | None = None
    proposal_ids: list[str] = Field(default_factory=list)
    created_at: str
    updated_at: str


class AnatomyObserveResponse(BaseModel):
    session_id: str
    state: str
    revision: int
    shannon_entropy_bits: float
    safety_screen: dict[str, Any]
    spatial_observation: SpatialObservationRecord
    pending_proposals: list[dict[str, Any]]
    proposed_evidence: list[dict[str, Any]]
    spatial_observations: list[SpatialObservationRecord]
    unsupported_observations: list[SpatialObservationRecord]
    clarification_requests: list[dict[str, Any]]
    requires_confirmation: bool
    confirmation_policy: str = "POLICY_C_CONFIRMATION_FIRST"
    duplicate_suppressed: bool = False
    doctor_cue: str
    research_disclaimer: str
    idempotent_replay: bool = False


class AnatomyRegionsResponse(BaseModel):
    region_count: int
    supported_count: int
    partial_count: int
    unsupported_count: int
    supported_symptom_types: list[str]
    layers: dict[str, dict[str, Any]]
    regions: list[dict[str, Any]]
    ontology_provenance: str
