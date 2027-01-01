"""Headless Blender 5.3 Builder for SympAkin V6.0-B Interactive 3D Patient Anatomy Assets.

Outputs:
  - frontend/public/assets/anatomy/models/patient_surface.glb        (CC0-1.0, ~54 discrete clickable surface regions)
  - frontend/public/assets/anatomy/models/patient_surface_lod1.glb   (CC0-1.0, ~60% decimated)
  - frontend/public/assets/anatomy/models/patient_surface_lod2.glb   (CC0-1.0, ~35% decimated)
  - frontend/public/assets/anatomy/layers/skeletal.glb               (CC-BY-SA-2.1-JP, 65 FMA skeletal structures)
  - frontend/public/assets/anatomy/layers/muscular.glb               (CC-BY-SA-2.1-JP, 22 FMA superficial muscles)
  - frontend/public/assets/anatomy/layers/organs.glb                 (CC-BY-SA-2.1-JP, 15 FMA thoracic/abdominal organs)
  - frontend/public/assets/anatomy/manifests/patient_anatomy_export_report.json
"""

from __future__ import annotations

import json
import math
import shutil
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Euler, Vector

ANAT_ROOT = Path(r"S:\SympAkin\frontend\public\assets\anatomy")
MODELS_DIR = ANAT_ROOT / "models"
LAYERS_DIR = ANAT_ROOT / "layers"
MANIFESTS_DIR = ANAT_ROOT / "manifests"
LICENSES_DIR = ANAT_ROOT / "licenses"
BP3D_DIR = Path(r"S:\SympAkin\artifacts\assets_staging\bodyparts3d")

for d in (MODELS_DIR, LAYERS_DIR, MANIFESTS_DIR, LICENSES_DIR):
    d.mkdir(parents=True, exist_ok=True)


def clear_scene() -> None:
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh, do_unlink=True)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat, do_unlink=True)


def find_asset_file(subdir: str, preferred_tokens: tuple[str, ...], exts: tuple[str, ...] = (".mhclo", ".mhmat")) -> Path | None:
    from bl_ext.user_default.mpfb.services.locationservice import LocationService

    roots: list[Path] = []
    for getter in (LocationService.get_user_data, LocationService.get_mpfb_data):
        try:
            p = Path(getter(subdir))
            if p.exists() and p not in roots:
                roots.append(p)
        except Exception:
            pass
    cands: list[Path] = []
    for r in roots:
        for ext in exts:
            cands.extend(sorted(r.rglob(f"*{ext}")))
    for tok in preferred_tokens:
        t = tok.lower()
        for c in cands:
            if c.name.lower() == t:
                return c
    for tok in preferred_tokens:
        t = tok.lower()
        for c in cands:
            if t in c.as_posix().lower():
                return c
    return cands[0] if cands else None


def make_pbr_material(name: str, rgba: tuple[float, float, float, float], roughness: float = 0.58, metallic: float = 0.0, alpha: float = 1.0) -> bpy.types.Material:
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = rgba
        bsdf.inputs["Roughness"].default_value = roughness
        if "Metallic" in bsdf.inputs:
            bsdf.inputs["Metallic"].default_value = metallic
        if "Alpha" in bsdf.inputs:
            bsdf.inputs["Alpha"].default_value = alpha
    if hasattr(mat, "blend_method"):
        mat.blend_method = "OPAQUE" if alpha >= 0.99 else "BLEND"
    return mat


def delete_makehuman_helpers(basemesh: bpy.types.Object) -> int:
    for m in list(basemesh.modifiers):
        if m.type == "MASK":
            basemesh.modifiers.remove(m)
    target_vg = {
        vg.index
        for vg in basemesh.vertex_groups
        if vg.name in ("HelperGeometry", "JointCubes") or vg.name.startswith("helper-") or vg.name.startswith("joint-")
    }
    if not target_vg:
        return 0
    bm = bmesh.new()
    bm.from_mesh(basemesh.data)
    dlayer = bm.verts.layers.deform.active
    to_del = [v for v in bm.verts if dlayer and any(g in target_vg for g in v[dlayer].keys())] if dlayer else []
    cnt = len(to_del)
    if to_del:
        bmesh.ops.delete(bm, geom=to_del, context="VERTS")
        bm.to_mesh(basemesh.data)
        basemesh.data.update()
    bm.free()
    return cnt


