"""Binary GLB validator for SympAkin V7.0-B doctor rigs (all 3 LODs).

Parses raw GLB JSON + binary buffer chunks directly without external DCC tools.
Verifies 163 bones, 60 body morph targets (15 visemes + 45 ARKit controls),
9 lower-teeth morph targets, 17 animation clips, non-zero morph deltas for
every non-silence morph, zero NaN/Inf values, monotonic triangle reduction,
and SHA-256 checksums.
"""
from __future__ import annotations

import hashlib
import json
import math
import struct
from pathlib import Path
from typing import Any

import numpy as np

ROOT = Path(r"S:\SympAkin")
MODELS_DIR = ROOT / "frontend" / "public" / "assets" / "characters" / "doctor" / "models"
OUT_JSON = ROOT / "artifacts" / "digital_human_v7_0_b" / "manifests" / "glb_binary_validation.json"

EXPECTED_VISEMES = [
    "viseme_sil", "viseme_PP", "viseme_FF", "viseme_TH", "viseme_DD",
    "viseme_kk", "viseme_CH", "viseme_SS", "viseme_nn", "viseme_RR",
    "viseme_aa", "viseme_E", "viseme_I", "viseme_O", "viseme_U",
]

EXPECTED_CLIPS = [
    "IDLE_SEATED", "GREETING", "LISTENING", "ATTENTIVE_NOD", "NOTE_TAKING",
    "TABLET_READING", "PROCESSING", "ASKING_QUESTION", "EXPLAINING",
    "CLARIFYING", "WAITING_FOR_CONFIRMATION", "ACKNOWLEDGING", "CONCERNED",
    "SESSION_COMPLETE", "FAREWELL", "BODY_MAP_INDICATE", "SUMMARY_EXPLAIN",
]

EXPECTED_TEETH_MORPHS = [
    "jawOpen", "viseme_aa", "viseme_O", "viseme_E", "viseme_kk",
    "viseme_DD", "viseme_CH", "viseme_TH", "viseme_nn",
]

COMPONENT_DTYPE = {
    5120: np.int8,
    5121: np.uint8,
    5122: np.int16,
    5123: np.uint16,
    5125: np.uint32,
    5126: np.float32,
}
TYPE_COMPONENTS = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT2": 4, "MAT3": 9, "MAT4": 16}


def parse_glb(path: Path) -> tuple[dict[str, Any], bytes]:
    raw = path.read_bytes()
    magic, version, length = struct.unpack_from("<III", raw, 0)
    if magic != 0x46546C67 or version != 2:
        raise ValueError(f"Invalid GLB header in {path}: magic={hex(magic)} version={version}")
    if length != len(raw):
        raise ValueError(f"GLB length mismatch in {path}: header={length} actual={len(raw)}")
    pos = 12
    gltf_json: dict[str, Any] = {}
    bin_chunk = b""
    while pos < len(raw):
        chunk_len, chunk_type = struct.unpack_from("<II", raw, pos)
        pos += 8
        chunk_data = raw[pos : pos + chunk_len]
        pos += chunk_len
        if chunk_type == 0x4E4F534A:  # JSON
            gltf_json = json.loads(chunk_data.decode("utf-8"))
        elif chunk_type == 0x004E4942:  # BIN
            bin_chunk = chunk_data
    return gltf_json, bin_chunk


