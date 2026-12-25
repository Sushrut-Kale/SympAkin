"""Headless Blender 5.3 + MPFB2 Builder for SympAkin Rigged CC0 Adult Doctor (Primary + LOD1 + LOD2).

Run:
  "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe" --background --python-exit-code 1 --python S:/SympAkin/frontend/scripts/build_doctor_glb.py
"""

from __future__ import annotations

import json
import math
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


def find_asset_file(subdir: str, preferred_tokens: tuple[str, ...], exts: tuple[str, ...] = (".mhclo", ".mhmat")) -> Path | None:
    from bl_ext.user_default.mpfb.services.locationservice import LocationService

    search_roots: list[Path] = []
    for getter in (LocationService.get_user_data, LocationService.get_mpfb_data):
        try:
            p = Path(getter(subdir))
            if p.exists() and p not in search_roots:
                search_roots.append(p)
        except Exception:
            pass

    candidates: list[Path] = []
    for root in search_roots:
        for ext in exts:
            candidates.extend(sorted(root.rglob(f"*{ext}")))

    for tok in preferred_tokens:
        tok_low = tok.lower()
        for c in candidates:
            if c.name.lower() == tok_low:
                return c
    for tok in preferred_tokens:
        tok_low = tok.lower()
        for c in candidates:
            if f"/{tok_low}" in c.as_posix().lower() or c.parent.name.lower() == tok_low:
                return c
    return candidates[0] if candidates else None


def find_rig_name() -> str:
    from bl_ext.user_default.mpfb.services.locationservice import LocationService

    for getter in (LocationService.get_user_data, LocationService.get_mpfb_data):
        for sub in ("rigs/standard", "rigs"):
            try:
                root = Path(getter(sub))
            except Exception:
                continue
            if root.exists():
                for cand in ("default", "game_engine", "cmu_mb"):
                    if list(root.rglob(f"rig.{cand}.json")):
                        return cand
    return "default"


def make_pbr_material(name: str, rgba: tuple[float, float, float, float], roughness: float = 0.65, metallic: float = 0.0) -> bpy.types.Material:
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = rgba
        bsdf.inputs["Roughness"].default_value = roughness
        if "Metallic" in bsdf.inputs:
            bsdf.inputs["Metallic"].default_value = metallic
    return mat


def style_clothing_materials(clothes_objs: list[bpy.types.Object]) -> None:
    mat_coat = make_pbr_material("Mat_Doctor_WhiteCoat", (0.94, 0.96, 0.985, 1.0), roughness=0.68)
    mat_shirt = make_pbr_material("Mat_Doctor_SkyShirt", (0.72, 0.86, 0.95, 1.0), roughness=0.62)
    mat_tie = make_pbr_material("Mat_Doctor_ClinicalTie", (0.14, 0.44, 0.64, 1.0), roughness=0.48)
    mat_pants = make_pbr_material("Mat_Doctor_SlateTrousers", (0.12, 0.17, 0.23, 1.0), roughness=0.74)
    mat_shoes = make_pbr_material("Mat_Doctor_DressShoes", (0.07, 0.08, 0.10, 1.0), roughness=0.36)

    for obj in clothes_objs:
        if not obj or obj.type != "MESH":
            continue
        nm = obj.name.lower()
        mesh = obj.data
        if "shoe" in nm:
            mesh.materials.clear()
            mesh.materials.append(mat_shoes)
            continue

        if "suit" in nm or "jacket" in nm:
            import bmesh

            mesh.materials.clear()
            mesh.materials.append(mat_coat)
            mesh.materials.append(mat_pants)
            mesh.materials.append(mat_shirt)
            mesh.materials.append(mat_tie)
            verts = mesh.vertices

            # Split connected topological mesh islands cleanly so trousers never zig-zag against coat hem
            bm = bmesh.new()
            bm.from_mesh(mesh)
            bm.verts.ensure_lookup_table()
            bm.faces.ensure_lookup_table()
            visited = set()
            islands: list[tuple[float, float, set[int]]] = []
            for f in bm.faces:
                if f.index in visited:
                    continue
                stack = [f]
                comp_faces: set[int] = set()
                min_z = 999.0
                max_z = -999.0
                while stack:
                    cur = stack.pop()
                    if cur.index in visited:
                        continue
                    visited.add(cur.index)
                    comp_faces.add(cur.index)
                    for v in cur.verts:
                        min_z = min(min_z, v.co.z)
                        max_z = max(max_z, v.co.z)
                        for lf in v.link_faces:
                            if lf.index not in visited:
                                stack.append(lf)
                islands.append((min_z, max_z, comp_faces))
            bm.free()

            trouser_faces: set[int] = set()
            for min_z, _max_z, comp_faces in islands:
                if min_z < 0.35:
                    trouser_faces.update(comp_faces)

            for poly in mesh.polygons:
                center = sum((verts[vi].co for vi in poly.vertices), Vector((0.0, 0.0, 0.0))) / len(poly.vertices)
                if poly.index in trouser_faces:
                    poly.material_index = 1  # dark slate trousers (full clean leg geometry)
                elif abs(center.x) < 0.068 and center.z > 1.18 and center.y < -0.065:
                    if abs(center.x) < 0.022 and center.z < 1.37:
                        poly.material_index = 3  # clinical blue tie
                    else:
                        poly.material_index = 2  # pale blue dress shirt
                else:
                    poly.material_index = 0  # clean hospital white lab coat
        elif "pant" in nm or "trouser" in nm:
            mesh.materials.clear()
            mesh.materials.append(mat_pants)
        elif "shirt" in nm:
            mesh.materials.clear()
            mesh.materials.append(mat_shirt)