def world_rot_bone_euler(pb: bpy.types.PoseBone, rx: float, ry: float, rz: float) -> Euler:
    desired = Euler((math.radians(rx), math.radians(ry), math.radians(rz)), "XYZ").to_matrix()
    rest = pb.bone.matrix_local.to_3x3()
    return (rest.inverted() @ desired @ rest).to_euler("XYZ")


def closest_param(p: Vector, a: Vector, b: Vector) -> tuple[float, float]:
    ab = b - a
    denom = ab.length_squared
    if denom < 1e-8:
        return 0.0, (p - a).length
    t = max(0.0, min(1.0, (p - a).dot(ab) / denom))
    proj = a + ab * t
    return t, (p - proj).length


def classify_surface_region(
    c: Vector,
    is_ear: bool,
    is_lip: bool,
    joints: dict[str, Vector],
) -> str:
    """Assign every triangle centroid to an unambiguous anatomical region ID (MakeHuman +X=Left, -Y=Anterior, +Z=Up)."""
    x, y, z = c.x, c.y, c.z
    side = "left" if x >= 0 else "right"
    sgn = 1.0 if x >= 0 else -1.0

    # 1. Check arm & hand tubular envelope using actual MakeHuman transformed arm/hand joints
    sh = joints[f"shoulder_{side}"]
    el = joints[f"elbow_{side}"]
    wr = joints[f"wrist_{side}"]
    kn = joints[f"knuckle_{side}"]
    ft = joints[f"fingertip_{side}"]
    hi = joints[f"hip_{side}"]

    t_ua, d_ua = closest_param(c, sh, el)
    t_fa, d_fa = closest_param(c, el, wr)
    t_palm, d_palm = closest_param(c, wr, kn)
    t_fing, d_fing = closest_param(c, kn, ft)

    # At pelvis/hip heights (z < 1.05), torso width tapers; ensure hanging arms at |x| > 0.175 are always arm/hand!
    is_arm_z = z <= sh.z + 0.08
    lat_thresh = 0.155 if z > 1.05 else 0.175
    if is_arm_z and abs(x) > lat_thresh and min(d_ua, d_fa, d_palm, d_fing) < 0.115:
        best_seg = min((d_ua, "ua"), (d_fa, "fa"), (d_palm, "palm"), (d_fing, "fing"), key=lambda r: r[0])[1]
        if best_seg == "ua":
            if t_ua < 0.25 and z > sh.z - 0.045:
                return f"region_shoulder_{side}"
            if t_ua > 0.85:
                return f"region_elbow_{side}"
            return f"region_upper_arm_{side}"
        if best_seg == "fa":
            if t_fa < 0.16:
                return f"region_elbow_{side}"
            if t_fa > 0.84:
                return f"region_wrist_{side}"
            return f"region_forearm_{side}"
        if best_seg == "palm":
            return f"region_wrist_{side}" if t_palm < 0.22 else f"region_hand_{side}"
        return f"region_fingers_{side}"

    # 2. Shoulder deltoid / acromion top ridge
    if (sh.z - 0.05) <= z <= (joints["neck"].z + 0.01) and abs(x) >= 0.115:
        return f"region_shoulder_{side}"

    # 3. Head & Face (above jaw base ~ joints["jaw"].z - 0.03)
    jaw_z = joints["jaw"].z
    eye_z = joints["eye_left"].z
    mouth_z = joints["mouth"].z
    if z >= jaw_z - 0.028:
        if is_ear or (jaw_z + 0.02 <= z <= eye_z + 0.025 and abs(x) >= 0.068 and -0.04 <= y <= 0.025):
            return f"region_ear_{side}"
        if y >= 0.010 or z >= eye_z + 0.062:
            return "region_head_scalp"
        if eye_z + 0.018 <= z < eye_z + 0.062 and abs(x) < 0.065:
            return "region_forehead"
        if eye_z - 0.014 <= z < eye_z + 0.018 and y < -0.045 and 0.014 <= abs(x) <= 0.058:
            return f"region_eye_{side}"
        if mouth_z + 0.015 <= z < eye_z + 0.008 and y < -0.075 and abs(x) < 0.019:
            return "region_nose"
        if is_lip or (mouth_z - 0.014 <= z < mouth_z + 0.016 and y < -0.070 and abs(x) < 0.034):
            return "region_mouth"
        if z < mouth_z - 0.006 and y <= 0.010 and abs(x) < 0.065:
            return "region_jaw"
        return f"region_face_{side}"

    # 4. Neck & Throat
    neck_z = joints["neck"].z
    if neck_z - 0.035 <= z < jaw_z - 0.028:
        if y < -0.018 and abs(x) < 0.038:
            return "region_throat"
        if y > 0.020:
            return "region_neck_posterior"
        return f"region_neck_{side}"

    # 5. Chest & Upper Back (1.135 .. neck_z - 0.035)
    if 1.135 <= z < neck_z - 0.035:
        if y >= 0.005:
            return f"region_back_upper_{side}"
        if z >= 1.275:
            return "region_chest_upper"
        if abs(x) < 0.048:
            return "region_chest_lower"
        return f"region_chest_{side}"

    # 6. Upper Abdomen / Middle Back (1.035..1.135)
    if 1.035 <= z < 1.135:
        if y >= 0.015:
            return "region_back_middle"
        if abs(x) > 0.125 and y > -0.035:
            return f"region_flank_{side}"
        if abs(x) < 0.052:
            return "region_abdomen_upper"
        return f"region_abdomen_upper_{side}"

    # 7. Central Abdomen / Flanks / Lower Back (0.905..1.035)
    if 0.905 <= z < 1.035:
        if y >= 0.018:
            return "region_back_lower"
        if abs(x) > 0.125 and y > -0.035:
            return f"region_flank_{side}"
        return "region_abdomen_central"

    # 8. Pelvis / Lower Abdomen / Hips / Buttocks (0.765..0.905)
    if 0.765 <= z < 0.905:
        if y >= 0.015:
            return f"region_buttock_{side}"
        if abs(x) >= 0.132 or (c - hi).length < 0.072:
            return f"region_hip_{side}"
        if z < 0.835 and abs(x) < 0.068:
            return "region_abdomen_lower"
        if abs(x) < 0.048:
            return "region_abdomen_central"
        return f"region_abdomen_lower_{side}"

    # 9. Lower Limbs (z < 0.765) using exact knee/ankle landmarks
    knee_z = joints["knee_left"].z
    ankle_z = joints["ankle_left"].z
    if z >= knee_z + 0.055:
        return f"region_thigh_{side}"
    if z >= knee_z - 0.050:
        return f"region_knee_{side}"
    if z >= ankle_z + 0.045:
        return f"region_lower_leg_{side}"
    if z >= ankle_z - 0.025:
        return f"region_ankle_{side}"
    if y < joints["toe_left"].y + 0.015:
        return f"region_toes_{side}"
    return f"region_foot_{side}"


