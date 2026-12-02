"""CR2 QA: native reopen, determinism vs second build, game-LOD GLB export with measured deviation.
usage: python3 qa_cliff_module.py NATIVE.blend SECOND_METRICS.json OUTDIR
"""
import sys, os, json, hashlib
import numpy as np
import bpy
from mathutils.bvhtree import BVHTree

blend, second, out = sys.argv[1:4]
os.makedirs(out, exist_ok=True)
def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()
res = {"native_sha256": sha(blend)}
bpy.ops.wm.open_mainfile(filepath=blend)
objs = {o.name: o for o in bpy.data.objects}
hero = [o for o in bpy.data.collections["CR2_native_hero"].objects]
res["reopen"] = dict(objects=len(objs), hero=len(hero), materials=len(bpy.data.materials),
                     node_groups=sorted(ng.name for ng in bpy.data.node_groups))
# geometry digest recomputed after reopen (same order as builder: cliff, cap, stacks, blocks)
order = [objs["CR2_Cliff_Face"], objs["CR2_Turf_Cap"]] + sorted([o for o in hero if o.name.startswith("CR2_SeaStack_")], key=lambda o: o.name) \
        + [o for o in hero if o.name.startswith(("CR2_Reef_", "CR2_StackReef_"))]
blocks = [o for o in hero if o.name.startswith(("CR2_Reef_", "CR2_StackReef_"))]
blocks.sort(key=lambda o: (0 if o.name.startswith("CR2_Reef_") else 1, int(o.name.rsplit("_", 1)[1])))
order = order[:2] + order[2:2 + 7] + blocks
h = hashlib.sha256()
for o in order:
    co = np.zeros(len(o.data.vertices) * 3); o.data.vertices.foreach_get("co", co)
    h.update(np.round(co, 4).astype(np.float32).tobytes())
res["reopen_geometry_digest"] = h.hexdigest()
m2 = json.load(open(second))
res["second_build_geometry_digest"] = m2["geometry_digest"]
res["deterministic_regen"] = res["reopen_geometry_digest"] == m2["geometry_digest"]

# manifold/degenerate checks on hero meshes
import bmesh
chk = {}
for o in hero:
    bm = bmesh.new(); bm.from_mesh(o.data)
    deg = sum(1 for f in bm.faces if f.calc_area() < 1e-8)
    nonman = sum(1 for e in bm.edges if not e.is_manifold and not e.is_boundary)
    chk[o.name] = dict(v=len(bm.verts), f=len(bm.faces), degenerate=deg, nonmanifold_edges=nonman)
    bm.free()
res["mesh_checks_summary"] = dict(objects=len(chk), degenerate_total=sum(c["degenerate"] for c in chk.values()),
                                  nonmanifold_total=sum(c["nonmanifold_edges"] for c in chk.values()))

# ---- game LOD: separate copies, native untouched
def tri(o):
    me = o.data; me.calc_loop_triangles(); return len(me.loop_triangles)
def sample_dev(src, lod, n=40000, seed=5):
    me = src.data; me.calc_loop_triangles()
    tris = np.array([[me.vertices[i].co[:] for i in t.vertices] for t in me.loop_triangles])
    a = 0.5 * np.linalg.norm(np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0]), axis=1)
    r = np.random.default_rng(seed); idx = r.choice(len(tris), n, p=a / a.sum())
    u = r.random((n, 2)); m = u.sum(1) > 1; u[m] = 1 - u[m]
    pts = tris[idx, 0] + u[:, :1] * (tris[idx, 1] - tris[idx, 0]) + u[:, 1:] * (tris[idx, 2] - tris[idx, 0])
    lm = lod.data; lm.calc_loop_triangles()
    bvh = BVHTree.FromPolygons([v.co[:] for v in lm.vertices], [t.vertices[:] for t in lm.loop_triangles])
    d = np.array([bvh.find_nearest(p)[3] for p in pts])
    return dict(mean_m=float(d.mean()), p95_m=float(np.percentile(d, 95)), max_m=float(d.max()))
lod_coll = bpy.data.collections.new("CR2_game_LOD0"); bpy.context.scene.collection.children.link(lod_coll)
ratios = {"CR2_Cliff_Face": 0.10, "CR2_Turf_Cap": 0.08}
lods, lod_rep = [], {}
for o in hero:
    r = ratios.get(o.name, 0.35)
    c = o.copy(); c.data = o.data.copy(); c.name = o.name.replace("CR2_", "LOD0_"); lod_coll.objects.link(c)
    for md in list(c.modifiers):
        c.modifiers.remove(md)  # grass scatter is not exported to LOD0 (runtime instancing lane)
    dm = c.modifiers.new("dec", 'DECIMATE'); dm.ratio = r
    dg = bpy.context.evaluated_depsgraph_get(); me = bpy.data.meshes.new_from_object(c.evaluated_get(dg))
    c.modifiers.clear(); c.data = me
    lods.append(c)
    if o.name in ("CR2_Cliff_Face", "CR2_Turf_Cap", "CR2_SeaStack_00"):
        lod_rep[o.name] = dict(native_tris=tri(o), lod_tris=tri(c), dev=sample_dev(o, c))
res["lod0"] = dict(per_object=lod_rep, total_native_tris=int(sum(tri(o) for o in hero)), total_lod_tris=int(sum(tri(c) for c in lods)))
for o in bpy.data.objects:
    o.select_set(o in lods)
glb = os.path.join(out, "CR2_game_LOD0.glb")
bpy.ops.export_scene.gltf(filepath=glb, export_format='GLB', use_selection=True, export_apply=True, export_materials='PLACEHOLDER')
res["lod0_glb"] = dict(path=os.path.basename(glb), sha256=sha(glb), bytes=os.path.getsize(glb))
# re-import GLB into empty scene and count
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=glb)
t = 0
for o in bpy.data.objects:
    if o.type == 'MESH':
        o.data.calc_loop_triangles(); t += len(o.data.loop_triangles)
res["lod0_glb_reimport"] = dict(meshes=sum(1 for o in bpy.data.objects if o.type == 'MESH'), tris=t, match=t == res["lod0"]["total_lod_tris"])
json.dump(res, open(os.path.join(out, "CR2_qa.json"), "w"), indent=1)
print("CR2_QA", json.dumps({k: res[k] for k in ("deterministic_regen", "mesh_checks_summary", "lod0", "lod0_glb", "lod0_glb_reimport")}))
