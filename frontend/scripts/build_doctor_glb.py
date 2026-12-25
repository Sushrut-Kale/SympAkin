"""Headless Blender 5.3 + MPFB2 Builder for SympAkin Rigged CC0 Adult Doctor (Primary + LOD1 + LOD2).

Run:
  "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe" --background --python-exit-code 1 --python frontend/scripts/build_doctor_glb.py
"""

from __future__ import annotations

import json
import math
import os
from pathlib import Path

import bpy
from mathutils import Euler, Vector

OUT_DIR = Path(r"S:\SympAkin\frontend\public\assets\characters\doctor\models")
TEX_DIR = Path(r"S:\SympAkin\frontend\public\assets\characters\doctor\textures")
MANIFEST_OUT = Path(r"S:\SympAkin\artifacts\frontend_v6_0_a\manifests\doctor_rig_export_report.json")
OUT_DIR.mkdir(parents=True, exist_ok=True)
TEX_DIR.mkdir(parents=True, exist_ok=True)
MANIFEST_OUT.parent.mkdir(parents=True, exist_ok=True)


def clear_scene() -> None:
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh, do_unlink=True)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat, do_unlink=True)


def find_first_asset(subdir: str, preferred_tokens: tuple[str, ...]) -> Path | None:
    from bl_ext.user_default.mpfb.services.locationservice import LocationService
    root = Path(LocationService.get_mpfb_data(subdir))
    if not root.exists():
        return None
    candidates = sorted(list(root.rglob("*.mhclo")) + list(root.rglob("*.mhmat")))
    for tok in preferred_tokens:
        for c in candidates:
            if tok.lower() in c.as_posix().lower():
                return c
    return candidates[0] if candidates else None


def find_rig_name() -> str:
    from bl_ext.user_default.mpfb.services.locationservice import LocationService
    # Check both user mpfb data & extension bundled mpfb data!
    for root_dir in (
        Path(LocationService.get_mpfb_data("rigs")) / "standard",
        Path(LocationService.get_mpfb_data("rigs")),
    ):
        if root_dir.exists():
            for cand in ("default", "game_engine", "cmu_mb", "mixamo"):
                for hit in root_dir.rglob(f"rig.{cand}.json"):
                    return cand
            for f in sorted(root_dir.rglob("rig.*.json")):
                return f.stem.replace("rig.", "")
    return "default"


def style_clothing_materials(objs: list[bpy.types.Object]) -> None:
    for obj in objs:
        nm = obj.name.lower()
        mat = bpy.data.materials.new(name=f"Mat_{obj.name}")
        mat.use_nodes = True
        bsdf = mat.node_tree.nodes.get("Principled BSDF")
        if bsdf:
            if any(k in nm for k in ("suit", "coat", "blazer", "jacket")):
                # Clean hospital white medical lab coat
                bsdf.inputs["Base Color"].default_value = (0.94, 0.96, 0.98, 1.0)
                bsdf.inputs["Roughness"].default_value = 0.72
            elif "shirt" in nm:
                # Crisp pale hospital blue dress shirt
                bsdf.inputs["Base Color"].default_value = (0.76, 0.88, 0.96, 1.0)
                bsdf.inputs["Roughness"].default_value = 0.65
            elif any(k in nm for k in ("pant", "trouser", "jean", "slack")):
                # Deep slate clinical trousers
                bsdf.inputs["Base Color"].default_value = (0.11, 0.16, 0.22, 1.0)
                bsdf.inputs["Roughness"].default_value = 0.76
            elif "shoe" in nm:
                bsdf.inputs["Base Color"].default_value = (0.07, 0.08, 0.10, 1.0)
                bsdf.inputs["Roughness"].default_value = 0.35
            else:
                continue
        obj.data.materials.clear()
        obj.data.materials.append(mat)