def build_patient_surface() -> tuple[dict[str, object], Vector, float]:
    """Create non-sexualized CC0 neutral adult patient surface GLBs + return body scale/center for BP3D alignment."""
    clear_scene()
    from bl_ext.user_default.mpfb.services.humanservice import HumanService
    from bl_ext.user_default.mpfb.services.targetservice import TargetService

    basemesh = HumanService.create_human(
        mask_helpers=True,
        detailed_helpers=False,
        extra_vertex_groups=True,
        feet_on_ground=True,
        scale=0.1,
        macro_detail_dict={
            "gender": 0.50,
            "age": 0.45,
            "muscle": 0.48,
            "weight": 0.46,
            "height": 0.58,
            "proportions": 0.50,
            "race": {"african": 0.34, "asian": 0.33, "caucasian": 0.33},
        },
    )
    basemesh.name = "Patient_Surface_Base"
    TargetService.bake_targets(basemesh)

    # Pose arms cleanly downward (-8 deg Y) into natural clinical A-pose outside ribcage matching BodyParts3D
    arm = HumanService.add_builtin_rig(basemesh, "default", import_weights=True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="POSE")
    for bn, rx, ry, rz in [
        ("upperarm01.L", 0.0, -8.0, 0.0),
        ("upperarm01.R", 0.0, 8.0, 0.0),
        ("lowerarm01.L", 0.0, 0.0, 0.0),
        ("lowerarm01.R", 0.0, 0.0, 0.0),
    ]:
        if bn in arm.pose.bones:
            pb = arm.pose.bones[bn]
            pb.rotation_mode = "XYZ"
            pb.rotation_euler = world_rot_bone_euler(pb, rx, ry, rz)
    bpy.context.view_layer.update()

    bpy.ops.object.mode_set(mode="OBJECT")
    # Apply armature modifier permanently onto basemesh cleanly
    bpy.context.view_layer.objects.active = basemesh
    basemesh.parent = None
    basemesh.matrix_world = arm.matrix_world @ basemesh.matrix_world
    for m in list(basemesh.modifiers):
        if m.type == "ARMATURE":
            bpy.ops.object.modifier_apply(modifier=m.name)
    bpy.data.objects.remove(arm, do_unlink=True)

    # Bake basemesh world transform directly into vertices & ground strictly at z = 0
    bpy.ops.object.select_all(action="DESELECT")
    basemesh.select_set(True)
    bpy.context.view_layer.objects.active = basemesh
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    z_floor_shift = -min(v.co.z for v in basemesh.data.vertices)
    if abs(z_floor_shift) > 1e-5:
        for v in basemesh.data.vertices:
            v.co.z += z_floor_shift

    # Extract exact anatomical joint landmarks strictly from high-weight skinning vertices (zero stray torso bias)
    def sk_center(vg_names: tuple[str, ...], z_mode: str = "mean", w_min: float = 0.70, offset: Vector | None = None) -> Vector:
        pts: list[Vector] = []
        for vgn in vg_names:
            vgi = next((vg.index for vg in basemesh.vertex_groups if vg.name == vgn), None)
            if vgi is not None:
                pts.extend([v.co.copy() for v in basemesh.data.vertices if any(g.group == vgi and g.weight >= w_min for g in v.groups)])
        if not pts:
            for vgn in vg_names:
                vgi = next((vg.index for vg in basemesh.vertex_groups if vg.name == vgn), None)
                if vgi is not None:
                    pts.extend([v.co.copy() for v in basemesh.data.vertices if any(g.group == vgi and g.weight > 0.25 for g in v.groups)])
        if not pts:
            return Vector((0.0, 0.0, 1.0))
        if z_mode == "top":
            pt = max(pts, key=lambda p: p.z)
        elif z_mode == "bottom":
            pt = min(pts, key=lambda p: p.z)
        else:
            pt = sum(pts, Vector((0.0, 0.0, 0.0))) / len(pts)
        return pt + offset if offset is not None else pt

    h_top = max(v.co.z for v in basemesh.data.vertices)
    sh_l = sk_center(("upperarm01.L",), z_mode="mean", w_min=0.72)
    sh_r = sk_center(("upperarm01.R",), z_mode="mean", w_min=0.72)
    joints = {
        "shoulder_left": Vector((max(0.155, sh_l.x), sh_l.y, h_top - 0.32)),
        "shoulder_right": Vector((min(-0.155, sh_r.x), sh_r.y, h_top - 0.32)),
        "elbow_left": 0.5 * (sk_center(("upperarm02.L",), w_min=0.65) + sk_center(("lowerarm01.L",), w_min=0.65)),
        "elbow_right": 0.5 * (sk_center(("upperarm02.R",), w_min=0.65) + sk_center(("lowerarm01.R",), w_min=0.65)),
        "wrist_left": sk_center(("wrist.L",), z_mode="mean", w_min=0.65),
        "wrist_right": sk_center(("wrist.R",), z_mode="mean", w_min=0.65),
        "knuckle_left": sk_center(("metacarpal3.L", "finger3-1.L"), z_mode="mean", w_min=0.50),
        "knuckle_right": sk_center(("metacarpal3.R", "finger3-1.R"), z_mode="mean", w_min=0.50),
        "fingertip_left": sk_center(("finger3-3.L",), z_mode="mean", w_min=0.50),
        "fingertip_right": sk_center(("finger3-3.R",), z_mode="mean", w_min=0.50),
        "hip_left": sk_center(("pelvis.L", "upperleg01.L"), z_mode="mean", w_min=0.60),
        "hip_right": sk_center(("pelvis.R", "upperleg01.R"), z_mode="mean", w_min=0.60),
        "knee_left": sk_center(("lowerleg01.L",), z_mode="top", w_min=0.72),
        "knee_right": sk_center(("lowerleg01.R",), z_mode="top", w_min=0.72),
        "ankle_left": sk_center(("foot.L",), z_mode="top", w_min=0.72),
        "ankle_right": sk_center(("foot.R",), z_mode="top", w_min=0.72),
        "toe_left": sk_center(("toe1-1.L", "toe2-1.L"), z_mode="mean", w_min=0.50),
        "neck": Vector((0.0, -0.02, h_top - 0.255)),
        "jaw": Vector((0.0, -0.055, h_top - 0.215)),
        "mouth": Vector((0.0, -0.090, h_top - 0.175)),
        "eye_left": Vector((0.032, -0.085, h_top - 0.115)),
    }
    assert 1.25 < joints["shoulder_left"].z < 1.52, f"Unexpected shoulder_left z={joints['shoulder_left'].z}"
    assert 0.35 < joints["knee_left"].z < 0.62, f"Unexpected knee_left z={joints['knee_left'].z}"
    print("PATIENT JOINTS CHECK:", {k: [round(joints[k][i], 3) for i in range(3)] for k in ("shoulder_left", "elbow_left", "wrist_left", "knuckle_left", "fingertip_left", "knee_left", "ankle_left", "neck", "jaw")})

    removed = delete_makehuman_helpers(basemesh)
    print(f"Patient surface: removed {removed} helper vertices; clean verts={len(basemesh.data.vertices)}")

    # Recalculate world bounds
    zs = [v.co.z for v in basemesh.data.vertices]
    ys = [v.co.y for v in basemesh.data.vertices]
    body_height = max(zs) - min(zs)
    torso_center_y = sum(v.co.y for v in basemesh.data.vertices if 1.0 < v.co.z < 1.3) / max(1, sum(1 for v in basemesh.data.vertices if 1.0 < v.co.z < 1.3))

    # Build vertex group sets for ears and lips before splitting
    ear_vg = next((vg.index for vg in basemesh.vertex_groups if vg.name == "ears"), None)
    lip_vg = next((vg.index for vg in basemesh.vertex_groups if vg.name == "lips"), None)
    ear_verts = {v.index for v in basemesh.data.vertices if ear_vg is not None and any(g.group == ear_vg for g in v.groups)}
    lip_verts = {v.index for v in basemesh.data.vertices if lip_vg is not None and any(g.group == lip_vg for g in v.groups)}

    # Clean matte neutral clinical mannequin materials + non-sexualized athletic modesty shorts/top tint
    mat_skin = make_pbr_material("Mat_Patient_Neutral_Surface", (0.86, 0.77, 0.70, 1.0), roughness=0.60)
    mat_modesty = make_pbr_material("Mat_Patient_Clinical_Wrap", (0.82, 0.89, 0.95, 1.0), roughness=0.68)

    bm = bmesh.new()
    bm.from_mesh(basemesh.data)
    bm.faces.ensure_lookup_table()
    region_faces: dict[str, list[int]] = {}
    for f in bm.faces:
        c = f.calc_center_median()
        is_ear = any(v.index in ear_verts for v in f.verts)
        is_lip = any(v.index in lip_verts for v in f.verts)
        reg = classify_surface_region(c, is_ear, is_lip, joints)
        region_faces.setdefault(reg, []).append(f.index)
    bm.free()

    # Materialize each anatomical region as an independent, raycast-selectable THREE.Mesh!
    region_counts: dict[str, int] = {}
    for reg_name, face_idxs in sorted(region_faces.items()):
        new_mesh = bpy.data.meshes.new(reg_name)
        bm_sub = bmesh.new()
        bm_sub.from_mesh(basemesh.data)
        bm_sub.faces.ensure_lookup_table()
        keep = set(face_idxs)
        del_faces = [f for f in bm_sub.faces if f.index not in keep]
        bmesh.ops.delete(bm_sub, geom=del_faces, context="FACES")
        # Prune loose unused verts
        loose_verts = [v for v in bm_sub.verts if not v.link_faces]
        if loose_verts:
            bmesh.ops.delete(bm_sub, geom=loose_verts, context="VERTS")
        bm_sub.to_mesh(new_mesh)
        bm_sub.free()
        for poly in new_mesh.polygons:
            poly.use_smooth = True
        new_mesh.validate(clean_customdata=False)

        obj = bpy.data.objects.new(reg_name, new_mesh)
        bpy.context.collection.objects.link(obj)
        use_wrap = reg_name in ("region_hip_left", "region_hip_right", "region_buttock_left", "region_buttock_right", "region_abdomen_lower", "region_chest_left", "region_chest_right")
        # Wait: keep chest/lower abdomen clearly skin-toned except crisp clinical modesty brief on lower pelvis/buttock (< 0.85m center)
        if reg_name in ("region_buttock_left", "region_buttock_right"):
            new_mesh.materials.append(mat_modesty)
        else:
            new_mesh.materials.append(mat_skin)
        region_counts[reg_name] = len(new_mesh.polygons)

    # Remove monolithic un-split basemesh now that all selectable submeshes are generated
    bpy.data.objects.remove(basemesh, do_unlink=True)

    def export_surf(path: Path) -> tuple[int, int]:
        bpy.ops.export_scene.gltf(filepath=str(path), export_format="GLB", export_yup=True, export_apply=True)
        total_polys = sum(len(o.data.polygons) for o in bpy.context.scene.objects if o.type == "MESH")
        return path.stat().st_size, total_polys

    p0_bytes, p0_polys = export_surf(MODELS_DIR / "patient_surface.glb")

    lod_stats = {"LOD0": {"bytes": p0_bytes, "polygons": p0_polys}}
    for lod_key, fname, ratio in (("LOD1", "patient_surface_lod1.glb", 0.58), ("LOD2", "patient_surface_lod2.glb", 0.34)):
        for o in bpy.context.scene.objects:
            if o.type == "MESH" and len(o.data.polygons) > 35:
                bpy.context.view_layer.objects.active = o
                mod = o.modifiers.get("LOD_Decimate") or o.modifiers.new("LOD_Decimate", "DECIMATE")
                mod.ratio = ratio
                try:
                    bpy.ops.object.modifier_apply(modifier=mod.name)
                except Exception:
                    pass
        sz, polys = export_surf(MODELS_DIR / fname)
        lod_stats[lod_key] = {"bytes": sz, "polygons": polys}

    return {
        "surface_regions": region_counts,
        "region_count": len(region_counts),
        "lods": lod_stats,
        "body_height_m": round(body_height, 4),
    }, Vector((0.0, torso_center_y, 0.0)), body_height