def make_textured_pbr_material(
    name: str,
    image_path: Path,
    roughness: float = 0.56,
    tint: tuple[float, float, float, float] | None = None,
) -> bpy.types.Material:
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(str(image_path), check_existing=True)
    if bsdf:
        if tint is not None:
            mix = nt.nodes.new("ShaderNodeMix")
            mix.data_type = "RGBA"
            mix.blend_type = "MULTIPLY"
            mix.inputs["Factor"].default_value = 1.0
            mix.inputs[7].default_value = tint
            nt.links.new(tex.outputs["Color"], mix.inputs[6])
            nt.links.new(mix.outputs[2], bsdf.inputs["Base Color"])
        else:
            nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
        bsdf.inputs["Roughness"].default_value = roughness
        if "Alpha" in bsdf.inputs:
            bsdf.inputs["Alpha"].default_value = 1.0
    if hasattr(mat, "blend_method"):
        mat.blend_method = "OPAQUE"
    return mat


def style_hair_eyebrows_eyes(loaded_objs: list[bpy.types.Object]) -> None:
    mat_hair = make_pbr_material("Mat_Doctor_Hair", (0.08, 0.06, 0.05, 1.0), roughness=0.58)
    mat_teeth = make_pbr_material("Mat_Doctor_Teeth", (0.92, 0.90, 0.86, 1.0), roughness=0.32)
    eye_tex = find_asset_file("eyes", ("brown_eye_02.png",), exts=(".png",))
    mat_eyes = (
        make_textured_pbr_material("Mat_Doctor_BrownEyes", eye_tex, roughness=0.14)
        if eye_tex
        else make_pbr_material("Mat_Doctor_BrownEyes", (0.24, 0.16, 0.11, 1.0), roughness=0.18)
    )
    for obj in loaded_objs:
        if not obj or obj.type != "MESH":
            continue
        nm = obj.name.lower()
        if any(k in nm for k in ("hair", "short", "eyebrow", "eyelash")):
            obj.data.materials.clear()
            obj.data.materials.append(mat_hair)
        elif "eye" in nm:
            obj.data.materials.clear()
            obj.data.materials.append(mat_eyes)
        elif "teeth" in nm:
            obj.data.materials.clear()
            obj.data.materials.append(mat_teeth)

    # Also add subtle glossy dark-brown pupils centered on both eyes so gaze is unmistakable
    eye_obj = next((o for o in loaded_objs if o and "low-poly" in o.name.lower() or (o and o.name.lower().endswith(".high-poly"))), None)
    if eye_obj and eye_obj.type == "MESH":
        verts = eye_obj.data.vertices
        ys = [v.co.y for v in verts]
        front_y = min(ys)
        xs = [v.co.x for v in verts]
        zs = [v.co.z for v in verts]
        cx_l = sum(v.co.x for v in verts if v.co.x > 0) / max(1, sum(1 for v in verts if v.co.x > 0))
        cx_r = sum(v.co.x for v in verts if v.co.x < 0) / max(1, sum(1 for v in verts if v.co.x < 0))
        cz = sum(zs) / max(1, len(zs))
        mat_iris = make_pbr_material("Mat_Doctor_Iris", (0.12, 0.08, 0.05, 1.0), roughness=0.10)
        mat_sclera = make_pbr_material("Mat_Doctor_Sclera", (0.94, 0.94, 0.95, 1.0), roughness=0.18)
        eye_obj.data.materials.clear()
        eye_obj.data.materials.append(mat_sclera)
        eye_obj.data.materials.append(mat_iris)
        for poly in eye_obj.data.polygons:
            c = sum((verts[vi].co for vi in poly.vertices), Vector((0.0, 0.0, 0.0))) / len(poly.vertices)
            cx = cx_l if c.x > 0 else cx_r
            dist_center = math.hypot(c.x - cx, c.z - cz)
            if c.y < front_y + 0.0045 and dist_center < 0.0068:
                poly.material_index = 1
            else:
                poly.material_index = 0