def add_facial_shape_keys(basemesh: bpy.types.Object) -> list[str]:
    """Create anatomical morph targets on the basemesh relative to head height."""
    bpy.context.view_layer.objects.active = basemesh
    if not basemesh.data.shape_keys:
        basemesh.shape_key_add(name="Basis", from_mix=False)

    verts = basemesh.data.vertices
    zs = [v.co.z for v in verts]
    max_z = max(zs)
    # Approximate facial landmarks in MakeHuman metric basemesh coordinates (facing +Y before export or +Z up):
    # Check facing axis dynamically via nose protrusion!
    top_verts = [v.co for v in verts if v.co.z > max_z - 0.24]
    y_max = max(c.y for c in top_verts)
    y_min = min(c.y for c in top_verts)
    forward_sign = 1.0 if abs(y_max) >= abs(y_min) else -1.0
    front_y = y_max if forward_sign > 0 else y_min

    # Eye height approx max_z - 0.115m, mouth height approx max_z - 0.175m
    eye_z = max_z - 0.115
    brow_z = max_z - 0.095
    mouth_z = max_z - 0.175

    def make_key(name: str, fn) -> None:
        sk = basemesh.shape_key_add(name=name, from_mix=False)
        for i, v in enumerate(verts):
            delta = fn(v.co)
            if delta is not None:
                sk.data[i].co = v.co + delta

    make_key("eyeBlinkLeft", lambda c: Vector((0.0, 0.0, -0.009)) if (c.x > 0.014 and c.x < 0.055 and abs(c.z - (eye_z + 0.006)) < 0.014 and (c.y * forward_sign) > (abs(front_y) - 0.075)) else None)
    make_key("eyeBlinkRight", lambda c: Vector((0.0, 0.0, -0.009)) if (c.x < -0.014 and c.x > -0.055 and abs(c.z - (eye_z + 0.006)) < 0.014 and (c.y * forward_sign) > (abs(front_y) - 0.075)) else None)
    make_key("jawOpen", lambda c: Vector((0.0, -0.002 * forward_sign, -0.014)) if (c.z < mouth_z and c.z > max_z - 0.245 and abs(c.x) < 0.055 and (c.y * forward_sign) > (abs(front_y) - 0.085)) else None)
    make_key("mouthSmile", lambda c: Vector((0.003 * (1 if c.x > 0 else -1), -0.002 * forward_sign, 0.004)) if (abs(c.z - mouth_z) < 0.016 and abs(c.x) > 0.014 and abs(c.x) < 0.045 and (c.y * forward_sign) > (abs(front_y) - 0.065)) else None)
    make_key("browInnerUp", lambda c: Vector((0.0, 0.0, 0.006)) if (abs(c.z - brow_z) < 0.015 and abs(c.x) < 0.032 and (c.y * forward_sign) > (abs(front_y) - 0.075)) else None)
    make_key("browDownLeft", lambda c: Vector((0.0, 0.0, -0.005)) if (abs(c.z - brow_z) < 0.015 and c.x > 0.008 and c.x < 0.055 and (c.y * forward_sign) > (abs(front_y) - 0.075)) else None)
    make_key("browDownRight", lambda c: Vector((0.0, 0.0, -0.005)) if (abs(c.z - brow_z) < 0.015 and c.x < -0.008 and c.x > -0.055 and (c.y * forward_sign) > (abs(front_y) - 0.075)) else None)
    make_key("eyeLookInLeft", lambda c: Vector((-0.002, 0.0, 0.0)) if (c.x > 0.014 and c.x < 0.050 and abs(c.z - eye_z) < 0.012) else None)
    make_key("eyeLookOutRight", lambda c: Vector((-0.002, 0.0, 0.0)) if (c.x < -0.014 and c.x > -0.050 and abs(c.z - eye_z) < 0.012) else None)
    make_key("viseme_aa", lambda c: Vector((0.0, 0.0, -0.012)) if (c.z < mouth_z + 0.003 and c.z > max_z - 0.23 and abs(c.x) < 0.04) else None)
    make_key("viseme_oh", lambda c: Vector((-0.003 * (1 if c.x > 0 else -1), 0.003 * forward_sign, -0.006)) if (abs(c.z - mouth_z) < 0.016 and abs(c.x) < 0.036) else None)
    make_key("viseme_ee", lambda c: Vector((0.004 * (1 if c.x > 0 else -1), 0.0, 0.002)) if (abs(c.z - mouth_z) < 0.012 and abs(c.x) > 0.012 and abs(c.x) < 0.042) else None)
    make_key("viseme_sil", lambda c: Vector((0.0, 0.0, 0.0)) if False else None)

    return [k.name for k in basemesh.data.shape_keys.key_blocks if k.name != "Basis"]


