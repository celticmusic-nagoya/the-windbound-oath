"""Leaf #557 explicit petiole connector + gentle blade cupping (TWO-ENV-P9-R2, forest #482). Isolated copy -> NEW file.
ChatGPT P9 QA: 9.9 mm unsigned rim->stem distance and a population rank do not prove physical contact; check nearest
point + signed/segment overlap or add explicit connector geometry; leaf reads angular/flat.
Measures (before/after): signed distance of the petiole rim vertex to the stem surface (stem normal sign), the segment
rim->nearest stem point (does it pass through stone?), and the same signed distance over all 561 leaves (systemic).
Adds a separate object 'A5_Ivy_Petiole_557' (tapered 8-sided tube) from 2 mm INSIDE the stem surface to 1 mm inside the
blade base; cups only leaf 557's blade (margins lifted away from the stone, midrib kept). Other leaves untouched.
usage: blender -b --factory-startup IN.blend --python this.py -- OUT.blend OUTDIR"""
import bpy, bmesh, sys, json, math, hashlib
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

OUT, OD = sys.argv[sys.argv.index("--") + 1:][:2]
TARGET, PET, NV = 557, 12, 23
dg = bpy.context.evaluated_depsgraph_get()
L = bpy.data.objects['A5_Ivy_Leaves']; me = L.data; NL = len(me.polygons) // 22
S = bpy.data.objects['A5_Ivy_Stems']
stem = BVHTree.FromObject(S, dg)
stones = [o for o in bpy.data.objects if o.type == 'MESH' and any(k in o.name for k in
          ('Flank_Walls', 'Piers', 'Spandrel', 'Voussoirs', 'Relief', 'Fallen'))]
sbv = [BVHTree.FromObject(o, dg) for o in stones]
mw, mi = L.matrix_world, L.matrix_world.inverted()


def leaf(i):
    return [mw @ me.vertices[i * NV + k].co for k in range(NV)]


def stone_sd(p):
    best = None
    for b in sbv:
        h = b.find_nearest(p)
        if h[0] is not None and (best is None or h[3] < best[3]):
            best = h
    return (p - best[0]).dot(best[1]), best


def stem_sd(p):
    loc, nrm, _, d = stem.find_nearest(p)
    return (p - loc).dot(nrm), loc, nrm


def seg_hits_stone(a, b):
    d = b - a
    for bv in sbv:
        h = bv.ray_cast(a, d.normalized(), d.length)
        if h[0] is not None:
            return True
    return False


def digest_other():
    h = hashlib.sha256()
    co = np.empty(len(me.vertices) * 3, dtype=np.float32)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    mask = np.ones(len(co), bool); mask[TARGET * NV:(TARGET + 1) * NV] = False
    h.update(co[mask].round(6).tobytes())
    return h.hexdigest()


pop = np.array([stem_sd(leaf(i)[PET])[0] for i in range(NL)])
before = leaf(TARGET)
sd0, nearest, n_st = stem_sd(before[PET])
rep = {"leaf": TARGET, "leaves": NL,
       "before": {"rim_signed_to_stem_m": round(sd0, 4), "rim_to_nearest_segment_hits_stone": seg_hits_stone(before[PET], nearest),
                  "stone_clearance_min_m": round(min(stone_sd(p)[0] for p in before), 4)},
       "population_rim_signed_to_stem_m": {"p10": round(float(np.percentile(pop, 10)), 4), "p50": round(float(np.median(pop)), 4),
                                         "p90": round(float(np.percentile(pop, 90)), 4),
                                         "touching_or_embedded_le_1mm": int((pop <= 0.001).sum()),
                                         "gap_gt_5mm": int((pop > 0.005).sum())},
       "note": "no leaf in A5 has petiole geometry; the population gap is systemic, not specific to #557"}
other0 = digest_other()
# ---- cup the blade: lift margin vertices away from the stone, proportional to squared distance from the midrib
base = before[PET]
tip = max(before, key=lambda p: (p - base).length)
axis = (tip - base).normalized()
nrm = (before[1] - before[0]).cross(before[2] - before[0]).normalized()
_, sh = stone_sd(sum(before, Vector()) / NV)
if nrm.dot(sh[1]) < 0:
    nrm = -nrm                                         # +nrm points away from the stone
blade_len = (tip - base).length
for k in range(NV):
    p = before[k]
    rel = p - base
    along = rel.dot(axis)
    lateral = (rel - axis * along).length
    lift = 0.22 * (lateral ** 2) / max(blade_len * 0.5, 1e-6) + 0.03 * math.sin(math.pi * min(along / blade_len, 1.0)) * blade_len * 0.1
    me.vertices[TARGET * NV + k].co = mi @ (p + nrm * lift)