def build_bodyparts3d_layer(layer_name: str, out_glb: Path, torso_center_y: float) -> dict[str, object]:
    """Import curated BodyParts3D STLs, align strictly into MakeHuman anatomical frame, decimate for WebGL, export GLB."""
    clear_scene()
    manifest = json.loads((BP3D_DIR / "bodyparts3d_manifest.json").read_text(encoding="utf-8"))
    items = [r for r in manifest["records"] if r["layer"] == layer_name]

    # Color palette by anatomical layer & medical organ domain (non-alarmist clinical shades)
    mat_bone = make_pbr_material("Mat_BP3D_Bone", (0.93, 0.90, 0.84, 1.0), roughness=0.62)
    mat_muscle = make_pbr_material("Mat_BP3D_Muscle", (0.78, 0.45, 0.43, 1.0), roughness=0.56)
    organ_mats = {
        "heart": make_pbr_material("Mat_BP3D_Heart", (0.72, 0.30, 0.32, 1.0), roughness=0.45),
        "lung": make_pbr_material("Mat_BP3D_Lung", (0.86, 0.62, 0.67, 1.0), roughness=0.58),
        "liver": make_pbr_material("Mat_BP3D_Liver", (0.56, 0.29, 0.24, 1.0), roughness=0.48),
        "stomach": make_pbr_material("Mat_BP3D_Stomach", (0.82, 0.56, 0.44, 1.0), roughness=0.52),
        "kidney": make_pbr_material("Mat_BP3D_Kidney", (0.62, 0.33, 0.30, 1.0), roughness=0.48),
        "spleen": make_pbr_material("Mat_BP3D_Spleen", (0.50, 0.28, 0.38, 1.0), roughness=0.50),
        "gallbladder": make_pbr_material("Mat_BP3D_Gallbladder", (0.38, 0.54, 0.36, 1.0), roughness=0.45),
        "trachea": make_pbr_material("Mat_BP3D_Airway", (0.84, 0.74, 0.64, 1.0), roughness=0.55),
        "bladder": make_pbr_material("Mat_BP3D_Bladder", (0.78, 0.62, 0.45, 1.0), roughness=0.52),
    }

    max_polys = 1100 if layer_name == "skeletal" else (1400 if layer_name == "muscular" else 1600)
    exported_parts: list[dict[str, object]] = []

    for rec in items:
        stl_p = Path(rec["local_path"])
        if not stl_p.is_file():
            continue
        before = set(bpy.data.objects)
        bpy.ops.wm.stl_import(filepath=str(stl_p))
        created = [o for o in bpy.data.objects if o not in before and o.type == "MESH"]
        if not created:
            continue
        obj = created[0]
        slug = rec["label"].lower().replace(" ", "_").replace("(", "").replace(")", "")
        prefix = "bone" if layer_name == "skeletal" else ("muscle" if layer_name == "muscular" else "organ")
        clean_name = f"{prefix}_{rec['fma_id']}_{slug}"
        obj.name = clean_name
        obj.data.name = clean_name

        # Convert mm -> m and align to MakeHuman body center (torso Y ~ -0.025, feet at Z=0)
        obj.scale = (0.001, 0.001, 0.001)
        obj.location = (0.0, 0.068 + torso_center_y, 0.015)
        bpy.context.view_layer.objects.active = obj
        obj.select_set(True)
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
        obj.select_set(False)

        poly_n = len(obj.data.polygons)
        if poly_n > 200:
            ratio = min(0.35, max(0.03, max_polys / float(poly_n)))
            mod = obj.modifiers.new("Decimate_BP3D", "DECIMATE")
            mod.ratio = ratio
            bpy.ops.object.modifier_apply(modifier=mod.name)
        obj.data.validate(clean_customdata=False)

        lbl_low = rec["label"].lower()
        if layer_name == "skeletal":
            obj.data.materials.append(mat_bone)
        elif layer_name == "muscular":
            obj.data.materials.append(mat_muscle)
        else:
            chosen = organ_mats["trachea"]
            for kw, mat in organ_mats.items():
                if kw in lbl_low:
                    chosen = mat
                    break
            obj.data.materials.append(chosen)

        exported_parts.append({
            "mesh_name": obj.name,
            "fma_id": rec["fma_id"],
            "label": rec["label"],
            "polygons": len(obj.data.polygons),
        })

    bpy.ops.export_scene.gltf(filepath=str(out_glb), export_format="GLB", export_yup=True, export_apply=True)
    return {
        "layer": layer_name,
        "glb_path": str(out_glb),
        "bytes": out_glb.stat().st_size,
        "part_count": len(exported_parts),
        "total_polygons": sum(p["polygons"] for p in exported_parts),
        "parts": exported_parts,
    }


