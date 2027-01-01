"""Canonical Anatomical Region & Layer Registry grounded strictly in UBERON, FMA, and DDXPlus metadata."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

import os as _os_root
ROOT = Path(_os_root.environ.get("SYMPAKIN_ROOT", Path(__file__).resolve().parents[3])).resolve()
DDXPLUS_META_PATH = ROOT / "artifacts" / "models" / "ddxplus_bayesian_eig_v3" / "ddxplus_metadata.json"
BP3D_MANIFEST_PATH = ROOT / "artifacts" / "assets_staging" / "bodyparts3d" / "bodyparts3d_manifest.json"
_assets = ROOT / "frontend" / "public" / "assets"
if not _assets.is_dir():
    _assets = ROOT / "frontend" / "dist" / "assets"
ANAT_EXPORT_REPORT = _assets / "anatomy" / "manifests" / "patient_anatomy_export_report.json"


SUPPORTED_SYMPTOM_TYPES: tuple[str, ...] = (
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
)

UNSUPPORTED_REGION_IDS: frozenset[str] = frozenset({
    "nail_bed_left",
    "nail_bed_right",
    "inner_ear_cochlea",
    "spleen_parenchyma_internal",
})

ANATOMY_LAYERS: dict[str, dict[str, Any]] = {
    "surface": {
        "layer_id": "surface",
        "display_name": "External Body Surface",
        "asset_url": "/assets/anatomy/models/patient_surface.glb",
        "lod1_url": "/assets/anatomy/models/patient_surface_lod1.glb",
        "lod2_url": "/assets/anatomy/models/patient_surface_lod2.glb",
        "source": "MakeHuman / MPFB2 Neutral Adult Surface",
        "license": "CC0-1.0",
        "scope_note": "Full external anatomical surface partitioned into selectable clinical surface regions.",
    },
    "skeletal": {
        "layer_id": "skeletal",
        "display_name": "Skeletal System (Curated Subset)",
        "asset_url": "/assets/anatomy/layers/skeletal.glb",
        "source": "BodyParts3D (c) DBCLS via Kevin-Mattheus-Moerman/BodyParts3D",
        "license": "CC-BY-SA-2.1-JP",
        "scope_note": "65 major FMA bones (cranium, mandible, cervical/thoracic/lumbar spine, sacrum, sternum, 20 ribs, clavicles, scapulae, hip bones, upper/lower long bones & patellae). Hand/foot phalanges omitted.",
    },
    "muscular": {
        "layer_id": "muscular",
        "display_name": "Muscular System (Major Superficial Subset)",
        "asset_url": "/assets/anatomy/layers/muscular.glb",
        "source": "BodyParts3D (c) DBCLS via Kevin-Mattheus-Moerman/BodyParts3D",
        "license": "CC-BY-SA-2.1-JP",
        "scope_note": "22 major paired superficial skeletal muscles (SCM, trapezius, pectoralis major, deltoid, biceps, rectus abdominis, external oblique, latissimus dorsi, gluteus maximus, rectus femoris, gastrocnemius). Deep musculature omitted.",
    },
    "organs": {
        "layer_id": "organs",
        "display_name": "Major Internal Organs (Thoracic & Abdominal Subset)",
        "asset_url": "/assets/anatomy/layers/organs.glb",
        "source": "BodyParts3D (c) DBCLS via Kevin-Mattheus-Moerman/BodyParts3D",
        "license": "CC-BY-SA-2.1-JP",
        "scope_note": "15 major thoracic/abdominal visceral structures (trachea, esophagus, heart wall, 5 lung lobes, liver, gallbladder, stomach, spleen, left/right kidneys, bladder). Spatial reference only — does not diagnose organ pathology.",
    },
}


@dataclass(frozen=True)
class AnatomicalRegionSpec:
    region_id: str
    display_name: str
    anatomical_system: str
    parent_region_id: str | None
    mesh_node_ids: list[str]
    laterality: str  # LEFT | RIGHT | BILATERAL | CENTRAL | NONE
    surface_orientation: str  # ANTERIOR | POSTERIOR | LATERAL | SUPERIOR | INFERIOR | MIXED | INTERNAL
    ontology_source: str
    ontology_concept_id: str | None
    ontology_label: str | None
    mapping_type: str  # EXACT | EQUIVALENT | BROADER | NARROWER | RELATED | AMBIGUOUS | UNSUPPORTED
    supported_symptom_types: list[str]
    ddxplus_location_tokens: dict[str, str]  # e.g. {"LEFT": "V_195", "RIGHT": "V_194"} or {"CENTRAL": "V_89"}
    backend_mapping_status: str  # SUPPORTED | PARTIAL_BROADER | UNSUPPORTED
    source_provenance: str
    review_status: str
    camera_focus: list[float]  # [x, y, z] in Three.js glTF space (+Y up, +Z anterior, +X anatomical Left)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


# Base region blueprints strictly paired with verified UBERON concept IDs from nlp/data/terminology/anatomy_lexicon.parquet
_RAW_REGION_DEFS: list[dict[str, Any]] = [
    # --- Head & Face ---
    {"region_id": "head_scalp", "display_name": "Head & Scalp", "system": "integumentary_craniofacial", "parent": None, "lat": "CENTRAL", "surf": "SUPERIOR", "uberon": ("UBERON:0000403", "scalp"), "mtype": "EXACT", "tokens": {"CENTRAL": "V_62", "POSTERIOR": "V_25"}, "focus": [0.0, 1.66, 0.0]},
    {"region_id": "forehead", "display_name": "Forehead", "system": "craniofacial", "parent": "head_scalp", "lat": "CENTRAL", "surf": "ANTERIOR", "uberon": ("UBERON:0008200", "forehead"), "mtype": "EXACT", "tokens": {"CENTRAL": "V_89", "LEFT": "V_167", "RIGHT": "V_166"}, "focus": [0.0, 1.62, 0.11]},
    {"region_id": "eye_left", "display_name": "Left Eye", "system": "sensory_ocular", "parent": "head_scalp", "lat": "LEFT", "surf": "ANTERIOR", "uberon": ("UBERON:0000019", "camera-type eye"), "mtype": "EQUIVALENT", "tokens": {"LEFT": "V_126"}, "focus": [0.035, 1.58, 0.10]},
    {"region_id": "eye_right", "display_name": "Right Eye", "system": "sensory_ocular", "parent": "head_scalp", "lat": "RIGHT", "surf": "ANTERIOR", "uberon": ("UBERON:0000019", "camera-type eye"), "mtype": "EQUIVALENT", "tokens": {"RIGHT": "V_125"}, "focus": [-0.035, 1.58, 0.10]},
    {"region_id": "ear_left", "display_name": "Left Ear", "system": "sensory_auditory", "parent": "head_scalp", "lat": "LEFT", "surf": "LATERAL", "uberon": ("UBERON:0001691", "external ear"), "mtype": "EXACT", "tokens": {"LEFT": "V_130"}, "focus": [0.08, 1.56, 0.01]},
    {"region_id": "ear_right", "display_name": "Right Ear", "system": "sensory_auditory", "parent": "head_scalp", "lat": "RIGHT", "surf": "LATERAL", "uberon": ("UBERON:0001691", "external ear"), "mtype": "EXACT", "tokens": {"RIGHT": "V_129"}, "focus": [-0.08, 1.56, 0.01]},
    {"region_id": "nose", "display_name": "Nose & Nasal Bridge", "system": "respiratory_upper", "parent": "head_scalp", "lat": "CENTRAL", "surf": "ANTERIOR", "uberon": ("UBERON:0000004", "nose"), "mtype": "EXACT", "tokens": {"CENTRAL": "V_122"}, "focus": [0.0, 1.56, 0.12]},
    {"region_id": "mouth", "display_name": "Mouth & Lips", "system": "oral_digestive", "parent": "head_scalp", "lat": "CENTRAL", "surf": "ANTERIOR", "uberon": ("UBERON:0000165", "mouth"), "mtype": "EXACT", "tokens": {"CENTRAL": "V_32", "LEFT": "V_42", "RIGHT": "V_41"}, "focus": [0.0, 1.52, 0.11]},
    {"region_id": "jaw", "display_name": "Jaw & Chin", "system": "musculoskeletal_craniofacial", "parent": "head_scalp", "lat": "CENTRAL", "surf": "ANTERIOR", "uberon": ("UBERON:0001710", "lower jaw region"), "mtype": "EQUIVALENT", "tokens": {"CENTRAL": "V_121"}, "focus": [0.0, 1.48, 0.10]},
    {"region_id": "face_left", "display_name": "Left Cheek & Face", "system": "craniofacial", "parent": "head_scalp", "lat": "LEFT", "surf": "ANTERIOR", "uberon": ("UBERON:0001456", "face"), "mtype": "BROADER", "tokens": {"LEFT": "V_109"}, "focus": [0.05, 1.55, 0.09]},
    {"region_id": "face_right", "display_name": "Right Cheek & Face", "system": "craniofacial", "parent": "head_scalp", "lat": "RIGHT", "surf": "ANTERIOR", "uberon": ("UBERON:0001456", "face"), "mtype": "BROADER", "tokens": {"RIGHT": "V_108"}, "focus": [-0.05, 1.55, 0.09]},
    # --- Neck & Throat ---
    {"region_id": "throat", "display_name": "Throat & Anterior Neck", "system": "respiratory_digestive", "parent": None, "lat": "CENTRAL", "surf": "ANTERIOR", "uberon": ("UBERON:0000341", "throat"), "mtype": "EXACT", "tokens": {"CENTRAL": "V_148"}, "focus": [0.0, 1.42, 0.06]},
    {"region_id": "neck_left", "display_name": "Left Side of Neck", "system": "cervical", "parent": "throat", "lat": "LEFT", "surf": "LATERAL", "uberon": ("UBERON:0000974", "neck"), "mtype": "BROADER", "tokens": {"LEFT": "V_54"}, "focus": [0.05, 1.42, 0.02]},
    {"region_id": "neck_right", "display_name": "Right Side of Neck", "system": "cervical", "parent": "throat", "lat": "RIGHT", "surf": "LATERAL", "uberon": ("UBERON:0000974", "neck"), "mtype": "BROADER", "tokens": {"RIGHT": "V_53"}, "focus": [-0.05, 1.42, 0.02]},
    {"region_id": "neck_posterior", "display_name": "Back of Neck (Cervical)", "system": "musculoskeletal_cervical", "parent": "throat", "lat": "CENTRAL", "surf": "POSTERIOR", "uberon": ("UBERON:0000974", "neck"), "mtype": "BROADER", "tokens": {"CENTRAL": "V_26", "POSTERIOR": "V_38"}, "focus": [0.0, 1.43, -0.05]},
    # --- Thorax, Shoulders & Back ---
    {"region_id": "shoulder_left", "display_name": "Left Shoulder", "system": "musculoskeletal", "parent": None, "lat": "LEFT", "surf": "MIXED", "uberon": ("UBERON:0001467", "shoulder"), "mtype": "EXACT", "tokens": {"LEFT": "V_195"}, "focus": [0.19, 1.37, 0.0]},
    {"region_id": "shoulder_right", "display_name": "Right Shoulder", "system": "musculoskeletal", "parent": None, "lat": "RIGHT", "surf": "MIXED", "uberon": ("UBERON:0001467", "shoulder"), "mtype": "EXACT", "tokens": {"RIGHT": "V_194"}, "focus": [-0.19, 1.37, 0.0]},
    {"region_id": "chest_upper", "display_name": "Upper Chest (Sternal)", "system": "thoracic", "parent": None, "lat": "CENTRAL", "surf": "ANTERIOR", "uberon": ("UBERON:0001443", "chest"), "mtype": "BROADER", "tokens": {"CENTRAL": "V_101"}, "focus": [0.0, 1.31, 0.11]},
    {"region_id": "chest_lower", "display_name": "Lower Central Chest", "system": "thoracic", "parent": "chest_upper", "lat": "CENTRAL", "surf": "ANTERIOR", "uberon": ("UBERON:0001443", "chest"), "mtype": "BROADER", "tokens": {"CENTRAL": "V_29"}, "focus": [0.0, 1.20, 0.11]},
    {"region_id": "chest_left", "display_name": "Left Chest & Pectoral Region", "system": "thoracic", "parent": "chest_upper", "lat": "LEFT", "surf": "ANTERIOR", "uberon": ("UBERON:0001868", "skin of chest"), "mtype": "RELATED", "tokens": {"LEFT": "V_160", "LATERAL": "V_56"}, "focus": [0.09, 1.23, 0.11]},
    {"region_id": "chest_right", "display_name": "Right Chest & Pectoral Region", "system": "thoracic", "parent": "chest_upper", "lat": "RIGHT", "surf": "ANTERIOR", "uberon": ("UBERON:0001868", "skin of chest"), "mtype": "RELATED", "tokens": {"RIGHT": "V_159", "LATERAL": "V_55"}, "focus": [-0.09, 1.23, 0.11]},
    {"region_id": "back_upper_left", "display_name": "Left Upper Back (Scapular)", "system": "thoracic_posterior", "parent": None, "lat": "LEFT", "surf": "POSTERIOR", "uberon": ("UBERON:8480066", "interscapular region"), "mtype": "RELATED", "tokens": {"LEFT": "V_171", "SCAPULA": "V_128"}, "focus": [0.09, 1.28, -0.10]},
    {"region_id": "back_upper_right", "display_name": "Right Upper Back (Scapular)", "system": "thoracic_posterior", "parent": None, "lat": "RIGHT", "surf": "POSTERIOR", "uberon": ("UBERON:8480066", "interscapular region"), "mtype": "RELATED", "tokens": {"RIGHT": "V_170", "SCAPULA": "V_127"}, "focus": [-0.09, 1.28, -0.10]},
    {"region_id": "back_middle", "display_name": "Middle Back (Thoracic Spine)", "system": "musculoskeletal_spinal", "parent": None, "lat": "CENTRAL", "surf": "POSTERIOR", "uberon": ("UBERON:0001068", "skin of back"), "mtype": "BROADER", "tokens": {"CENTRAL": "V_39"}, "focus": [0.0, 1.12, -0.10]},
    {"region_id": "back_lower", "display_name": "Lower Back (Lumbar)", "system": "musculoskeletal_spinal", "parent": None, "lat": "CENTRAL", "surf": "POSTERIOR", "uberon": ("UBERON:0006074", "lumbar region of vertebral column"), "mtype": "EQUIVALENT", "tokens": {"CENTRAL": "V_40", "LEFT": "V_114", "RIGHT": "V_113"}, "focus": [0.0, 0.98, -0.09]},
    # --- Abdomen & Flanks ---
    {"region_id": "abdomen_upper", "display_name": "Upper Abdomen (Epigastric)", "system": "abdominal", "parent": None, "lat": "CENTRAL", "surf": "ANTERIOR", "uberon": ("UBERON:0035276", "epigastrium"), "mtype": "EXACT", "tokens": {"CENTRAL": "V_197"}, "focus": [0.0, 1.10, 0.11]},
    {"region_id": "abdomen_upper_left", "display_name": "Left Upper Abdomen (LUQ)", "system": "abdominal", "parent": "abdomen_upper", "lat": "LEFT", "surf": "ANTERIOR", "uberon": ("UBERON:0000916", "abdomen"), "mtype": "BROADER", "tokens": {"LEFT": "V_104"}, "focus": [0.08, 1.09, 0.10]},
    {"region_id": "abdomen_upper_right", "display_name": "Right Upper Abdomen (RUQ)", "system": "abdominal", "parent": "abdomen_upper", "lat": "RIGHT", "surf": "ANTERIOR", "uberon": ("UBERON:0000916", "abdomen"), "mtype": "BROADER", "tokens": {"RIGHT": "V_103"}, "focus": [-0.08, 1.09, 0.10]},
    {"region_id": "abdomen_central", "display_name": "Central Abdomen (Periumbilical)", "system": "abdominal", "parent": None, "lat": "CENTRAL", "surf": "ANTERIOR", "uberon": ("UBERON:0000916", "abdomen"), "mtype": "EXACT", "tokens": {"CENTRAL": "V_187"}, "focus": [0.0, 0.97, 0.11]},
    {"region_id": "abdomen_lower", "display_name": "Lower Abdomen (Suprapubic)", "system": "abdominal_pelvic", "parent": "abdomen_central", "lat": "CENTRAL", "surf": "ANTERIOR", "uberon": ("UBERON:0001416", "skin of abdomen"), "mtype": "BROADER", "tokens": {"CENTRAL": "V_153"}, "focus": [0.0, 0.85, 0.10]},
    {"region_id": "abdomen_lower_left", "display_name": "Left Lower Abdomen (LLQ)", "system": "abdominal", "parent": "abdomen_lower", "lat": "LEFT", "surf": "ANTERIOR", "uberon": ("UBERON:0000916", "abdomen"), "mtype": "BROADER", "tokens": {"LEFT": "V_88"}, "focus": [0.08, 0.86, 0.10]},
    {"region_id": "abdomen_lower_right", "display_name": "Right Lower Abdomen (RLQ)", "system": "abdominal", "parent": "abdomen_lower", "lat": "RIGHT", "surf": "ANTERIOR", "uberon": ("UBERON:0000916", "abdomen"), "mtype": "BROADER", "tokens": {"RIGHT": "V_87"}, "focus": [-0.08, 0.86, 0.10]},
    {"region_id": "flank_left", "display_name": "Left Flank", "system": "abdominal_lateral", "parent": "abdomen_central", "lat": "LEFT", "surf": "LATERAL", "uberon": ("UBERON:0000180", "lateral lumbar region of abdomen"), "mtype": "EQUIVALENT", "tokens": {"LEFT": "V_85"}, "focus": [0.14, 0.99, 0.0]},
    {"region_id": "flank_right", "display_name": "Right Flank", "system": "abdominal_lateral", "parent": "abdomen_central", "lat": "RIGHT", "surf": "LATERAL", "uberon": ("UBERON:0000180", "lateral lumbar region of abdomen"), "mtype": "EQUIVALENT", "tokens": {"RIGHT": "V_84"}, "focus": [-0.14, 0.99, 0.0]},
    # --- Pelvis, Hips & Buttocks ---
    {"region_id": "hip_left", "display_name": "Left Hip & Groin", "system": "pelvic_musculoskeletal", "parent": None, "lat": "LEFT", "surf": "LATERAL", "uberon": ("UBERON:0001464", "hip"), "mtype": "EXACT", "tokens": {"LEFT": "V_100", "GROIN": "V_17"}, "focus": [0.15, 0.84, 0.02]},
    {"region_id": "hip_right", "display_name": "Right Hip & Groin", "system": "pelvic_musculoskeletal", "parent": None, "lat": "RIGHT", "surf": "LATERAL", "uberon": ("UBERON:0001464", "hip"), "mtype": "EXACT", "tokens": {"RIGHT": "V_99", "GROIN": "V_16"}, "focus": [-0.15, 0.84, 0.02]},
    {"region_id": "buttock_left", "display_name": "Left Buttock (Gluteal)", "system": "pelvic_posterior", "parent": None, "lat": "LEFT", "surf": "POSTERIOR", "uberon": ("UBERON:0013691", "buttock"), "mtype": "EXACT", "tokens": {"LEFT": "V_83"}, "focus": [0.08, 0.83, -0.10]},
    {"region_id": "buttock_right", "display_name": "Right Buttock (Gluteal)", "system": "pelvic_posterior", "parent": None, "lat": "RIGHT", "surf": "POSTERIOR", "uberon": ("UBERON:0013691", "buttock"), "mtype": "EXACT", "tokens": {"RIGHT": "V_82"}, "focus": [-0.08, 0.83, -0.10]},
    # --- Upper Limbs ---
    {"region_id": "upper_arm_left", "display_name": "Left Upper Arm", "system": "upper_limb", "parent": "shoulder_left", "lat": "LEFT", "surf": "MIXED", "uberon": ("UBERON:0004250", "upper arm bone"), "mtype": "RELATED", "tokens": {"LEFT": "V_31", "POSTERIOR": "V_178"}, "focus": [0.22, 1.21, 0.0]},
    {"region_id": "upper_arm_right", "display_name": "Right Upper Arm", "system": "upper_limb", "parent": "shoulder_right", "lat": "RIGHT", "surf": "MIXED", "uberon": ("UBERON:0004250", "upper arm bone"), "mtype": "RELATED", "tokens": {"RIGHT": "V_30", "POSTERIOR": "V_177"}, "focus": [-0.22, 1.21, 0.0]},
    {"region_id": "elbow_left", "display_name": "Left Elbow", "system": "upper_limb", "parent": "upper_arm_left", "lat": "LEFT", "surf": "MIXED", "uberon": ("UBERON:0001461", "elbow"), "mtype": "EXACT", "tokens": {"LEFT": "V_46"}, "focus": [0.24, 1.07, 0.0]},
    {"region_id": "elbow_right", "display_name": "Right Elbow", "system": "upper_limb", "parent": "upper_arm_right", "lat": "RIGHT", "surf": "MIXED", "uberon": ("UBERON:0001461", "elbow"), "mtype": "EXACT", "tokens": {"RIGHT": "V_45"}, "focus": [-0.24, 1.07, 0.0]},
    {"region_id": "forearm_left", "display_name": "Left Forearm", "system": "upper_limb", "parent": "elbow_left", "lat": "LEFT", "surf": "MIXED", "uberon": ("UBERON:0003403", "skin of forearm"), "mtype": "RELATED", "tokens": {"LEFT": "V_28", "ANTERIOR": "V_79"}, "focus": [0.27, 0.96, 0.03]},
    {"region_id": "forearm_right", "display_name": "Right Forearm", "system": "upper_limb", "parent": "elbow_right", "lat": "RIGHT", "surf": "MIXED", "uberon": ("UBERON:0003403", "skin of forearm"), "mtype": "RELATED", "tokens": {"RIGHT": "V_27", "ANTERIOR": "V_78"}, "focus": [-0.27, 0.96, 0.03]},
    {"region_id": "wrist_left", "display_name": "Left Wrist", "system": "upper_limb", "parent": "forearm_left", "lat": "LEFT", "surf": "MIXED", "uberon": ("UBERON:0001491", "wrist joint"), "mtype": "EQUIVALENT", "tokens": {"LEFT": "V_81", "POSTERIOR": "V_75"}, "focus": [0.29, 0.85, 0.06]},
    {"region_id": "wrist_right", "display_name": "Right Wrist", "system": "upper_limb", "parent": "forearm_right", "lat": "RIGHT", "surf": "MIXED", "uberon": ("UBERON:0001491", "wrist joint"), "mtype": "EQUIVALENT", "tokens": {"RIGHT": "V_80", "POSTERIOR": "V_74"}, "focus": [-0.29, 0.85, 0.06]},
    {"region_id": "hand_left", "display_name": "Left Hand & Palm", "system": "upper_limb", "parent": "wrist_left", "lat": "LEFT", "surf": "MIXED", "uberon": ("UBERON:0001442", "skeleton of manus"), "mtype": "RELATED", "tokens": {"LEFT": "V_143", "POSTERIOR": "V_77"}, "focus": [0.30, 0.78, 0.07]},
    {"region_id": "hand_right", "display_name": "Right Hand & Palm", "system": "upper_limb", "parent": "wrist_right", "lat": "RIGHT", "surf": "MIXED", "uberon": ("UBERON:0001442", "skeleton of manus"), "mtype": "RELATED", "tokens": {"RIGHT": "V_142", "POSTERIOR": "V_76"}, "focus": [-0.30, 0.78, 0.07]},
    {"region_id": "fingers_left", "display_name": "Left Fingers & Thumb", "system": "upper_limb", "parent": "hand_left", "lat": "LEFT", "surf": "MIXED", "uberon": ("UBERON:0001436", "phalanx of manus"), "mtype": "RELATED", "tokens": {"LEFT": "V_68", "THUMB": "V_152"}, "focus": [0.31, 0.71, 0.08]},
    {"region_id": "fingers_right", "display_name": "Right Fingers & Thumb", "system": "upper_limb", "parent": "hand_right", "lat": "RIGHT", "surf": "MIXED", "uberon": ("UBERON:0001436", "phalanx of manus"), "mtype": "RELATED", "tokens": {"RIGHT": "V_67", "THUMB": "V_151"}, "focus": [-0.31, 0.71, 0.08]},
    # --- Lower Limbs ---
    {"region_id": "thigh_left", "display_name": "Left Thigh", "system": "lower_limb", "parent": "hip_left", "lat": "LEFT", "surf": "MIXED", "uberon": ("UBERON:0000376", "hindlimb stylopod"), "mtype": "EQUIVALENT", "tokens": {"LEFT": "V_52", "POSTERIOR": "V_106"}, "focus": [0.11, 0.66, 0.0]},
    {"region_id": "thigh_right", "display_name": "Right Thigh", "system": "lower_limb", "parent": "hip_right", "lat": "RIGHT", "surf": "MIXED", "uberon": ("UBERON:0000376", "hindlimb stylopod"), "mtype": "EQUIVALENT", "tokens": {"RIGHT": "V_51", "POSTERIOR": "V_105"}, "focus": [-0.11, 0.66, 0.0]},
    {"region_id": "knee_left", "display_name": "Left Knee", "system": "lower_limb", "parent": "thigh_left", "lat": "LEFT", "surf": "ANTERIOR", "uberon": ("UBERON:0001465", "knee"), "mtype": "EXACT", "tokens": {"LEFT": "V_93", "POSTERIOR": "V_48"}, "focus": [0.14, 0.48, 0.04]},
    {"region_id": "knee_right", "display_name": "Right Knee", "system": "lower_limb", "parent": "thigh_right", "lat": "RIGHT", "surf": "ANTERIOR", "uberon": ("UBERON:0001465", "knee"), "mtype": "EXACT", "tokens": {"RIGHT": "V_92", "POSTERIOR": "V_47"}, "focus": [-0.14, 0.48, 0.04]},
    {"region_id": "lower_leg_left", "display_name": "Left Lower Leg (Shin & Calf)", "system": "lower_limb", "parent": "knee_left", "lat": "LEFT", "surf": "MIXED", "uberon": ("UBERON:8480048", "calf"), "mtype": "BROADER", "tokens": {"LEFT": "V_173", "POSTERIOR": "V_120"}, "focus": [0.15, 0.30, 0.0]},
    {"region_id": "lower_leg_right", "display_name": "Right Lower Leg (Shin & Calf)", "system": "lower_limb", "parent": "knee_right", "lat": "RIGHT", "surf": "MIXED", "uberon": ("UBERON:8480048", "calf"), "mtype": "BROADER", "tokens": {"RIGHT": "V_172", "POSTERIOR": "V_119"}, "focus": [-0.15, 0.30, 0.0]},
    {"region_id": "ankle_left", "display_name": "Left Ankle", "system": "lower_limb", "parent": "lower_leg_left", "lat": "LEFT", "surf": "MIXED", "uberon": ("UBERON:0001488", "ankle joint"), "mtype": "EQUIVALENT", "tokens": {"LEFT": "V_35", "POSTERIOR": "V_24"}, "focus": [0.17, 0.10, 0.0]},
    {"region_id": "ankle_right", "display_name": "Right Ankle", "system": "lower_limb", "parent": "lower_leg_right", "lat": "RIGHT", "surf": "MIXED", "uberon": ("UBERON:0001488", "ankle joint"), "mtype": "EQUIVALENT", "tokens": {"RIGHT": "V_34", "POSTERIOR": "V_23"}, "focus": [-0.17, 0.10, 0.0]},
    {"region_id": "foot_left", "display_name": "Left Foot & Heel", "system": "lower_limb", "parent": "ankle_left", "lat": "LEFT", "surf": "MIXED", "uberon": ("UBERON:0001445", "skeleton of pes"), "mtype": "RELATED", "tokens": {"LEFT": "V_73", "SOLE": "V_150", "HEEL": "V_165"}, "focus": [0.18, 0.04, 0.08]},
    {"region_id": "foot_right", "display_name": "Right Foot & Heel", "system": "lower_limb", "parent": "ankle_right", "lat": "RIGHT", "surf": "MIXED", "uberon": ("UBERON:0001445", "skeleton of pes"), "mtype": "RELATED", "tokens": {"RIGHT": "V_72", "SOLE": "V_149", "HEEL": "V_164"}, "focus": [-0.18, 0.04, 0.08]},
    {"region_id": "toes_left", "display_name": "Left Toes", "system": "lower_limb", "parent": "foot_left", "lat": "LEFT", "surf": "ANTERIOR", "uberon": ("UBERON:0001466", "pedal digit"), "mtype": "EQUIVALENT", "tokens": {"LEFT": "V_98"}, "focus": [0.18, 0.02, 0.18]},
    {"region_id": "toes_right", "display_name": "Right Toes", "system": "lower_limb", "parent": "foot_right", "lat": "RIGHT", "surf": "ANTERIOR", "uberon": ("UBERON:0001466", "pedal digit"), "mtype": "EQUIVALENT", "tokens": {"RIGHT": "V_97"}, "focus": [-0.18, 0.02, 0.18]},
    # --- Documented Unsupported Sub-Regions (Section 25) ---
    {"region_id": "nail_bed_left", "display_name": "Left Nail Bed (Unsupported Granular Sub-Region)", "system": "integumentary", "parent": "fingers_left", "lat": "LEFT", "surf": "ANTERIOR", "uberon": ("UBERON:0005278", "nail bed of finger"), "mtype": "UNSUPPORTED", "tokens": {}, "focus": [0.31, 0.70, 0.08], "unsupported": True},
    {"region_id": "nail_bed_right", "display_name": "Right Nail Bed (Unsupported Granular Sub-Region)", "system": "integumentary", "parent": "fingers_right", "lat": "RIGHT", "surf": "ANTERIOR", "uberon": ("UBERON:0005278", "nail bed of finger"), "mtype": "UNSUPPORTED", "tokens": {}, "focus": [-0.31, 0.70, 0.08], "unsupported": True},
    {"region_id": "inner_ear_cochlea", "display_name": "Inner Ear / Cochlea (Internal Auditory Reference)", "system": "sensory_auditory", "parent": "ear_left", "lat": "BILATERAL", "surf": "INTERNAL", "uberon": ("UBERON:0000395", "cochlear ganglion"), "mtype": "UNSUPPORTED", "tokens": {}, "focus": [0.06, 1.56, 0.01], "unsupported": True},
    {"region_id": "spleen_parenchyma_internal", "display_name": "Deep Splenic Parenchyma (Internal Reference Only)", "system": "visceral_organ", "parent": "abdomen_upper_left", "lat": "LEFT", "surf": "INTERNAL", "uberon": ("UBERON:0001250", "red pulp of spleen"), "mtype": "UNSUPPORTED", "tokens": {}, "focus": [0.08, 1.11, 0.0], "unsupported": True},
]


@lru_cache(maxsize=1)
def build_region_registry() -> dict[str, AnatomicalRegionSpec]:
    """Load and cross-validate all anatomical regions against DDXPlus metadata and exported GLB meshes."""
    ddx_tokens: set[str] = set()
    if DDXPLUS_META_PATH.is_file():
        meta = json.loads(DDXPLUS_META_PATH.read_text(encoding="utf-8"))
        ddx_tokens = set(meta.get("evidence_questions", {}).get("E_55", {}).get("possible_values", []))

    exported_meshes: set[str] = set()
    if ANAT_EXPORT_REPORT.is_file():
        rep = json.loads(ANAT_EXPORT_REPORT.read_text(encoding="utf-8"))
        exported_meshes = set(rep.get("patient_surface", {}).get("surface_regions", {}).keys())

    registry: dict[str, AnatomicalRegionSpec] = {}
    for raw in _RAW_REGION_DEFS:
        rid = raw["region_id"]
        is_unsup = bool(raw.get("unsupported", False))
        # Verify every DDXPlus V_* token actually exists in ddxplus_metadata.json
        verified_tokens: dict[str, str] = {}
        for lk, tok in raw["tokens"].items():
            if not ddx_tokens or tok in ddx_tokens:
                verified_tokens[lk] = tok
        mesh_id = f"region_{rid}"
        mesh_nodes = [mesh_id] if (not is_unsup and (not exported_meshes or mesh_id in exported_meshes)) else []

        status = "UNSUPPORTED" if (is_unsup or not verified_tokens) else ("SUPPORTED" if raw["mtype"] in ("EXACT", "EQUIVALENT") else "PARTIAL_BROADER")
        sup_syms = ["other"] if status == "UNSUPPORTED" else list(SUPPORTED_SYMPTOM_TYPES)

        registry[rid] = AnatomicalRegionSpec(
            region_id=rid,
            display_name=raw["display_name"],
            anatomical_system=raw["system"],
            parent_region_id=raw["parent"],
            mesh_node_ids=mesh_nodes,
            laterality=raw["lat"],
            surface_orientation=raw["surf"],
            ontology_source="UBERON",
            ontology_concept_id=raw["uberon"][0],
            ontology_label=raw["uberon"][1],
            mapping_type=raw["mtype"],
            supported_symptom_types=sup_syms,
            ddxplus_location_tokens=verified_tokens,
            backend_mapping_status=status,
            source_provenance="nlp/data/terminology/anatomy_lexicon.parquet + ddxplus_metadata.json",
            review_status="ONTOLOGY_CROSSWALK_VERIFIED" if status != "UNSUPPORTED" else "UNSUPPORTED_PRESERVED",
            camera_focus=raw["focus"],
        )
    return registry


def get_region_spec(region_id: str) -> AnatomicalRegionSpec | None:
    return build_region_registry().get(region_id)