me.update()
after = leaf(TARGET)
# ---- explicit petiole: tapered tube from 2 mm inside the stem surface to 1 mm inside the blade base
cen = sum(after, Vector()) / NV
b_end = after[PET] + (cen - after[PET]).normalized() * 0.001
sdb, loc, ns = stem_sd(after[PET])
s_end = loc - ns * 0.002
ring, r0, r1, segs = 8, 0.0016, 0.0010, 5
bm = bmesh.new()
d = b_end - s_end
t = d.normalized()
u = t.orthogonal().normalized(); v = t.cross(u)
rings = []
for i in range(segs + 1):
    f = i / segs
    c = s_end + d * f + nrm * 0.004 * math.sin(math.pi * f)   # slight arch, away from the stone
    r = r0 + (r1 - r0) * f
    rings.append([bm.verts.new(c + (u * math.cos(a) + v * math.sin(a)) * r)
                  for a in (2 * math.pi * k / ring for k in range(ring))])
for i in range(segs):
    for k in range(ring):
        bm.faces.new([rings[i][k], rings[i][(k + 1) % ring], rings[i + 1][(k + 1) % ring], rings[i + 1][k]])
bm.faces.new(list(reversed(rings[0]))); bm.faces.new(rings[-1])
pm = bpy.data.meshes.new('A5_Ivy_Petiole_557')
bm.to_mesh(pm); bm.free()
pm.materials.append(S.data.materials[0] if S.data.materials else None)
po = bpy.data.objects.new('A5_Ivy_Petiole_557', pm)
for c in L.users_collection:
    c.objects.link(po)
bpy.context.view_layer.update()
pv = [po.matrix_world @ x.co for x in pm.vertices]
centre_line = [s_end + d * (i / 20) + nrm * 0.004 * math.sin(math.pi * i / 20) for i in range(21)]
blade_bvh = BVHTree.FromPolygons(after, [[0, k, k + 1] for k in range(1, NV - 1)] + [[0, NV - 1, 1]])
rep["after"] = {
    "rim_signed_to_stem_m": round(stem_sd(after[PET])[0], 4),
    "connector_stem_end_signed_m": round(stem_sd(s_end)[0], 4),            # < 0: embedded in the stem
    "connector_blade_end_to_blade_m": round(blade_bvh.find_nearest(b_end)[3], 5),
    "connector_length_m": round(d.length, 4),
    "connector_centreline_hits_stone": any(seg_hits_stone(centre_line[i], centre_line[i + 1]) for i in range(20)),
    "connector_min_stone_clearance_m": round(min(stone_sd(p)[0] for p in pv), 4),
    "blade_stone_clearance_min_m": round(min(stone_sd(p)[0] for p in after), 4),
    "blade_len_m": round((max(after, key=lambda p: (p - after[PET]).length) - after[PET]).length, 4),
    "max_cup_lift_m": round(max((a - b).length for a, b in zip(after, before)), 4)}
rep["other_leaves_unchanged"] = digest_other() == other0
rep["connector_object"] = po.name
ok = (rep["after"]["connector_stem_end_signed_m"] < 0 and rep["after"]["connector_blade_end_to_blade_m"] < 0.0015
      and not rep["after"]["connector_centreline_hits_stone"] and rep["after"]["connector_min_stone_clearance_m"] > 0
      and rep["after"]["blade_stone_clearance_min_m"] > 0 and rep["other_leaves_unchanged"])
rep["geometric_connection_check"] = "PASS" if ok else "FAIL"
# registered views identical to P9 (same camera locations / lens) + a petiole close-up
scn = bpy.context.scene
scn.render.engine = 'BLENDER_EEVEE'
scn.render.resolution_x, scn.render.resolution_y = 960, 720
views = {"V1_normal": (Vector((-2.3191, 0.5453, 3.2316)), Vector((-2.3415, 0.5499, 2.7822)), 50),
         "V2_side70": (Vector((-2.2537, 0.9635, 2.9362)), Vector((-2.3415, 0.5499, 2.7822)), 50),
         "V3_petiole": (None, None, 85)}
mid = (s_end + b_end) / 2
side = t.cross(nrm).normalized()
views["V3_petiole"] = (mid + side * 0.09 + nrm * 0.05, mid, 85)
for name, (loc_, tgt, lens) in views.items():
    cam = bpy.data.objects.new('QA_' + name, bpy.data.cameras.new('QA_' + name)); scn.collection.objects.link(cam)
    cam.data.lens = lens; cam.location = loc_
    cam.rotation_euler = (tgt - loc_).to_track_quat('-Z', 'Y').to_euler()
    scn.camera = cam; scn.render.filepath = f"{OD}/leaf557_R2_{name}.png"; bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(cam)
rep["views"] = {k: {"location": [round(c, 4) for c in v[0]], "target": [round(c, 4) for c in v[1]], "lens_mm": v[2]}
                for k, v in views.items()}
bpy.ops.wm.save_as_mainfile(filepath=OUT)
rep["saved"] = OUT.split("/")[-1]
json.dump(rep, open(f"{OD}/leaf557_petiole.json", "w"), indent=1)
print("LEAF557_R2", json.dumps(rep["after"]), rep["geometric_connection_check"])