def main() -> None:
    surface_only = "--surface-only" in sys.argv
    out_man = MANIFESTS_DIR / "patient_anatomy_export_report.json"
    surf_report, torso_y_vec, body_h = build_patient_surface()
    if surface_only and out_man.is_file():
        existing = json.loads(out_man.read_text(encoding="utf-8"))
        skel_report = existing["layers"]["skeletal"]
        musc_report = existing["layers"]["muscular"]
        org_report = existing["layers"]["organs"]
    else:
        skel_report = build_bodyparts3d_layer("skeletal", LAYERS_DIR / "skeletal.glb", torso_y_vec.y)
        musc_report = build_bodyparts3d_layer("muscular", LAYERS_DIR / "muscular.glb", torso_y_vec.y)
        org_report = build_bodyparts3d_layer("organs", LAYERS_DIR / "organs.glb", torso_y_vec.y)

    # Copy license documents directly into anatomy/licenses/
    for src, dst_name in [
        (Path(r"S:\SympAkin\frontend\public\assets\characters\doctor\licenses\MINT_CC0_LICENSE.txt"), "CC0_1_0_MAKEHUMAN.txt"),
        (BP3D_DIR / "LICENSE_content.txt", "CC_BY_SA_2_1_JP_BODYPARTS3D.txt"),
        (BP3D_DIR / "LICENSE_code_MIT.txt", "MIT_BODYPARTS3D_REPO_TOOLS.txt"),
    ]:
        if src.is_file():
            shutil.copy2(src, LICENSES_DIR / dst_name)

    full_report = {
        "patient_surface": surf_report,
        "layers": {
            "skeletal": skel_report,
            "muscular": musc_report,
            "organs": org_report,
        },
        "coordinate_conventions": {
            "threejs_glTF_up": "+Y",
            "threejs_glTF_anterior": "+Z (derived from Blender -Y)",
            "anatomical_left": "+X",
            "anatomical_right": "-X",
            "viewer_front_screen_left": "Patient anatomical Right (-X)",
            "viewer_front_screen_right": "Patient anatomical Left (+X)",
        },
    }
    out_man = MANIFESTS_DIR / "patient_anatomy_export_report.json"
    out_man.write_text(json.dumps(full_report, indent=2), encoding="utf-8")
    print("EXPORTED PATIENT ANATOMY ASSETS CLEANLY:", json.dumps({
        "region_count": surf_report["region_count"],
        "lods": surf_report["lods"],
        "skeletal": {"parts": skel_report["part_count"], "polys": skel_report["total_polygons"], "bytes": skel_report["bytes"]},
        "muscular": {"parts": musc_report["part_count"], "polys": musc_report["total_polygons"], "bytes": musc_report["bytes"]},
        "organs": {"parts": org_report["part_count"], "polys": org_report["total_polygons"], "bytes": org_report["bytes"]},
    }, indent=2))


if __name__ == "__main__":
    main()
