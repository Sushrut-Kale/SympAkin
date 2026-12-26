"""Headless Blender 5.3 + MPFB2 Builder for SympAkin V6.0-C Rigged CC0 Adult Doctor (Primary + LOD1 + LOD2).

Fixes V6.0-A/V6.0-B armature alignment (builds with feet_on_ground=False so bone pivots coincide
with joint anatomy, uses vector-aligned limb posing so arms never flare in A-pose, separates garment
islands cleanly on toigo_male_suit_tie_and_jacket, improves skin/cloth/stethoscope PBR shading,
and aligns right-hand tablet note-taking above the consultation desk).

Run:
  "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe" --background --python-exit-code 1 --python S:/SympAkin/frontend/scripts/build_doctor_glb.py
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import bmesh
import bpy
from mathutils import Euler, Quaternion, Vector

OUT_DIR = Path(r"S:\SympAkin\frontend\public\assets\characters\doctor\models")
TEX_DIR = Path(r"S:\SympAkin\frontend\public\assets\characters\doctor\textures")
MANIFEST_OUT = Path(r"S:\SympAkin\artifacts\frontend_v6_0_c\manifests\doctor_rig_export_report.json")
LEGACY_MANIFEST_OUT = Path(r"S:\SympAkin\artifacts\frontend_v6_0_a\manifests\doctor_rig_export_report.json")
OUT_DIR.mkdir(parents=True, exist_ok=True)
TEX_DIR.mkdir(parents=True, exist_ok=True)
MANIFEST_OUT.parent.mkdir(parents=True, exist_ok=True)
LEGACY_MANIFEST_OUT.parent.mkdir(parents=True, exist_ok=True)


def clear_scene() -> None:
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh, do_unlink=True)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat, do_unlink=True)
    for act in list(bpy.data.actions):
        bpy.data.actions.remove(act)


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
    # Preserve the 163-bone default rig required by V6.0 contracts
    return "default"


def make_pbr_material(
    name: str,
    rgba: tuple[float, float, float, float],
    roughness: float = 0.65,
    metallic: float = 0.0,
    specular: float = 0.35,
    coat_weight: float = 0.0,
) -> bpy.types.Material:
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = rgba
        bsdf.inputs["Roughness"].default_value = roughness
        if "Metallic" in bsdf.inputs:
            bsdf.inputs["Metallic"].default_value = metallic
        if "Specular IOR Level" in bsdf.inputs:
            bsdf.inputs["Specular IOR Level"].default_value = specular
        if coat_weight > 0.0 and "Coat Weight" in bsdf.inputs:
            bsdf.inputs["Coat Weight"].default_value = coat_weight
    return mat


def make_textured_pbr_material(
    name: str,
    image_path: Path,
    roughness: float = 0.50,
    tint: tuple[float, float, float, float] | None = None,
    specular: float = 0.28,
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
        if "Specular IOR Level" in bsdf.inputs:
            bsdf.inputs["Specular IOR Level"].default_value = specular
        if "Alpha" in bsdf.inputs:
            bsdf.inputs["Alpha"].default_value = 1.0
    if hasattr(mat, "blend_method"):
        mat.blend_method = "OPAQUE"
    return mat


def style_clothing_materials(clothes_objs: list[bpy.types.Object]) -> None:
    """Assign crisp topological-island materials (zero zig-zag face boundaries)."""
    mat_coat = make_pbr_material("Mat_Doctor_WhiteCoat", (0.94, 0.96, 0.98, 1.0), roughness=0.78, specular=0.18)
    mat_pants = make_pbr_material("Mat_Doctor_SlateTrousers", (0.11, 0.16, 0.22, 1.0), roughness=0.74, specular=0.18)
    mat_shirt = make_pbr_material("Mat_Doctor_SkyShirt", (0.74, 0.87, 0.95, 1.0), roughness=0.68, specular=0.22)
    mat_tie = make_pbr_material("Mat_Doctor_ClinicalTie", (0.10, 0.38, 0.56, 1.0), roughness=0.46, specular=0.35)
    mat_buttons = make_pbr_material("Mat_Doctor_CoatButtons", (0.86, 0.90, 0.94, 1.0), roughness=0.32, specular=0.45)
    mat_shoes = make_pbr_material("Mat_Doctor_DressShoes", (0.06, 0.07, 0.09, 1.0), roughness=0.36, specular=0.42)

    for obj in clothes_objs:
        if not obj or obj.type != "MESH":
            continue
        nm = obj.name.lower()
        mesh = obj.data
        if "shoe" in nm:
            mesh.materials.clear()
            mesh.materials.append(mat_shoes)
            continue

        if any(k in nm for k in ("suit", "jacket", "toigo")):
            mesh.materials.clear()
            mesh.materials.append(mat_coat)     # 0
            mesh.materials.append(mat_pants)    # 1
            mesh.materials.append(mat_shirt)    # 2
            mesh.materials.append(mat_tie)      # 3
            mesh.materials.append(mat_buttons)  # 4

            bm = bmesh.new()
            bm.from_mesh(mesh)
            bm.verts.ensure_lookup_table()
            bm.faces.ensure_lookup_table()
            visited: set[int] = set()
            islands: list[tuple[int, float, float, float, float, set[int]]] = []
            for f in bm.faces:
                if f.index in visited:
                    continue
                stack = [f]
                comp_faces: set[int] = set()
                min_z, max_z = 999.0, -999.0
                max_x, min_y = 0.0, 999.0
                while stack:
                    cur = stack.pop()
                    if cur.index in visited:
                        continue
                    visited.add(cur.index)
                    comp_faces.add(cur.index)
                    for v in cur.verts:
                        min_z = min(min_z, v.co.z)
                        max_z = max(max_z, v.co.z)
                        max_x = max(max_x, abs(v.co.x))
                        min_y = min(min_y, v.co.y)
                        for lf in v.link_faces:
                            if lf.index not in visited:
                                stack.append(lf)
                islands.append((len(comp_faces), min_z, max_z, max_x, min_y, comp_faces))
            bm.free()

            # Classify each topological component cleanly:
            # Largest upper component -> Lab coat (0)
            # Lower long component spanning lowest Z -> Trousers (1)
            # Wide neck/collar shirt island -> Sky-blue shirt (2)
            # Narrow centered chest/knot islands -> Silk tie (3)
            # Tiny round front disks (<300 faces, small x span) -> Buttons (4)
            islands_sorted = sorted(islands, key=lambda it: it[0], reverse=True)
            coat_faces = islands_sorted[0][5] if islands_sorted else set()

            face_mat: dict[int, int] = {}
            for count, min_z, max_z, max_x, _min_y, comp in islands:
                if comp is coat_faces:
                    m_idx = 0
                elif count > 800 and min_z < -0.35:
                    m_idx = 1  # Trousers
                elif count < 320 and max_x < 0.03 and (max_z - min_z) < 0.04:
                    m_idx = 4  # Coat button
                elif max_x >= 0.045 and count >= 350:
                    m_idx = 2  # Dress shirt
                elif max_x < 0.045:
                    m_idx = 3  # Tie & tie knot
                else:
                    m_idx = 0
                for fi in comp:
                    face_mat[fi] = m_idx

            for poly in mesh.polygons:
                poly.material_index = face_mat.get(poly.index, 0)
        elif "pant" in nm or "trouser" in nm:
            mesh.materials.clear()
            mesh.materials.append(mat_pants)
        elif "shirt" in nm:
            mesh.materials.clear()
            mesh.materials.append(mat_shirt)


def style_hair_eyebrows_eyes(loaded_objs: list[bpy.types.Object]) -> None:
    mat_hair = make_pbr_material("Mat_Doctor_Hair", (0.075, 0.055, 0.045, 1.0), roughness=0.56, specular=0.22)
    mat_brow = make_pbr_material("Mat_Doctor_Eyebrows", (0.085, 0.062, 0.050, 1.0), roughness=0.65, specular=0.14)
    mat_teeth = make_pbr_material("Mat_Doctor_Teeth", (0.93, 0.91, 0.87, 1.0), roughness=0.30, specular=0.40)

    for obj in loaded_objs:
        if not obj or obj.type != "MESH":
            continue
        nm = obj.name.lower()
        if any(k in nm for k in ("eyebrow", "eyelash")):
            obj.data.materials.clear()
            obj.data.materials.append(mat_brow)
        elif any(k in nm for k in ("hair", "short")):
            obj.data.materials.clear()
            obj.data.materials.append(mat_hair)
        elif "teeth" in nm:
            obj.data.materials.clear()
            obj.data.materials.append(mat_teeth)
        elif "eye" in nm or "low-poly" in nm or "high-poly" in nm:
            verts = obj.data.vertices
            ys = [v.co.y for v in verts]
            front_y = min(ys)
            zs = [v.co.z for v in verts]
            cx_l = sum(v.co.x for v in verts if v.co.x > 0) / max(1, sum(1 for v in verts if v.co.x > 0))
            cx_r = sum(v.co.x for v in verts if v.co.x < 0) / max(1, sum(1 for v in verts if v.co.x < 0))
            cz = sum(zs) / max(1, len(zs))
            mat_sclera = make_pbr_material("Mat_Doctor_Sclera", (0.93, 0.94, 0.95, 1.0), roughness=0.16, specular=0.45)
            mat_iris = make_pbr_material("Mat_Doctor_Iris", (0.20, 0.13, 0.08, 1.0), roughness=0.12, specular=0.55, coat_weight=0.6)
            mat_pupil = make_pbr_material("Mat_Doctor_Pupil", (0.03, 0.03, 0.035, 1.0), roughness=0.06, specular=0.70, coat_weight=0.8)
            obj.data.materials.clear()
            obj.data.materials.append(mat_sclera)
            obj.data.materials.append(mat_iris)
            obj.data.materials.append(mat_pupil)
            for poly in obj.data.polygons:
                c = sum((verts[vi].co for vi in poly.vertices), Vector((0.0, 0.0, 0.0))) / len(poly.vertices)
                cx = cx_l if c.x > 0 else cx_r
                dist_center = math.hypot(c.x - cx, c.z - cz)
                if c.y < front_y + 0.0045 and dist_center < 0.0033:
                    poly.material_index = 2
                elif c.y < front_y + 0.0052 and dist_center < 0.0068:
                    poly.material_index = 1
                else:
                    poly.material_index = 0


def delete_makehuman_helpers(basemesh: bpy.types.Object) -> int:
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
    """Create the 13 anatomical morph targets matching V7.0 viseme contract on baked mesh."""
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

    make_key("eyeBlinkLeft", lambda c: Vector((0.0, 0.0, -0.008)) if (0.014 < c.x < 0.055 and abs(c.z - (eye_z + 0.006)) < 0.013 and (c.y * forward_sign) > (abs(front_y) - 0.075)) else None)
    make_key("eyeBlinkRight", lambda c: Vector((0.0, 0.0, -0.008)) if (-0.055 < c.x < -0.014 and abs(c.z - (eye_z + 0.006)) < 0.013 and (c.y * forward_sign) > (abs(front_y) - 0.075)) else None)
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


def add_stethoscope_and_badge(arm_obj: bpy.types.Object, basemesh: bpy.types.Object) -> None:
    """Place realistic stethoscope tubing + brushed steel diaphragm + Research ID badge flush against the coat collar/chest."""
    chest_name = find_bone(arm_obj, ("spine01", "spine02", "spine03", "chest"))
    neck_pb = arm_obj.pose.bones.get(find_bone(arm_obj, ("neck01", "spine01")) or "")
    chest_z = float((arm_obj.matrix_world @ neck_pb.head).z) if neck_pb else 0.56

    mat_tube = make_pbr_material("Mat_Stethoscope", (0.08, 0.22, 0.34, 1.0), roughness=0.40, metallic=0.10)
    mat_steel = make_pbr_material("Mat_Stethoscope_Steel", (0.80, 0.85, 0.90, 1.0), roughness=0.22, metallic=0.88)
    mat_badge = make_pbr_material("Mat_ID_Badge", (0.22, 0.55, 0.77, 1.0), roughness=0.35)

    # Create continuous curved stethoscope tubing hugging the neck collar and draping symmetrically down the lapels
    curve_data = bpy.data.curves.new("StethoscopeTubeCurve", type="CURVE")
    curve_data.dimensions = "3D"
    curve_data.bevel_depth = 0.0052
    curve_data.bevel_resolution = 4
    spline = curve_data.splines.new("POLY")
    pts = [
        (-0.082, -0.145, chest_z - 0.145),
        (-0.092, -0.115, chest_z - 0.045),
        (-0.082, -0.055, chest_z + 0.015),
        (-0.068, 0.028, chest_z + 0.032),
        (0.0, 0.065, chest_z + 0.035),
        (0.068, 0.028, chest_z + 0.032),
        (0.082, -0.055, chest_z + 0.015),
        (0.092, -0.115, chest_z - 0.045),
        (0.082, -0.135, chest_z - 0.115),
    ]
    spline.points.add(len(pts) - 1)
    for idx, (x, y, z) in enumerate(pts):
        spline.points[idx].co = (x, y, z, 1.0)
    tube_obj = bpy.data.objects.new("Doctor_Stethoscope_Tube", curve_data)
    bpy.context.scene.collection.objects.link(tube_obj)
    bpy.context.view_layer.objects.active = tube_obj
    tube_obj.select_set(True)
    bpy.ops.object.convert(target="MESH")
    tube_obj = bpy.context.active_object
    tube_obj.data.materials.append(mat_tube)

    bpy.ops.mesh.primitive_cylinder_add(radius=0.019, depth=0.008, location=(-0.082, -0.150, chest_z - 0.145))
    bell = bpy.context.active_object
    bell.name = "Doctor_Stethoscope_Diaphragm"
    bell.rotation_euler = Euler((math.radians(82), 0.0, math.radians(-12)), "XYZ")
    bell.data.materials.append(mat_steel)

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.112, -0.148, chest_z - 0.145))
    badge = bpy.context.active_object
    badge.name = "Doctor_Research_ID_Badge"
    badge.rotation_euler = Euler((0.0, 0.0, math.radians(8)), "XYZ")
    badge.scale = (0.052, 0.006, 0.034)
    badge.data.materials.append(mat_badge)

    for obj in (tube_obj, bell, badge):
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        bpy.context.view_layer.objects.active = arm_obj
        if chest_name:
            pbone = arm_obj.pose.bones[chest_name]
            obj.parent = arm_obj
            obj.parent_type = "BONE"
            obj.parent_bone = chest_name
            bone_world = arm_obj.matrix_world @ pbone.matrix
            obj.matrix_parent_inverse = bone_world.inverted()


def create_seated_animation_clips(
    arm_obj: bpy.types.Object,
    basemesh: bpy.types.Object,
) -> tuple[list[dict[str, object]], dict[str, list[float]]]:
    """Author 15 anatomically aligned seated clinical consultation clips using evaluated-joint vector aiming."""
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="POSE")
    deps = bpy.context.evaluated_depsgraph_get()

    bmap = {
        "root": find_bone(arm_obj, ("root", "hips", "pelvis")),
        "spine": find_bone(arm_obj, ("spine04", "spine05", "spine")),
        "chest": find_bone(arm_obj, ("spine02", "spine01", "chest")),
        "neck": find_bone(arm_obj, ("neck01", "neck02", "neck")),
        "head": find_bone(arm_obj, ("head",)),
        "thigh_l": find_bone(arm_obj, ("upperleg01.l",)),
        "thigh_r": find_bone(arm_obj, ("upperleg01.r",)),
        "calf_l": find_bone(arm_obj, ("lowerleg01.l",)),
        "calf_r": find_bone(arm_obj, ("lowerleg01.r",)),
        "uarm_l": find_bone(arm_obj, ("upperarm01.l",)),
        "uarm_r": find_bone(arm_obj, ("upperarm01.r",)),
        "farm_l": find_bone(arm_obj, ("lowerarm01.l",)),
        "farm_r": find_bone(arm_obj, ("lowerarm01.r",)),
        "wrist_l": find_bone(arm_obj, ("wrist.l",)),
        "wrist_r": find_bone(arm_obj, ("wrist.r",)),
    }

    vg_cache: dict[str, list[int]] = {}
    for vg in basemesh.vertex_groups:
        vg_cache[vg.name] = [
            v.index for v in basemesh.data.vertices
            if any(g.group == vg.index and g.weight > 0.40 for g in v.groups)
        ]

    def eval_vg(vg_name: str) -> Vector:
        eb = basemesh.evaluated_get(deps)
        em = eb.to_mesh()
        idxs = vg_cache.get(vg_name, [])
        pts = [eb.matrix_world @ em.vertices[i].co for i in idxs]
        eb.to_mesh_clear()
        return sum(pts, Vector((0.0, 0.0, 0.0))) / max(1, len(pts))

    def rot_bone_world(bname: str | None, rx_deg: float, ry_deg: float, rz_deg: float) -> None:
        if not bname or bname not in arm_obj.pose.bones:
            return
        pb = arm_obj.pose.bones[bname]
        pb.rotation_mode = "QUATERNION"
        q_world = Euler((math.radians(rx_deg), math.radians(ry_deg), math.radians(rz_deg)), "XYZ").to_quaternion()
        m_cur = (arm_obj.matrix_world @ pb.matrix).to_3x3()
        m_loc_delta = m_cur.inverted() @ q_world.to_matrix() @ m_cur
        pb.rotation_quaternion = (pb.rotation_quaternion.to_matrix() @ m_loc_delta).to_quaternion()
        bpy.context.view_layer.update()

    def aim_bone(bname: str | None, vg_from: str, vg_to: str, desired_dir: Vector, roll_deg: float = 0.0) -> None:
        if not bname or bname not in arm_obj.pose.bones:
            return
        pb = arm_obj.pose.bones[bname]
        pb.rotation_mode = "QUATERNION"
        deps.update()
        p0 = eval_vg(vg_from)
        p1 = eval_vg(vg_to)
        cur_dir = (p1 - p0).normalized()
        tgt = desired_dir.normalized()
        q_world = cur_dir.rotation_difference(tgt)
        if abs(roll_deg) > 1e-3:
            q_world = Quaternion(tgt, math.radians(roll_deg)) @ q_world
        m_cur = (arm_obj.matrix_world @ pb.matrix).to_3x3()
        m_loc_delta = m_cur.inverted() @ q_world.to_matrix() @ m_cur
        pb.rotation_quaternion = (pb.rotation_quaternion.to_matrix() @ m_loc_delta).to_quaternion()
        bpy.context.view_layer.update()

    def reset_pose() -> None:
        for pb in arm_obj.pose.bones:
            pb.rotation_mode = "QUATERNION"
            pb.rotation_quaternion = Quaternion((1.0, 0.0, 0.0, 0.0))
            pb.location = Vector((0.0, 0.0, 0.0))
        bpy.context.view_layer.update()

    def apply_seated(
        frame: int,
        chest_pitch: float = 0.0,
        head_pitch: float = 0.0,
        head_yaw: float = 0.0,
        l_uarm_dir: tuple[float, float, float] = (0.08, -0.22, -0.97),
        r_uarm_dir: tuple[float, float, float] = (-0.08, -0.22, -0.97),
        l_farm_dir: tuple[float, float, float] = (-0.25, -0.95, 0.14),
        r_farm_dir: tuple[float, float, float] = (0.20, -0.96, 0.14),
    ) -> None:
        reset_pose()

        # Seated pelvis elevation above floor (arm_obj will sit at z=0 -> elevate root so thighs rest at y~0.50m)
        if bmap["root"]:
            rb = arm_obj.pose.bones[bmap["root"]]
            rb.location = rb.bone.matrix_local.to_3x3().inverted() @ Vector((0.0, 0.0, 0.44))
            bpy.context.view_layer.update()

        # Legs cleanly seated (thighs forward horizontal, shins down onto floor)
        aim_bone(bmap["thigh_l"], "upperleg01.L", "lowerleg01.L", Vector((0.04, -0.99, 0.05)))
        aim_bone(bmap["calf_l"], "lowerleg01.L", "foot.L", Vector((0.01, -0.12, -0.99)))
        aim_bone(bmap["thigh_r"], "upperleg01.R", "lowerleg01.R", Vector((-0.04, -0.99, 0.05)))
        aim_bone(bmap["calf_r"], "lowerleg01.R", "foot.R", Vector((-0.01, -0.12, -0.99)))

        # Calm upright medical torso & head posture (negative X tilt leans forward toward patient -Y)
        rot_bone_world(bmap["spine"], -1.5, 0.0, 0.0)
        rot_bone_world(bmap["chest"], -chest_pitch, 0.0, 0.0)
        rot_bone_world(bmap["head"], -head_pitch, 0.0, head_yaw)

        # Arms neatly tucked at sides, forearms resting above desk surface (~0.77..0.82m)
        aim_bone(bmap["uarm_l"], "upperarm01.L", "lowerarm01.L", Vector(l_uarm_dir))
        aim_bone(bmap["farm_l"], "lowerarm01.L", "wrist.L", Vector(l_farm_dir))
        aim_bone(bmap["uarm_r"], "upperarm01.R", "lowerarm01.R", Vector(r_uarm_dir))
        aim_bone(bmap["farm_r"], "lowerarm01.R", "wrist.R", Vector(r_farm_dir))

        for bname in bmap.values():
            if bname and bname in arm_obj.pose.bones:
                pb = arm_obj.pose.bones[bname]
                pb.keyframe_insert(data_path="rotation_quaternion", frame=frame)
                if bname == bmap["root"]:
                    pb.keyframe_insert(data_path="location", frame=frame)

    specs = [
        ("IDLE_SEATED", 60, lambda f: apply_seated(f, chest_pitch=1.8 * math.sin(f * math.pi / 30.0), head_pitch=1.2 * math.sin(f * math.pi / 30.0))),
        ("GREETING", 45, lambda f: apply_seated(f, chest_pitch=-1.5, head_pitch=4.5 * math.sin(f * math.pi / 45.0), r_farm_dir=(0.14, -0.88, 0.36 + 0.10 * math.sin(f * math.pi / 22.5)))),
        ("LISTENING", 48, lambda f: apply_seated(f, chest_pitch=3.5, head_pitch=3.0 + 2.5 * math.sin(f * math.pi / 24.0), head_yaw=-3.5)),
        ("ATTENTIVE_NOD", 30, lambda f: apply_seated(f, chest_pitch=2.5, head_pitch=7.5 * math.sin(f * math.pi / 15.0))),
        # NOTE_TAKING aims right hand smoothly onto consultation tablet at x=-0.13, y_desk=0.77, z=-0.20 (Blender (-0.13, -0.36, 0.77))
        ("NOTE_TAKING", 48, lambda f: apply_seated(f, chest_pitch=7.0, head_pitch=12.0, head_yaw=-9.0, r_uarm_dir=(-0.05, -0.32, -0.94), r_farm_dir=(0.24 + 0.04 * math.sin(f * math.pi / 8.0), -0.96, 0.10 + 0.03 * math.cos(f * math.pi / 8.0)))),
        ("TABLET_READING", 48, lambda f: apply_seated(f, chest_pitch=5.5, head_pitch=11.0, head_yaw=-7.0, r_uarm_dir=(-0.05, -0.28, -0.95), r_farm_dir=(0.22, -0.96, 0.12))),
        ("PROCESSING", 48, lambda f: apply_seated(f, chest_pitch=4.5, head_pitch=7.5 + 2.0 * math.sin(f * math.pi / 24.0), head_yaw=-5.0, r_farm_dir=(0.22, -0.95, 0.16))),
        ("ASKING_QUESTION", 48, lambda f: apply_seated(f, chest_pitch=-1.5, head_pitch=-2.0, head_yaw=2.5 * math.sin(f * math.pi / 24.0), r_farm_dir=(0.18, -0.88, 0.28 + 0.08 * math.sin(f * math.pi / 24.0)))),
        ("EXPLAINING", 48, lambda f: apply_seated(f, chest_pitch=-1.0, head_pitch=1.8 * math.sin(f * math.pi / 16.0), l_farm_dir=(-0.22, -0.86, 0.28 + 0.08 * math.sin(f * math.pi / 16.0)), r_farm_dir=(0.22, -0.86, 0.28 - 0.08 * math.sin(f * math.pi / 16.0)))),
        ("CLARIFYING", 45, lambda f: apply_seated(f, chest_pitch=2.0, head_pitch=3.5, head_yaw=-5.0, r_farm_dir=(0.20, -0.88, 0.26))),
        ("WAITING_FOR_CONFIRMATION", 48, lambda f: apply_seated(f, chest_pitch=2.5, head_pitch=5.5, head_yaw=-4.0)),
        ("ACKNOWLEDGING", 32, lambda f: apply_seated(f, chest_pitch=3.0, head_pitch=8.0 * math.sin(f * math.pi / 16.0))),
        ("CONCERNED", 48, lambda f: apply_seated(f, chest_pitch=5.5, head_pitch=3.0, l_farm_dir=(-0.28, -0.92, 0.18), r_farm_dir=(0.28, -0.92, 0.18))),
        ("SESSION_COMPLETE", 48, lambda f: apply_seated(f, chest_pitch=-1.0, head_pitch=4.0 * math.sin(f * math.pi / 24.0))),
        ("FAREWELL", 45, lambda f: apply_seated(f, chest_pitch=-1.5, head_pitch=5.0 * math.sin(f * math.pi / 45.0), r_farm_dir=(0.14, -0.88, 0.34 + 0.10 * math.sin(f * math.pi / 22.5)))),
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

    arm_obj.animation_data.action = bpy.data.actions["IDLE_SEATED"]
    bpy.context.scene.frame_set(1)
    bpy.context.view_layer.update()
    deps.update()

    pose_check: dict[str, list[float]] = {}
    for vg_key in ("upperleg01.L", "lowerleg01.L", "foot.L", "upperarm01.L", "lowerarm01.L", "wrist.L", "upperarm01.R", "lowerarm01.R", "wrist.R"):
        c = eval_vg(vg_key)
        pose_check[vg_key] = [round(c.x, 3), round(c.y, 3), round(c.z, 3)]

    bpy.ops.object.mode_set(mode="OBJECT")
    return clip_meta, pose_check


def main() -> None:
    clear_scene()
    from bl_ext.user_default.mpfb.services.humanservice import HumanService
    from bl_ext.user_default.mpfb.services.targetservice import TargetService

    # IMPORTANT: feet_on_ground=False keeps pelvis at origin so bone heads match mesh joints 1:1
    basemesh = HumanService.create_human(
        mask_helpers=True,
        detailed_helpers=False,
        extra_vertex_groups=False,
        feet_on_ground=False,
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
        ("Clothes", "clothes", ("toigo_male_suit_tie_and_jacket.mhclo", "male_elegantsuit01.mhclo"), False),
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
            roughness=0.50,
            tint=(0.91, 0.71, 0.59, 1.0),
            specular=0.28,
        )
        basemesh.data.materials.clear()
        basemesh.data.materials.append(skin_pbr)
        print("Applied warm clinical textured skin:", skin_tex.name)

    style_clothing_materials(clothes_objs)
    style_hair_eyebrows_eyes(loaded_objs)

    removed_helpers = delete_makehuman_helpers(basemesh)
    print(f"Removed {removed_helpers} MakeHuman helper/joint vertices cleanly; body verts={len(basemesh.data.vertices)}")

    # Slightly recess hidden chest/back/thigh skin covered by jacket/trousers to prevent skin poke-through when seated
    for v in basemesh.data.vertices:
        if -0.22 < v.co.x < 0.22 and -0.45 < v.co.z < 0.48:
            if v.co.y < 0.0:
                v.co.y += 0.008
            else:
                v.co.y -= 0.008

    morph_names = add_facial_shape_keys(basemesh)
    add_stethoscope_and_badge(arm_obj, basemesh)
    clips, pose_check = create_seated_animation_clips(arm_obj, basemesh)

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
        "version": "6.0-c",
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
    LEGACY_MANIFEST_OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print("EXPORTED DOCTOR GLB SUITE V6.0-C:", json.dumps({
        "bone_count": report["bone_count"],
        "morph_targets": len(morph_names),
        "clips": len(clips),
        "total_polygons_primary": report["total_polygons_primary"],
        "seated_pose_world_check": pose_check,
    }, indent=2))


if __name__ == "__main__":
    main()
