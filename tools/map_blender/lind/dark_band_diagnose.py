"""Cliff S1-R2 dark-band causal isolation (Blender 5.3.0, read-only; no native save).

For each camera: render (a) original material + scene lights, (b) clay + scene lights,
(c) clay + uniform white world (ambient occlusion only), (d) clay + scene lights with all
cast shadows disabled. In addition an exact per-pixel camera ray cast records hit object,
depth, geometric normal, N.L per sun, and whether/what occludes each sun ray.
Args after --: source output --sha256 H --camera NAME [...] [--res W H] [--samples N]
"""
import argparse, hashlib, json, sys, struct
from array import array
from pathlib import Path
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree


def need(c, m):
    if not c:
        raise RuntimeError(m)


def sha(p):
    with open(p, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def fingerprint():
    h = hashlib.sha256()
    for ob in sorted(bpy.data.objects, key=lambda o: o.name):
        if ob.type != "MESH":
            continue
        h.update(ob.name.encode())
        h.update(struct.pack("<16d", *(v for r in ob.matrix_world for v in r)))
        vals = array("f", [0]) * (len(ob.data.vertices) * 3)
        ob.data.vertices.foreach_get("co", vals)
        h.update(vals.tobytes())
    return h.hexdigest()


a = argparse.ArgumentParser()
a.add_argument("source", type=Path)
a.add_argument("output", type=Path)
a.add_argument("--sha256", required=True)
a.add_argument("--camera", action="append", required=True)
a.add_argument("--res", nargs=2, type=int, default=[480, 270])
a.add_argument("--samples", type=int, default=24)
a = a.parse_args(sys.argv[sys.argv.index("--") + 1:])
need(tuple(bpy.app.version) == (5, 3, 0), "wrong Blender")
need(sha(a.source) == a.sha256, "source SHA mismatch")
need(not a.output.exists(), "output must be new")
a.output.mkdir(parents=True)
bpy.ops.wm.open_mainfile(filepath=str(a.source.resolve()), load_ui=False)
sc = bpy.context.scene
missing = [im.name for im in bpy.data.images if im.source == "FILE" and not im.packed_file
           and not Path(bpy.path.abspath(im.filepath)).is_file()]
need(not missing, f"missing textures {missing}")
fp0 = fingerprint()
W, H = a.res
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = W, H, 100
sc.render.image_settings.file_format = "PNG"
sc.cycles.samples, sc.cycles.seed, sc.cycles.use_denoising = a.samples, 0, True
suns = [o for o in bpy.data.objects if o.type == "LIGHT" and not o.hide_render]
world0 = sc.world
clay = bpy.data.materials.new("DIAG_clay")
clay.use_nodes = True
clay.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.5, 0.5, 0.5, 1)
clay.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.9
white = bpy.data.worlds.new("DIAG_uniform")
white.use_nodes = True
white.node_tree.nodes["Background"].inputs["Color"].default_value = (1, 1, 1, 1)
shadow0 = {o.name: o.visible_shadow for o in bpy.data.objects}
vl = sc.view_layers[0]


def setup(mode):
    vl.material_override = None if mode == "full" else clay
    sc.world = white if mode == "clay_uniform" else world0
    for o in suns:
        o.hide_render = mode == "clay_uniform"
    for o in bpy.data.objects:
        if o.name in shadow0:
            o.visible_shadow = False if mode == "clay_noshadow" else shadow0[o.name]


report = {"blender": "5.3.0", "input_sha256": a.sha256, "geometry_sha256": fp0,
          "suns": [{"name": o.name, "dir_to_light": list((o.matrix_world.to_quaternion() @ Vector((0, 0, 1))).normalized()),
                    "strength": o.data.energy} for o in suns], "cameras": {}}
dg = bpy.context.evaluated_depsgraph_get()
for ci, cname in enumerate(a.camera):
    cam = bpy.data.objects[cname]
    sc.camera = cam
    renders = {}
    for mode in ("full", "clay_light", "clay_uniform", "clay_noshadow"):
        setup(mode)
        dest = a.output / f"{cname}_{mode}.png"
        sc.render.filepath = str(dest)
        bpy.ops.render.render(write_still=True)
        renders[mode] = sha(dest)
    setup("full")
    dg = bpy.context.evaluated_depsgraph_get()
    if "bvh" not in globals():
        verts, polys, owner = [], [], []
        for o in bpy.data.objects:
            if o.type != "MESH" or o.hide_render or not o.visible_shadow and not o.visible_camera:
                continue
            if o.name.startswith(("R1_Flowers", "R1_Grass")):
                continue  # scatter instances: not occluders at cliff scale, dominate memory
            ev = o.evaluated_get(dg)
            me = ev.to_mesh()
            mw = o.matrix_world
            base = len(verts)
            verts.extend(mw @ v.co for v in me.vertices)
            for t in me.loop_triangles:
                polys.append([base + i for i in t.vertices])
                owner.append(o.name)
            ev.to_mesh_clear()
        globals()["bvh"] = BVHTree.FromPolygons(verts, polys, all_triangles=True)
        globals()["owner"] = owner
    # exact camera rays at render resolution / 2
    gw, gh = W // 2, H // 2
    fr = [cam.matrix_world @ v for v in cam.data.view_frame(scene=sc)]  # tr, br, bl, tl
    origin = cam.matrix_world.translation
    rows = []
    for j in range(gh):
        v = (j + 0.5) / gh
        for i in range(gw):
            u = (i + 0.5) / gw
            top = fr[3].lerp(fr[0], u)
            bot = fr[2].lerp(fr[1], u)
            p = top.lerp(bot, v)
            d = (p - origin).normalized()
            loc, nrm, fi, _ = bvh.ray_cast(origin, d)
            hit = loc is not None
            if hit and nrm.dot(d) > 0:
                nrm = -nrm
            if not hit:
                rows.append([i, j, "", -1, 0, 0, 0, []])
                continue
            per = []
            for s in report["suns"]:
                L = Vector(s["dir_to_light"])
                ndl = nrm.dot(L)
                l2, _, f2, _ = bvh.ray_cast(loc + nrm * 0.02, L)
                per.append([round(ndl, 4), owner[f2] if l2 is not None else ""])
            rows.append([i, j, owner[fi], round((loc - origin).length, 3), round(nrm.x, 4), round(nrm.y, 4),
                         round(nrm.z, 4), per])
    (a.output / f"{cname}_rays.json").write_text(json.dumps({"grid": [gw, gh], "rows": rows}))
    report["cameras"][cname] = {"renders": renders, "rays_sha256": sha(a.output / f"{cname}_rays.json")}
need(fingerprint() == fp0, "geometry changed")
(a.output / "report.json").write_text(json.dumps(report, indent=1))
print("DIAG_DONE")
