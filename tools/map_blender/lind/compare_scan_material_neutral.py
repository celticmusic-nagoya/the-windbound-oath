"""Matched-camera scan-material screening in Blender 5.3.0.
Run on a qualified Actions runner with authorized private input/output transport.
No native save, public artifact upload, geometry edit, or source overwrite.
Arguments after --: source output --sha256 HASH --object NAME --diff IMAGE
 --normal IMAGE --arm IMAGE --camera NAME [--camera NAME ...].
All variant parameters are exploratory, not acceptance thresholds.
"""
import argparse
import hashlib
import json
import struct
import sys
from array import array
from pathlib import Path

import bpy


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def sha(path):
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def geometry_fingerprint():
    h = hashlib.sha256()
    for ob in sorted(bpy.data.objects, key=lambda ob: ob.name):
        if ob.type != "MESH":
            continue
        h.update(ob.name.encode())
        h.update(struct.pack("<16d", *(v for row in ob.matrix_world for v in row)))
        mesh = ob.data
        for collection, prop, width, kind in (
            (mesh.vertices, "co", 3, "f"),
            (mesh.loops, "vertex_index", 1, "i"),
            (mesh.polygons, "loop_start", 1, "i"),
            (mesh.polygons, "loop_total", 1, "i"),
        ):
            vals = array(kind, [0]) * (len(collection) * width)
            collection.foreach_get(prop, vals)
            h.update(struct.pack("<Q", len(vals)))
            h.update(vals.tobytes())
        for layer in mesh.uv_layers:
            vals = array("f", [0]) * (len(mesh.loops) * 2)
            layer.data.foreach_get("uv", vals)
            h.update(layer.name.encode())
            h.update(vals.tobytes())
    return h.hexdigest()


def unique(items, message):
    items = list(items)
    require(len(items) == 1, message)
    return items[0]


def texture(nodes, name):
    n = unique((n for n in nodes if n.type == "TEX_IMAGE" and n.image
                and Path(n.image.filepath).name == name), "texture identity mismatch")
    require(n.image.packed_file or Path(bpy.path.abspath(n.image.filepath)).is_file(),
            "missing texture bytes")
    return n


def destination(node, output, typ, socket):
    return unique((l.to_node for l in node.outputs[output].links
                   if l.to_node.type == typ and l.to_socket.name == socket),
                  "shader graph identity mismatch")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("source", type=Path)
    p.add_argument("output", type=Path)
    for key in ("sha256", "object", "diff", "normal", "arm"):
        p.add_argument("--" + key, required=True)
    p.add_argument("--camera", action="append", required=True)
    a = p.parse_args(sys.argv[sys.argv.index("--") + 1:])
    require(tuple(bpy.app.version) == (5, 3, 0), "wrong Blender version")
    require(sha(a.source) == a.sha256, "source SHA mismatch")
    require(not a.output.exists(), "use a new isolated output directory")
    a.output.mkdir(parents=True, mode=0o700)
    bpy.ops.wm.open_mainfile(filepath=str(a.source.resolve()), load_ui=False)
    sc = bpy.context.scene
    ob = bpy.data.objects.get(a.object)
    require(ob is not None and ob.type == "MESH", "target not found")
    require(len(ob.data.materials) == 1, "unexpected material slots")
    mat = ob.data.materials[0]
    require(mat is not None and mat.use_nodes, "missing node material")
    require(not any(other != ob and other.type == "MESH" and
                    any(m == mat for m in other.data.materials)
                    for other in bpy.data.objects), "shared target material")
    nodes = mat.node_tree.nodes
    td, tn, ta = (texture(nodes, n) for n in (a.diff, a.normal, a.arm))
    hs = destination(td, "Color", "HUE_SAT", "Color")
    nm = destination(tn, "Color", "NORMAL_MAP", "Color")
    sep = destination(ta, "Color", "SEPARATE_COLOR", "Color")
    ao = unique((l.to_node for l in sep.outputs["Red"].links
                 if l.to_node.type == "MIX" and l.to_node.data_type == "RGBA"
                 and l.to_node.blend_type == "MULTIPLY"), "AO mixer mismatch")
    require(not any(s.is_linked for s in (hs.inputs["Saturation"], hs.inputs["Value"],
                 nm.inputs["Strength"], ao.inputs[0])), "linked controls")
    cameras = [bpy.data.objects.get(name) for name in a.camera]
    require(len(set(a.camera)) == len(a.camera) and
            all(cam and cam.type == "CAMERA" for cam in cameras), "invalid camera selection")
    bpy.context.view_layer.update()
    fingerprint = geometry_fingerprint()
    original = (hs.inputs["Saturation"].default_value, hs.inputs["Value"].default_value,
                nm.inputs["Strength"].default_value, ao.inputs[0].default_value)
    # All variants use the same geometry, camera, exposure, light and samples.
    # The baseline has the original material but neutral illumination.
    for obj in bpy.data.objects:
        if obj.type == "LIGHT":
            obj.hide_render = True
    world = bpy.data.worlds.new("Neutral material QA")
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value = (0.8, 0.8, 0.8, 1.0)
    bg.inputs["Strength"].default_value = 1.0
    sc.world = world
    for layer in sc.view_layers:
        layer.material_override = None
    sc.render.resolution_x = 640
    sc.render.resolution_y = 360
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = "PNG"
    sc.render.film_transparent = False
    if sc.render.engine == "CYCLES":
        sc.cycles.samples = 32
        sc.cycles.seed = 0
        sc.cycles.use_denoising = True
    variants = {"baseline": original,
                "ao_only": (original[0], original[1], original[2], 0.0),
                "balanced": (0.40, 1.10, 0.75, 0.15)}
    rows = []
    for tag, vals in variants.items():
        for socket, value in zip((hs.inputs["Saturation"], hs.inputs["Value"],
                                  nm.inputs["Strength"], ao.inputs[0]), vals):
            socket.default_value = value
        for i, cam in enumerate(cameras):
            sc.camera = cam
            dest = a.output / f"{tag}_{i:02d}.png"
            sc.render.filepath = str(dest.resolve())
            bpy.ops.render.render(write_still=True)
            require(dest.is_file() and dest.stat().st_size > 0, "missing render")
            require(geometry_fingerprint() == fingerprint, "mesh or UV changed")
            rows.append({"variant": tag, "camera_index": i, "sha256": sha(dest)})
    require(sha(a.source) == a.sha256, "source modified")
    report = {"blender": bpy.app.version_string, "input_sha256": a.sha256,
              "geometry_sha256": fingerprint,
              "parameter_order": ["saturation", "value", "normal_strength", "ao_factor"],
              "variants": variants, "renders": rows,
              "status": "SCREENING_ONLY_NOT_G2_PASS"}
    (a.output / "report.json").write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    main()