def delete_makehuman_helpers(basemesh: bpy.types.Object) -> int:
    """Permanently delete HelperGeometry & JointCubes vertices and remove the Hide helpers MASK modifier."""
    import bmesh

    for m in list(basemesh.modifiers):
        if m.type == "MASK":
            basemesh.modifiers.remove(m)

    target_vg_indices = {
        vg.index for vg in basemesh.vertex_groups
        if vg.name in ("HelperGeometry", "JointCubes") or vg.name.startswith("helper-") or vg.name.startswith("joint-")
    }
    if not target_vg_indices:
        return 0

    bpy.context.view_layer.objects.active = basemesh
    bm = bmesh.new()
    bm.from_mesh(basemesh.data)
    dlayer = bm.verts.layers.deform.active
    to_del = []
    if dlayer:
        for v in bm.verts:
            if any(g in target_vg_indices for g in v[dlayer].keys()):
                to_del.append(v)
    removed = len(to_del)
    if to_del:
        bmesh.ops.delete(bm, geom=to_del, context="VERTS")
        bm.to_mesh(basemesh.data)
        basemesh.data.update()
    bm.free()
    return removed


def add_facial_shape_keys(basemesh: bpy.types.Object) -> list[str]:
    """Create anatomical morph targets on the baked basemesh."""
    bpy.context.view_layer.objects.active = basemesh
    if not basemesh.data.shape_keys:
        basemesh.shape_key_add(name="Basis", from_mix=False)

    verts = basemesh.data.vertices
    zs = [v.co.z for v in verts]
    max_z = max(zs)
    top_verts = [v.co for v in verts if v.co.z > max_z - 0.24]
    y_max = max(c.y for c in top_verts)
    y_min = min(c.y for c in top_verts)
    forward_sign = 1.0 if abs(y_max) >= abs(y_min) else -1.0
    front_y = y_max if forward_sign > 0 else y_min

    eye_z = max_z - 0.115
    brow_z = max_z - 0.095
    mouth_z = max_z - 0.175

    def make_key(name: str, fn) -> None:
        sk = basemesh.shape_key_add(name=name, from_mix=False)
        for i, v in enumerate(verts):
            delta = fn(v.co)
            if delta is not None:
                sk.data[i].co = v.co + delta

    make_key("eyeBlinkLeft", lambda c: Vector((0.0, 0.0, -0.009)) if (0.014 < c.x < 0.055 and abs(c.z - (eye_z + 0.006)) < 0.014 and (c.y * forward_sign) > (abs(front_y) - 0.075)) else None)
    make_key("eyeBlinkRight", lambda c: Vector((0.0, 0.0, -0.009)) if (-0.055 < c.x < -0.014 and abs(c.z - (eye_z + 0.006)) < 0.014 and (c.y * forward_sign) > (abs(front_y) - 0.075)) else None)
    make_key("jawOpen", lambda c: Vector((0.0, -0.002 * forward_sign, -0.014)) if (max_z - 0.245 < c.z < mouth_z and abs(c.x) < 0.055 and (c.y * forward_sign) > (abs(front_y) - 0.085)) else None)
    make_key("mouthSmile", lambda c: Vector((0.003 * (1 if c.x > 0 else -1), -0.002 * forward_sign, 0.004)) if (abs(c.z - mouth_z) < 0.016 and 0.014 < abs(c.x) < 0.045 and (c.y * forward_sign) > (abs(front_y) - 0.065)) else None)
    make_key("browInnerUp", lambda c: Vector((0.0, 0.0, 0.006)) if (abs(c.z - brow_z) < 0.015 and abs(c.x) < 0.032 and (c.y * forward_sign) > (abs(front_y) - 0.075)) else None)
    make_key("browDownLeft", lambda c: Vector((0.0, 0.0, -0.005)) if (abs(c.z - brow_z) < 0.015 and 0.008 < c.x < 0.055 and (c.y * forward_sign) > (abs(front_y) - 0.075)) else None)
    make_key("browDownRight", lambda c: Vector((0.0, 0.0, -0.005)) if (abs(c.z - brow_z) < 0.015 and -0.055 < c.x < -0.008 and (c.y * forward_sign) > (abs(front_y) - 0.075)) else None)
    make_key("eyeLookInLeft", lambda c: Vector((-0.002, 0.0, 0.0)) if (0.014 < c.x < 0.050 and abs(c.z - eye_z) < 0.012) else None)
    make_key("eyeLookOutRight", lambda c: Vector((-0.002, 0.0, 0.0)) if (-0.050 < c.x < -0.014 and abs(c.z - eye_z) < 0.012) else None)
    make_key("viseme_aa", lambda c: Vector((0.0, 0.0, -0.012)) if (max_z - 0.23 < c.z < mouth_z + 0.003 and abs(c.x) < 0.04) else None)
    make_key("viseme_oh", lambda c: Vector((-0.003 * (1 if c.x > 0 else -1), 0.003 * forward_sign, -0.006)) if (abs(c.z - mouth_z) < 0.016 and abs(c.x) < 0.036) else None)
    make_key("viseme_ee", lambda c: Vector((0.004 * (1 if c.x > 0 else -1), 0.0, 0.002)) if (abs(c.z - mouth_z) < 0.012 and 0.012 < abs(c.x) < 0.042) else None)
    make_key("viseme_sil", lambda c: None)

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