def read_accessor_floats(gltf: dict[str, Any], bin_chunk: bytes, acc_idx: int) -> np.ndarray:
    acc = gltf["accessors"][acc_idx]
    comp_type = acc["componentType"]
    dtype = COMPONENT_DTYPE[comp_type]
    n_comp = TYPE_COMPONENTS[acc["type"]]
    count = int(acc["count"])

    if "bufferView" in acc:
        bv = gltf["bufferViews"][acc["bufferView"]]
        offset = int(bv.get("byteOffset", 0)) + int(acc.get("byteOffset", 0))
        stride = bv.get("byteStride")
        item_size = np.dtype(dtype).itemsize * n_comp
        if stride and stride != item_size:
            out = np.empty((count, n_comp), dtype=dtype)
            for i in range(count):
                start = offset + i * stride
                out[i] = np.frombuffer(bin_chunk, dtype=dtype, count=n_comp, offset=start)
            base = out.astype(np.float32)
        else:
            arr = np.frombuffer(bin_chunk, dtype=dtype, count=count * n_comp, offset=offset)
            base = arr.reshape((count, n_comp)).astype(np.float32).copy()
    else:
        base = np.zeros((count, n_comp), dtype=np.float32)

    sparse = acc.get("sparse")
    if sparse:
        scount = int(sparse["count"])
        idx_info = sparse["indices"]
        idx_bv = gltf["bufferViews"][idx_info["bufferView"]]
        idx_dtype = COMPONENT_DTYPE[idx_info["componentType"]]
        idx_off = int(idx_bv.get("byteOffset", 0)) + int(idx_info.get("byteOffset", 0))
        indices = np.frombuffer(bin_chunk, dtype=idx_dtype, count=scount, offset=idx_off).astype(np.int64)

        val_info = sparse["values"]
        val_bv = gltf["bufferViews"][val_info["bufferView"]]
        val_off = int(val_bv.get("byteOffset", 0)) + int(val_info.get("byteOffset", 0))
        values = np.frombuffer(bin_chunk, dtype=dtype, count=scount * n_comp, offset=val_off).reshape((scount, n_comp)).astype(np.float32)
        base[indices] = values

    return base


def validate_one_glb(path: Path) -> dict[str, Any]:
    sha = hashlib.sha256(path.read_bytes()).hexdigest()
    size_bytes = path.stat().st_size
    gltf, bin_chunk = parse_glb(path)

    nodes = gltf.get("nodes", [])
    skins = gltf.get("skins", [])
    bone_count = len(skins[0]["joints"]) if skins else 0
    meshes = gltf.get("meshes", [])
    animations = gltf.get("animations", [])
    clip_names = [a.get("name", "") for a in animations]

    total_tris = 0
    nan_inf_count = 0
    mesh_summaries: list[dict[str, Any]] = []
    body_morph_names: list[str] = []
    body_zero_morphs: list[str] = []
    teeth_morph_names: list[str] = []
    teeth_zero_morphs: list[str] = []
    stylus_node_found = False

    for n in nodes:
        if "stylus" in str(n.get("name", "")).lower():
            stylus_node_found = True

    for m in meshes:
        mname = str(m.get("name", ""))
        target_names = list(m.get("extras", {}).get("targetNames", []))
        m_tris = 0
        m_morph_max: dict[str, float] = {}
        for prim in m.get("primitives", []):
            if "indices" in prim:
                m_tris += int(gltf["accessors"][prim["indices"]]["count"]) // 3
            elif "POSITION" in prim.get("attributes", {}):
                m_tris += int(gltf["accessors"][prim["attributes"]["POSITION"]]["count"]) // 3

            if "POSITION" in prim.get("attributes", {}):
                pos_arr = read_accessor_floats(gltf, bin_chunk, prim["attributes"]["POSITION"])
                if not np.all(np.isfinite(pos_arr)):
                    nan_inf_count += int(np.sum(~np.isfinite(pos_arr)))

            for t_idx, target in enumerate(prim.get("targets", [])):
                tname = target_names[t_idx] if t_idx < len(target_names) else f"target_{t_idx}"
                if "POSITION" in target:
                    delta = read_accessor_floats(gltf, bin_chunk, target["POSITION"])
                    if not np.all(np.isfinite(delta)):
                        nan_inf_count += int(np.sum(~np.isfinite(delta)))
                    mag = float(np.max(np.abs(delta))) if delta.size else 0.0
                    m_morph_max[tname] = max(m_morph_max.get(tname, 0.0), mag)

        total_tris += m_tris
        if target_names:
            mesh_summaries.append({
                "name": mname,
                "triangles": m_tris,
                "morph_count": len(target_names),
                "max_delta_m": round(max(m_morph_max.values(), default=0.0), 6),
                "zero_morphs": [k for k in target_names if m_morph_max.get(k, 0.0) <= 1e-6],
            })
            if "teeth" in mname.lower():
                if len(target_names) > len(teeth_morph_names):
                    teeth_morph_names = target_names
                    teeth_zero_morphs = [k for k in target_names if m_morph_max.get(k, 0.0) <= 1e-6]
            elif len(target_names) > len(body_morph_names):
                body_morph_names = target_names
                body_zero_morphs = [k for k in target_names if m_morph_max.get(k, 0.0) <= 1e-6]

    # Check clip keyframes for NaN/Inf and duration
    clip_durations: dict[str, float] = {}
    for anim in animations:
        max_t = 0.0
        for samp in anim.get("samplers", []):
            inp = read_accessor_floats(gltf, bin_chunk, samp["input"])
            out = read_accessor_floats(gltf, bin_chunk, samp["output"])
            if not np.all(np.isfinite(inp)):
                nan_inf_count += int(np.sum(~np.isfinite(inp)))
            if not np.all(np.isfinite(out)):
                nan_inf_count += int(np.sum(~np.isfinite(out)))
            if inp.size:
                max_t = max(max_t, float(np.max(inp)))
        clip_durations[anim.get("name", "unnamed")] = round(max_t, 3)

    missing_visemes = [v for v in EXPECTED_VISEMES if v not in body_morph_names]
    missing_clips = [c for c in EXPECTED_CLIPS if c not in clip_names]
    missing_teeth = [t for t in EXPECTED_TEETH_MORPHS if t not in teeth_morph_names]
    unexpected_zero_body = [k for k in body_zero_morphs if k != "viseme_sil"]

    # Check stylus parent bone
    stylus_parent = None
    for n in nodes:
        for ch_idx in n.get("children", []):
            ch_name = str(nodes[ch_idx].get("name", ""))
            if "stylus" in ch_name.lower():
                stylus_parent = str(n.get("name", ""))

    return {
        "file": path.name,
        "path": str(path),
        "size_bytes": size_bytes,
        "sha256": sha,
        "bone_count": bone_count,
        "mesh_count": len(meshes),
        "total_triangles": total_tris,
        "body_morph_count": len(body_morph_names),
        "body_morph_names": body_morph_names,
        "body_zero_delta_non_sil": unexpected_zero_body,
        "missing_visemes": missing_visemes,
        "teeth_morph_count": len(teeth_morph_names),
        "teeth_morph_names": teeth_morph_names,
        "teeth_zero_delta": teeth_zero_morphs,
        "missing_teeth_morphs": missing_teeth,
        "clip_count": len(clip_names),
        "clip_names": clip_names,
        "clip_durations_sec": clip_durations,
        "missing_clips": missing_clips,
        "stylus_found": stylus_node_found,
        "stylus_parent": stylus_parent,
        "nan_inf_count": nan_inf_count,
        "morph_meshes": mesh_summaries,
        "valid": (
            bone_count == 163
            and len(body_morph_names) >= 60
            and not missing_visemes
            and not unexpected_zero_body
            and len(teeth_morph_names) >= 9
            and not missing_teeth
            and not teeth_zero_morphs
            and len(clip_names) >= 17
            and not missing_clips
            and nan_inf_count == 0
        ),
    }