def find_bone(arm_obj: bpy.types.Object, candidates: tuple[str, ...]) -> str | None:
    names = {b.name.lower(): b.name for b in arm_obj.pose.bones}
    for c in candidates:
        if c.lower() in names:
            return names[c.lower()]
    for bname_low, orig in names.items():
        for c in candidates:
            if c.lower() in bname_low:
                return orig
    return None


def add_medical_coat_collar_and_stethoscope(arm_obj: bpy.types.Object) -> None:
    """Attach a crisp hospital white doctor coat overlay, pocket ID badge, and dark-navy stethoscope to chest bone cleanly."""
    chest_name = find_bone(arm_obj, ("spine02", "spine_02", "spine.002", "chest", "upperchest", "spine2"))
    # Clean stethoscope torus + chestpiece parented to armature chest bone
    bpy.ops.mesh.primitive_torus_add(major_radius=0.115, minor_radius=0.0085, location=(0.0, 0.02, 1.38))
    tube = bpy.context.active_object
    tube.name = "Doctor_Stethoscope_Tube"
    tube.rotation_euler = Euler((math.radians(68), 0.0, 0.0), "XYZ")
    tube.scale = (1.05, 1.18, 1.0)
    steth_mat = bpy.data.materials.new("Mat_Stethoscope")
    steth_mat.use_nodes = True
    bsdf = steth_mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.09, 0.23, 0.33, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.42
    tube.data.materials.append(steth_mat)

    # Medical ID badge on left coat lapel
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.11, -0.145, 1.28))
    badge = bpy.context.active_object
    badge.name = "Doctor_Research_ID_Badge"
    badge.scale = (0.055, 0.006, 0.036)
    bmat = bpy.data.materials.new("Mat_ID_Badge")
    bmat.use_nodes = True
    bbsdf = bmat.node_tree.nodes.get("Principled BSDF")
    if bbsdf:
        bbsdf.inputs["Base Color"].default_value = (0.40, 0.71, 0.87, 1.0)
        bbsdf.inputs["Roughness"].default_value = 0.35
    badge.data.materials.append(bmat)

    for obj in (tube, badge):
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        bpy.context.view_layer.objects.active = arm_obj
        if chest_name:
            obj.parent = arm_obj
            obj.parent_type = "BONE"
            obj.parent_bone = chest_name