def add_stethoscope_and_badge(arm_obj: bpy.types.Object) -> None:
    chest_name = find_bone(arm_obj, ("spine01", "spine02", "spine03", "chest"))

    # Draped clinical stethoscope collar resting snugly on coat collar/shoulders
    bpy.ops.mesh.primitive_torus_add(major_radius=0.088, minor_radius=0.0075, location=(0.0, 0.015, 1.315))
    tube = bpy.context.active_object
    tube.name = "Doctor_Stethoscope_Tube"
    tube.rotation_euler = Euler((math.radians(46), 0.0, 0.0), "XYZ")
    tube.scale = (1.02, 1.24, 1.0)
    tube.data.materials.append(make_pbr_material("Mat_Stethoscope", (0.09, 0.23, 0.34, 1.0), roughness=0.40, metallic=0.15))

    # Brushed steel diaphragm resting cleanly on right chest lapel
    bpy.ops.mesh.primitive_cylinder_add(radius=0.018, depth=0.007, location=(-0.072, -0.142, 1.215))
    bell = bpy.context.active_object
    bell.name = "Doctor_Stethoscope_Diaphragm"
    bell.rotation_euler = Euler((math.radians(82), 0.0, math.radians(10)), "XYZ")
    bell.data.materials.append(make_pbr_material("Mat_Stethoscope_Steel", (0.76, 0.81, 0.86, 1.0), roughness=0.25, metallic=0.85))

    # Hospital Research ID badge on left coat lapel
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.118, -0.142, 1.225))
    badge = bpy.context.active_object
    badge.name = "Doctor_Research_ID_Badge"
    badge.scale = (0.052, 0.006, 0.034)
    badge.data.materials.append(make_pbr_material("Mat_ID_Badge", (0.40, 0.71, 0.87, 1.0), roughness=0.35))

    for obj in (tube, bell, badge):
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        bpy.context.view_layer.objects.active = arm_obj
        if chest_name:
            # Parent preserving world transform cleanly via matrix_parent_inverse
            pbone = arm_obj.pose.bones[chest_name]
            obj.parent = arm_obj
            obj.parent_type = "BONE"
            obj.parent_bone = chest_name
            bone_world = arm_obj.matrix_world @ pbone.matrix
            obj.matrix_parent_inverse = bone_world.inverted()