def main() -> int:
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    targets = [
        MODELS_DIR / "doctor_primary.glb",
        MODELS_DIR / "doctor_lod1.glb",
        MODELS_DIR / "doctor_lod2.glb",
    ]
    results = [validate_one_glb(p) for p in targets]
    tris = [r["total_triangles"] for r in results]
    monotonic_lod = tris[0] > tris[1] > tris[2]
    all_valid = all(r["valid"] for r in results) and monotonic_lod

    report = {
        "schema_version": "1.0.0",
        "all_valid": all_valid,
        "monotonic_lod_reduction": monotonic_lod,
        "lod_triangles": {r["file"]: r["total_triangles"] for r in results},
        "models": results,
    }
    OUT_JSON.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"GLB validation all_valid={all_valid} monotonic={monotonic_lod} tris={report['lod_triangles']}")
    for r in results:
        print(
            f"  {r['file']}: bones={r['bone_count']} body_morphs={r['body_morph_count']} "
            f"teeth_morphs={r['teeth_morph_count']} clips={r['clip_count']} "
            f"zero_non_sil={r['body_zero_delta_non_sil']} nan_inf={r['nan_inf_count']} "
            f"stylus={r['stylus_found']}(parent={r['stylus_parent']}) valid={r['valid']}"
        )
    return 0 if all_valid else 1


if __name__ == "__main__":
    raise SystemExit(main())