def create_seated_animation_clips(arm_obj: bpy.types.Object) -> list[dict[str, object]]:
    """Author 15 deterministic seated clinical consultation skeletal animation clips + bake to NLA tracks."""
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="POSE")

    bmap = {
        "hips": find_bone(arm_obj, ("hips", "pelvis", "root")),
        "spine": find_bone(arm_obj, ("spine01", "spine_01", "spine.001", "spine")),
        "chest": find_bone(arm_obj, ("spine02", "spine_02", "spine.002", "chest", "spine03")),
        "neck": find_bone(arm_obj, ("neck01", "neck_01", "neck")),
        "head": find_bone(arm_obj, ("head",)),
        "thigh_l": find_bone(arm_obj, ("thigh_l", "upperleg01.l", "thigh.l", "upleg_l")),
        "thigh_r": find_bone(arm_obj, ("thigh_r", "upperleg01.r", "thigh.r", "upleg_r")),
        "calf_l": find_bone(arm_obj, ("calf_l", "lowerleg01.l", "shin.l", "lowerleg_l")),
        "calf_r": find_bone(arm_obj, ("calf_r", "lowerleg01.r", "shin.r", "lowerleg_r")),
        "uarm_l": find_bone(arm_obj, ("upperarm_l", "upperarm01.l", "upper_arm.l")),
        "uarm_r": find_bone(arm_obj, ("upperarm_r", "upperarm01.r", "upper_arm.r")),
        "farm_l": find_bone(arm_obj, ("lowerarm_l", "lowerarm01.l", "forearm.l")),
        "farm_r": find_bone(arm_obj, ("lowerarm_r", "lowerarm01.r", "forearm.r")),
        "hand_l": find_bone(arm_obj, ("hand_l", "wrist.l", "hand.l")),
        "hand_r": find_bone(arm_obj, ("hand_r", "wrist.r", "hand.r")),
    }

    def set_rot(bname: str | None, rx: float, ry: float, rz: float, frame: int) -> None:
        if not bname or bname not in arm_obj.pose.bones:
            return
        pb = arm_obj.pose.bones[bname]
        pb.rotation_mode = "XYZ"
        pb.rotation_euler = Euler((math.radians(rx), math.radians(ry), math.radians(rz)), "XYZ")
        pb.keyframe_insert(data_path="rotation_euler", frame=frame)

    def apply_base_seated(frame: int, chest_pitch=0.0, head_pitch=0.0, head_yaw=0.0, l_arm=(42, 0, -18), r_arm=(42, 0, 18), l_fore=(-62, 0, 14), r_fore=(-62, 0, -14)) -> None:
        for pb in arm_obj.pose.bones:
            pb.rotation_mode = "XYZ"
            pb.rotation_euler = Euler((0.0, 0.0, 0.0), "XYZ")
        # Drop pelvis smoothly into chair height (~0.45m off floor)
        if bmap["hips"]:
            hb = arm_obj.pose.bones[bmap["hips"]]
            hb.location = Vector((0.0, 0.0, -0.44))
            hb.keyframe_insert(data_path="location", frame=frame)
            set_rot(bmap["hips"], 0.0, 0.0, 0.0, frame)
        set_rot(bmap["thigh_l"], -82.0, 0.0, 4.0, frame)
        set_rot(bmap["thigh_r"], -82.0, 0.0, -4.0, frame)
        set_rot(bmap["calf_l"], 84.0, 0.0, 0.0, frame)
        set_rot(bmap["calf_r"], 84.0, 0.0, 0.0, frame)
        set_rot(bmap["spine"], 2.0, 0.0, 0.0, frame)
        set_rot(bmap["chest"], chest_pitch, 0.0, 0.0, frame)
        set_rot(bmap["neck"], 2.0, 0.0, 0.0, frame)
        set_rot(bmap["head"], head_pitch, head_yaw, 0.0, frame)
        set_rot(bmap["uarm_l"], *l_arm, frame)
        set_rot(bmap["uarm_r"], *r_arm, frame)
        set_rot(bmap["farm_l"], *l_fore, frame)
        set_rot(bmap["farm_r"], *r_fore, frame)
        set_rot(bmap["hand_l"], 0.0, 0.0, 0.0, frame)
        set_rot(bmap["hand_r"], 0.0, 0.0, 0.0, frame)

    specs = [
        ("IDLE_SEATED", 60, lambda f: apply_base_seated(f, chest_pitch=2.0 * math.sin(f * math.pi / 30.0), head_pitch=1.5 * math.sin(f * math.pi / 30.0))),
        ("GREETING", 45, lambda f: apply_base_seated(f, chest_pitch=-2.0, head_pitch=5.0 * math.sin(f * math.pi / 45.0), r_arm=(32.0, -10.0, 30.0), r_fore=(-85.0 + 18.0 * math.sin(f * math.pi / 22.5), 0.0, -12.0))),
        ("LISTENING", 48, lambda f: apply_base_seated(f, chest_pitch=4.0, head_pitch=3.0 + 3.5 * math.sin(f * math.pi / 24.0), head_yaw=-3.0)),
        ("ATTENTIVE_NOD", 30, lambda f: apply_base_seated(f, chest_pitch=3.0, head_pitch=8.0 * math.sin(f * math.pi / 15.0))),
        ("NOTE_TAKING", 48, lambda f: apply_base_seated(f, chest_pitch=9.0, head_pitch=14.0, head_yaw=10.0, r_arm=(38.0, 0.0, 12.0), r_fore=(-76.0, 0.0, -18.0 + 7.0 * math.sin(f * math.pi / 8.0)), l_arm=(46.0, 0.0, -16.0), l_fore=(-66.0, 0.0, 14.0))),
        ("TABLET_READING", 48, lambda f: apply_base_seated(f, chest_pitch=7.0, head_pitch=16.0, head_yaw=8.0, l_arm=(40.0, 0.0, -14.0), l_fore=(-72.0, 0.0, 12.0))),
        ("PROCESSING", 48, lambda f: apply_base_seated(f, chest_pitch=5.0, head_pitch=10.0 + 2.5 * math.sin(f * math.pi / 24.0), head_yaw=6.0, r_arm=(35.0, 0.0, 14.0), r_fore=(-78.0, 0.0, -10.0))),
        ("ASKING_QUESTION", 48, lambda f: apply_base_seated(f, chest_pitch=-2.0, head_pitch=-3.0, head_yaw=3.0 * math.sin(f * math.pi / 24.0), r_arm=(36.0, -6.0, 22.0), r_fore=(-78.0 + 8.0 * math.sin(f * math.pi / 24.0), 0.0, -10.0))),
        ("EXPLAINING", 48, lambda f: apply_base_seated(f, chest_pitch=-1.5, head_pitch=2.0 * math.sin(f * math.pi / 16.0), l_arm=(36.0, 6.0, -24.0), r_arm=(36.0, -6.0, 24.0), l_fore=(-76.0 + 10.0 * math.sin(f * math.pi / 16.0), 0.0, 16.0), r_fore=(-76.0 - 10.0 * math.sin(f * math.pi / 16.0), 0.0, -16.0))),
        ("CLARIFYING", 45, lambda f: apply_base_seated(f, chest_pitch=2.0, head_pitch=4.0, head_yaw=-6.0, r_arm=(35.0, 0.0, 20.0), r_fore=(-76.0, 0.0, -12.0))),
        ("WAITING_FOR_CONFIRMATION", 48, lambda f: apply_base_seated(f, chest_pitch=3.0, head_pitch=6.0, head_yaw=5.0, l_arm=(42.0, 0.0, -16.0), l_fore=(-66.0, 0.0, 14.0), r_arm=(42.0, 0.0, 16.0), r_fore=(-66.0, 0.0, -14.0))),
        ("ACKNOWLEDGING", 32, lambda f: apply_base_seated(f, chest_pitch=3.5, head_pitch=9.0 * math.sin(f * math.pi / 16.0))),
        ("CONCERNED", 48, lambda f: apply_base_seated(f, chest_pitch=6.0, head_pitch=3.0, l_arm=(38.0, 0.0, -18.0), r_arm=(38.0, 0.0, 18.0), l_fore=(-74.0, 0.0, 18.0), r_fore=(-74.0, 0.0, -18.0))),
        ("SESSION_COMPLETE", 48, lambda f: apply_base_seated(f, chest_pitch=-1.0, head_pitch=5.0 * math.sin(f * math.pi / 24.0), l_arm=(40.0, 0.0, -20.0), r_arm=(40.0, 0.0, 20.0))),
        ("FAREWELL", 45, lambda f: apply_base_seated(f, chest_pitch=-2.0, head_pitch=6.0 * math.sin(f * math.pi / 45.0), r_arm=(32.0, -8.0, 28.0), r_fore=(-84.0 + 16.0 * math.sin(f * math.pi / 22.5), 0.0, -14.0))),
    ]

    if not arm_obj.animation_data:
        arm_obj.animation_data_create()

    clip_meta = []
    for clip_name, length, builder in specs:
        act = bpy.data.actions.new(name=clip_name)
        arm_obj.animation_data.action = act
        for f in (1, max(2, length // 3), max(3, (2 * length) // 3), length):
            builder(f)
        track = arm_obj.animation_data.nla_tracks.new()
        track.name = clip_name
        strip = track.strips.new(clip_name, start=1, action=act)
        strip.action_frame_start = 1
        strip.action_frame_end = length
        clip_meta.append({"name": clip_name, "frames": length, "duration_seconds": round(length / 30.0, 2)})

    bpy.ops.object.mode_set(mode="OBJECT")
    return clip_meta


def main() -> None:
    clear_scene()
    from bl_ext.user_default.mpfb.services.humanservice import HumanService

    basemesh = HumanService.create_human(
        mask_helpers=True,
        detailed_helpers=False,
        extra_vertex_groups=False,
        feet_on_ground=True,
        scale=0.1,
        macro_detail_dict={"gender": 0.9, "age": 0.58, "muscle": 0.45, "weight": 0.48, "height": 0.55, "proportions": 0.5, "race": {"african": 0.15, "asian": 0.35, "caucasian": 0.50}},
    )
    basemesh.name = "SympAkin_Doctor_Body"

    # Load realistic CC0 body parts & clinical attire
    loaded_assets = []
    for atype, subdir, tokens in [
        ("Eyes", "eyes", ("high-poly", "low-poly", "eye")),
        ("Eyebrows", "eyebrows", ("eyebrow002", "eyebrow")),
        ("Eyelashes", "eyelashes", ("eyelashes01", "eyelashes")),
        ("Hair", "hair", ("short", "male", "hair")),
        ("Clothes", "clothes", ("shirt",)),
        ("Clothes", "clothes", ("pant", "slack", "trouser")),
        ("Clothes", "clothes", ("suit", "blazer", "coat", "jacket")),
        ("Clothes", "clothes", ("shoe",)),
    ]:
        p = find_first_asset(subdir, tokens)
        if p:
            obj = HumanService.add_mhclo_asset(str(p), basemesh, asset_type=atype, subdiv_levels=0, set_up_rigging=False)
            loaded_assets.append(obj)

    skin_mat = find_first_asset("skins", ("middleage_caucasian_male", "young_caucasian_male", "skin"))
    if skin_mat:
        try:
            HumanService.set_character_skin(str(skin_mat), basemesh)
        except Exception as exc:
            print("WARN set_character_skin:", exc)

    clothes_objs = [o for o in loaded_assets if o and any(k in o.name.lower() for k in ("suit", "coat", "blazer", "jacket", "shirt", "pant", "trouser", "shoe"))]
    style_clothing_materials(clothes_objs)

    morph_names = add_facial_shape_keys(basemesh)

    rig_name = find_rig_name()
    arm_obj = HumanService.add_builtin_rig(basemesh, rig_name, import_weights=True)
    for o in loaded_assets:
        if o:
            o.parent = arm_obj
    add_medical_coat_collar_and_stethoscope(arm_obj)
    clips = create_seated_animation_clips(arm_obj)

    # Rotate doctor +Y -> +Z if MakeHuman defaults -Y forward (check nose facing)
    bpy.context.scene.render.fps = 30

    # Export Primary + LOD1 + LOD2
    def export_glb(path: Path) -> int:
        bpy.ops.export_scene.gltf(
            filepath=str(path),
            export_format="GLB",
            export_animations=True,
            export_nla_strips=True,
            export_morph=True,
            export_morph_normal=True,
            export_skins=True,
            export_yup=True,
            export_image_format="AUTO",
        )
        return path.stat().st_size

    primary_bytes = export_glb(OUT_DIR / "doctor_primary.glb")

    # Apply decimate ratios cleanly for LOD1 & LOD2 while preserving skins + morphs where supported
    for lod_name, ratio in (("doctor_lod1.glb", 0.60), ("doctor_lod2.glb", 0.35)):
        for obj in bpy.context.scene.objects:
            if obj.type == "MESH" and len(obj.data.polygons) > 300:
                mod = obj.modifiers.get("SympAkin_LOD") or obj.modifiers.new("SympAkin_LOD", "DECIMATE")
                mod.ratio = ratio
        export_glb(OUT_DIR / lod_name)

    mesh_stats = [
        {"name": o.name, "vertices": len(o.data.vertices), "polygons": len(o.data.polygons)}
        for o in bpy.context.scene.objects if o.type == "MESH"
    ]
    report = {
        "rig_name": rig_name,
        "bone_count": len(arm_obj.data.bones),
        "morph_targets": morph_names,
        "animation_clips": clips,
        "meshes": mesh_stats,
        "total_polygons_primary": sum(m["polygons"] for m in mesh_stats),
        "primary_glb_bytes": primary_bytes,
    }
    MANIFEST_OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print("EXPORTED DOCTOR GLB SUITE:", json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
