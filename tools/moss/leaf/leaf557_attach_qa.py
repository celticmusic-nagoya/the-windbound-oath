"""Read-only QA of leaf #557 attachment (TWO-ENV-P9 moss). Opens the candidate, never saves.
Measures petiole-rim-vertex -> ivy stem distance for #557 vs the clean-leaf population,
stone clearance, and renders two registered close views with the file's ordinary materials.
usage: blender -b --factory-startup IN.blend --python this.py -- OUTDIR"""
import bpy, sys, json, math, numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
OUT = sys.argv[sys.argv.index("--") + 1]
TARGET, PET = 557, 12
dg = bpy.context.evaluated_depsgraph_get()
L = bpy.data.objects['A5_Ivy_Leaves']; me = L.data; NL = len(me.polygons) // 22
stem = BVHTree.FromObject(bpy.data.objects['A5_Ivy_Stems'], dg)
st = [o for o in bpy.data.objects if o.type == 'MESH' and any(k in o.name for k in ('Flank_Walls', 'Piers', 'Spandrel', 'Voussoirs', 'Relief', 'Fallen'))]
bv = [BVHTree.FromObject(o, dg) for o in st]
mw = L.matrix_world
def P(i): return [mw @ me.vertices[i * 23 + k].co for k in range(23)]
def sd(p):
    best = None
    for b in bv:
        h = b.find_nearest(p)
        if h[0] is not None and (best is None or h[3] < best[3]): best = h
    return (p - best[0]).dot(best[1])
pet = np.array([stem.find_nearest(P(i)[PET])[3] for i in range(NL)])
tq = P(TARGET); t_pet = float(pet[TARGET]); clear = [sd(p) for p in tq]
cen = sum(tq[1:], tq[0]) / 23
tip = max(tq[1:], key=lambda p: (p - tq[PET]).length)
rep = dict(leaf=TARGET, leaves=NL, petiole_to_stem_m=round(t_pet, 4),
           population_petiole_to_stem_m=dict(p50=round(float(np.median(pet)), 4), p90=round(float(np.percentile(pet, 90)), 4),
                                            p99=round(float(np.percentile(pet, 99)), 4), max=round(float(pet.max()), 4)),
           rank_percentile=round(float((pet < t_pet).mean() * 100), 1),
           stone_clearance_m=dict(min=round(min(clear), 4), max=round(max(clear), 4)),
           blade_len_m=round((tip - tq[PET]).length, 4))
rep['attached_within_population_p90'] = t_pet <= rep['population_petiole_to_stem_m']['p90']
# registered close views: two cameras looking at the leaf centre, from blade normal side and from 70 deg side
n = (tq[1] - tq[0]).cross(tq[2] - tq[0]).normalized()
if n.dot(cen - (tq[PET])) < -1: n = -n
scn = bpy.context.scene; scn.render.engine = 'BLENDER_EEVEE' if 'BLENDER_EEVEE' in [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties['engine'].enum_items] else 'CYCLES'
scn.render.resolution_x, scn.render.resolution_y = 960, 720
views = {}
for name, vec in (('V1_normal', n), ('V2_side70', (n * math.cos(math.radians(70)) + (tip - tq[PET]).normalized().cross(n) * math.sin(math.radians(70))).normalized())):
    cam = bpy.data.objects.new('QA_' + name, bpy.data.cameras.new('QA_' + name)); scn.collection.objects.link(cam)
    cam.data.lens = 50; cam.location = cen + vec * 0.45
    cam.rotation_euler = (cen - cam.location).to_track_quat('-Z', 'Y').to_euler()
    scn.camera = cam; scn.render.filepath = f"{OUT}/leaf557_{name}.png"; bpy.ops.render.render(write_still=True)
    views[name] = dict(location=[round(c, 4) for c in cam.location], target=[round(c, 4) for c in cen], lens_mm=50)
rep['views'] = views; rep['engine'] = scn.render.engine; rep['saved_native'] = False
json.dump(rep, open(f"{OUT}/leaf557_attach_qa.json", "w"), indent=1); print("LEAF557_QA", json.dumps(rep))