def world_rot_bone_euler(arm_obj: bpy.types.Object, pb: bpy.types.PoseBone, world_rx: float, world_ry: float, world_rz: float) -> Euler:
    """Convert desired world-space XYZ delta angles (degrees) into the bone's local pose rotation_euler."""
    desired_world = Euler((math.radians(world_rx), math.radians(world_ry), math.radians(world_rz)), "XYZ").to_matrix()
    bone_rest_3 = pb.bone.matrix_local.to_3x3()
    local_3 = bone_rest_3.inverted() @ desired_world @ bone_rest_3
    return local_3.to_euler("XYZ")


def create_seated_animation_clips(arm_obj: bpy.types.Object) -> tuple[list[dict[str, object]], dict[str, list[float]]]:
    """Author 15 deterministic seated clinical consultation skeletal animations in exact local bone coordinates."""
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="POSE")

    bmap = {
        "root": find_bone(arm_obj, ("root", "hips", "pelvis")),
        "spine": find_bone(arm_obj, ("spine04", "spine05", "spine")),
        "chest": find_bone(arm_obj, ("spine02", "spine01", "chest")),
        "neck": find_bone(arm_obj, ("neck01", "neck02", "neck")),
        "head": find_bone(arm_obj, ("head",)),
        "thigh_l": find_bone(arm_obj, ("upperleg01.l", "thigh.l", "thigh_l")),
        "thigh_r": find_bone(arm_obj, ("upperleg01.r", "thigh.r", "thigh_r")),
        "calf_l": find_bone(arm_obj, ("lowerleg01.l", "shin.l", "calf_l")),
        "calf_r": find_bone(arm_obj, ("lowerleg01.r", "shin.r", "calf_r")),
        "foot_l": find_bone(arm_obj, ("foot.l",)),
        "uarm_l": find_bone(arm_obj, ("upperarm01.l", "upperarm_l")),
        "uarm_r": find_bone(arm_obj, ("upperarm01.r", "upperarm_r")),
        "farm_l": find_bone(arm_obj, ("lowerarm01.l", "lowerarm_l")),
        "farm_r": find_bone(arm_obj, ("lowerarm01.r", "lowerarm_r")),
        "hand_l": find_bone(arm_obj, ("wrist.l", "hand.l", "hand_l")),
        "hand_r": find_bone(arm_obj, ("wrist.r", "hand.r", "hand_r")),
    }

    def set_world_rot(bname: str | None, rx: float, ry: float, rz: float, frame: int) -> None:
        if not bname or bname not in arm_obj.pose.bones:
            return
        pb = arm_obj.pose.bones[bname]
        pb.rotation_mode = "XYZ"
        pb.rotation_euler = world_rot_bone_euler(arm_obj, pb, rx, ry, rz)
        pb.keyframe_insert(data_path="rotation_euler", frame=frame)

    def apply_base_seated(
        frame: int,
        chest_pitch: float = 0.0,
        head_pitch: float = 0.0,
        head_yaw: float = 0.0,
        l_arm: tuple[float, float, float] = (-24.0, 44.0, 0.0),
        r_arm: tuple[float, float, float] = (-24.0, -44.0, 0.0),
        l_fore: tuple[float, float, float] = (-66.0, 0.0, -34.0),
        r_fore: tuple[float, float, float] = (-66.0, 0.0, 34.0),
    ) -> None:
        # In world space (+X = character left, -Y = forward face direction, +Z = up):
        # Negative X rotation tilts -Z bone tail forward toward -Y!
        for pb in arm_obj.pose.bones:
            pb.rotation_mode = "XYZ"
            pb.rotation_euler = Euler((0.0, 0.0, 0.0), "XYZ")
            pb.location = Vector((0.0, 0.0, 0.0))

        if bmap["root"]:
            rb = arm_obj.pose.bones[bmap["root"]]
            rb.location = rb.bone.matrix_local.to_3x3().inverted() @ Vector((0.0, 0.0, -0.41))
            rb.keyframe_insert(data_path="location", frame=frame)
            set_world_rot(bmap["root"], 0.0, 0.0, 0.0, frame)

        # Thighs horizontal forward (-88 deg around X); calves straight down (+88 deg relative back to vertical)
        set_world_rot(bmap["thigh_l"], -88.0, 0.0, 4.0, frame)
        set_world_rot(bmap["thigh_r"], -88.0, 0.0, -4.0, frame)
        set_world_rot(bmap["calf_l"], 86.0, 0.0, 0.0, frame)
        set_world_rot(bmap["calf_r"], 86.0, 0.0, 0.0, frame)

        # Upright seated torso & calm clinician posture
        set_world_rot(bmap["spine"], -2.0, 0.0, 0.0, frame)
        set_world_rot(bmap["chest"], -chest_pitch, 0.0, 0.0, frame)
        set_world_rot(bmap["neck"], -1.5, 0.0, 0.0, frame)
        set_world_rot(bmap["head"], -head_pitch, 0.0, head_yaw, frame)

        # Arms forward resting smoothly above consultation desk (~0.78m height)
        set_world_rot(bmap["uarm_l"], *l_arm, frame)
        set_world_rot(bmap["uarm_r"], *r_arm, frame)
        set_world_rot(bmap["farm_l"], *l_fore, frame)
        set_world_rot(bmap["farm_r"], *r_fore, frame)
        set_world_rot(bmap["hand_l"], 0.0, 0.0, 0.0, frame)
        set_world_rot(bmap["hand_r"], 0.0, 0.0, 0.0, frame)

    specs = [
        ("IDLE_SEATED", 60, lambda f: apply_base_seated(f, chest_pitch=2.0 * math.sin(f * math.pi / 30.0), head_pitch=1.5 * math.sin(f * math.pi / 30.0))),
        ("GREETING", 45, lambda f: apply_base_seated(f, chest_pitch=-2.0, head_pitch=4.5 * math.sin(f * math.pi / 45.0), r_arm=(-28.0, -42.0, 0.0), r_fore=(-76.0 + 12.0 * math.sin(f * math.pi / 22.5), 0.0, 28.0))),
        ("LISTENING", 48, lambda f: apply_base_seated(f, chest_pitch=4.0, head_pitch=3.0 + 3.0 * math.sin(f * math.pi / 24.0), head_yaw=-4.0)),
        ("ATTENTIVE_NOD", 30, lambda f: apply_base_seated(f, chest_pitch=3.0, head_pitch=8.0 * math.sin(f * math.pi / 15.0))),
        ("NOTE_TAKING", 48, lambda f: apply_base_seated(f, chest_pitch=9.0, head_pitch=12.0, head_yaw=10.0, r_arm=(-28.0, -44.0, 0.0), r_fore=(-68.0, 0.0, 32.0 + 6.0 * math.sin(f * math.pi / 8.0)))),
        ("TABLET_READING", 48, lambda f: apply_base_seated(f, chest_pitch=7.0, head_pitch=12.0, head_yaw=8.0, l_arm=(-26.0, 44.0, 0.0), l_fore=(-68.0, 0.0, -32.0))),
        ("PROCESSING", 48, lambda f: apply_base_seated(f, chest_pitch=5.0, head_pitch=8.0 + 2.5 * math.sin(f * math.pi / 24.0), head_yaw=6.0, r_arm=(-26.0, -44.0, 0.0), r_fore=(-68.0, 0.0, 30.0))),
        ("ASKING_QUESTION", 48, lambda f: apply_base_seated(f, chest_pitch=-2.0, head_pitch=-3.0, head_yaw=3.0 * math.sin(f * math.pi / 24.0), r_arm=(-26.0, -42.0, 0.0), r_fore=(-70.0 + 8.0 * math.sin(f * math.pi / 24.0), 0.0, 30.0))),
        ("EXPLAINING", 48, lambda f: apply_base_seated(f, chest_pitch=-1.5, head_pitch=2.0 * math.sin(f * math.pi / 16.0), l_arm=(-26.0, 42.0, 0.0), r_arm=(-26.0, -42.0, 0.0), l_fore=(-68.0 + 9.0 * math.sin(f * math.pi / 16.0), 0.0, -28.0), r_fore=(-68.0 - 9.0 * math.sin(f * math.pi / 16.0), 0.0, 28.0))),
        ("CLARIFYING", 45, lambda f: apply_base_seated(f, chest_pitch=2.0, head_pitch=4.0, head_yaw=-6.0, r_arm=(-26.0, -44.0, 0.0), r_fore=(-68.0, 0.0, 30.0))),
        ("WAITING_FOR_CONFIRMATION", 48, lambda f: apply_base_seated(f, chest_pitch=3.0, head_pitch=6.0, head_yaw=5.0)),
        ("ACKNOWLEDGING", 32, lambda f: apply_base_seated(f, chest_pitch=3.5, head_pitch=9.0 * math.sin(f * math.pi / 16.0))),
        ("CONCERNED", 48, lambda f: apply_base_seated(f, chest_pitch=6.0, head_pitch=3.0, l_arm=(-24.0, 44.0, 0.0), r_arm=(-24.0, -44.0, 0.0), l_fore=(-64.0, 0.0, -28.0), r_fore=(-64.0, 0.0, 28.0))),
        ("SESSION_COMPLETE", 48, lambda f: apply_base_seated(f, chest_pitch=-1.0, head_pitch=5.0 * math.sin(f * math.pi / 24.0))),
        ("FAREWELL", 45, lambda f: apply_base_seated(f, chest_pitch=-2.0, head_pitch=6.0 * math.sin(f * math.pi / 45.0), r_arm=(-28.0, -42.0, 0.0), r_fore=(-76.0 + 12.0 * math.sin(f * math.pi / 22.5), 0.0, 28.0))),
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

    # Leave IDLE_SEATED frame 1 applied & inspect world pose joints
    arm_obj.animation_data.action = bpy.data.actions["IDLE_SEATED"]
    bpy.context.scene.frame_set(1)
    bpy.context.view_layer.update()

    pose_check: dict[str, list[float]] = {}
    for k in ("root", "spine", "chest", "head", "thigh_l", "calf_l", "foot_l", "uarm_l", "farm_l", "hand_l"):
        bn = bmap.get(k)
        if bn and bn in arm_obj.pose.bones:
            pos = arm_obj.matrix_world @ arm_obj.pose.bones[bn].head
            pose_check[k] = [round(pos.x, 3), round(pos.y, 3), round(pos.z, 3)]

    bpy.ops.object.mode_set(mode="OBJECT")
    return clip_meta, pose_check


def main() -> None:
    clear_scene()
    from bl_ext.user_default.mpfb.services.humanservice import HumanService
    from bl_ext.user_default.mpfb.services.targetservice import TargetService

    basemesh = HumanService.create_human(
        mask_helpers=True,
        detailed_helpers=False,
        extra_vertex_groups=False,
        feet_on_ground=True,
        scale=0.1,
        macro_detail_dict={
            "gender": 0.92,
            "age": 0.56,
            "muscle": 0.48,
            "weight": 0.46,
            "height": 0.56,
            "proportions": 0.50,
            "race": {"african": 0.15, "asian": 0.35, "caucasian": 0.50},
        },
    )
    basemesh.name = "SympAkin_Doctor_Body"
    TargetService.bake_targets(basemesh)

    rig_name = find_rig_name()
    arm_obj = HumanService.add_builtin_rig(basemesh, rig_name, import_weights=True)

    loaded_objs: list[bpy.types.Object] = []
    clothes_objs: list[bpy.types.Object] = []
    asset_plan = [
        ("Eyes", "eyes", ("low-poly.mhclo", "high-poly.mhclo"), True),
        ("Teeth", "teeth", ("teeth_base.mhclo",), True),
        ("Eyebrows", "eyebrows", ("eyebrow002.mhclo", "eyebrow001.mhclo"), True),
        ("Eyelashes", "eyelashes", ("eyelashes01.mhclo",), True),
        ("Hair", "hair", ("short02.mhclo", "short01.mhclo", "short03.mhclo"), True),
        ("Clothes", "clothes", ("male_elegantsuit01.mhclo", "toigo_male_suit_tie_and_jacket.mhclo", "male_worksuit01.mhclo"), False),
        ("Clothes", "clothes", ("shoes03.mhclo", "shoes01.mhclo"), False),
    ]
    for atype, subdir, tokens, is_hair_eye in asset_plan:
        p = find_asset_file(subdir, tokens, exts=(".mhclo",))
        if p:
            obj = HumanService.add_mhclo_asset(
                str(p),
                basemesh,
                asset_type=atype,
                subdiv_levels=0,
                set_up_rigging=True,
                interpolate_weights=True,
            )
            if obj:
                loaded_objs.append(obj)
                if not is_hair_eye:
                    clothes_objs.append(obj)
                print(f"Loaded {atype}: {p.name} -> {obj.name}")

    skin_tex = find_asset_file("skins", ("middleage_lightskinned_male_diffuse.png",), exts=(".png",))
    if skin_tex:
        skin_pbr = make_textured_pbr_material(
            "Mat_Doctor_Skin_Color",
            skin_tex,
            roughness=0.58,
            tint=(1.0, 0.78, 0.65, 1.0),
        )
        basemesh.data.materials.clear()
        basemesh.data.materials.append(skin_pbr)
        print("Applied opaque textured skin:", skin_tex.name)
    else:
        skin_mat = find_asset_file("skins", ("middleage_caucasian_male.mhmat", "young_caucasian_male.mhmat"), exts=(".mhmat",))
        if skin_mat:
            try:
                HumanService.set_character_skin(str(skin_mat), basemesh, skin_type="GAMEENGINE", material_instances=False)
                print("Applied skin:", skin_mat.name)
            except Exception as exc:
                print("WARN set_character_skin:", exc)

    style_clothing_materials(clothes_objs)
    style_hair_eyebrows_eyes(loaded_objs)

    removed_helpers = delete_makehuman_helpers(basemesh)
    print(f"Removed {removed_helpers} MakeHuman helper/joint vertices cleanly; body verts={len(basemesh.data.vertices)}")

    # Slightly recess hidden chest skin covered by the lab coat so no skin clips through coat lapels
    for v in basemesh.data.vertices:
        if abs(v.co.x) < 0.16 and v.co.y < -0.02 and 0.90 < v.co.z < 1.38:
            v.co.y += 0.008

    morph_names = add_facial_shape_keys(basemesh)
    add_stethoscope_and_badge(arm_obj)
    clips, pose_check = create_seated_animation_clips(arm_obj)

    bpy.context.scene.render.fps = 30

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

    for lod_name, ratio in (("doctor_lod1.glb", 0.55), ("doctor_lod2.glb", 0.30)):
        for obj in bpy.context.scene.objects:
            if obj.type == "MESH" and len(obj.data.polygons) > 250 and not obj.data.shape_keys:
                bpy.context.view_layer.objects.active = obj
                mod = obj.modifiers.get("SympAkin_LOD") or obj.modifiers.new("SympAkin_LOD", "DECIMATE")
                mod.ratio = ratio
                try:
                    bpy.ops.object.modifier_apply(modifier=mod.name)
                except Exception:
                    pass
        export_glb(OUT_DIR / lod_name)

    mesh_stats = [
        {"name": o.name, "vertices": len(o.data.vertices), "polygons": len(o.data.polygons)}
        for o in bpy.context.scene.objects
        if o.type == "MESH"
    ]
    report = {
        "rig_name": rig_name,
        "bone_count": len(arm_obj.data.bones),
        "morph_targets": morph_names,
        "animation_clips": clips,
        "seated_pose_world_check": pose_check,
        "meshes": mesh_stats,
        "total_polygons_primary": sum(m["polygons"] for m in mesh_stats),
        "primary_glb_bytes": primary_bytes,
    }
    MANIFEST_OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print("EXPORTED DOCTOR GLB SUITE:", json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
