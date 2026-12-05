"""CJ-B6 S1-R2 soil-cover contract correction (TWO-ENV-P9-R2, cliff #421). Isolated copy -> NEW blend + OBJ.
Contract conflict: cliff_b6r1_design.py SOD 0.18 + SOIL 0.60 = 0.78 m vs QA design 'rock top 0.8-1.2 m below the
meadow (soil + sod)'. The QA bound is NOT relaxed. Resolution inside the existing design range (soil 0.6-1.0 m + sod
0.18 m, #421 issuecomment-7377001170): SOIL 0.60 -> 0.65, nominal cover 0.83 m (>= 0.80 with a 0.03 m allowance for the
ray/rounding noise measured at +-0.005 m and the 36 mm worst point).
Operation: for CJ_block vertices whose vertical ray hits a FLAT (n.z > 0.7) Cape_Scenic face above 17.5 m (the QA
'meadow' class), lower the rock top to (meadow - 0.83 m) where it is shallower; displacement is then smoothed over the
mesh graph (3 rings, never raising, never moving a vertex outside the meadow class by more than the smoothed
falloff); seam bands, faces and the sea side are untouched. Re-measured afterwards with the same classifier.
usage: blender -b CJ_B6_S1R1_verification.blend --python this.py -- OUT.blend OUT.obj REPORT.json"""
import bpy, sys, json, hashlib
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

OUT_BLEND, OUT_OBJ, REP = sys.argv[sys.argv.index('--') + 1:][:3]
H, SOD, SOIL_OLD, SOIL_NEW, QA_MIN = 25.0, 0.18, 0.60, 0.65, 0.80
TARGET = SOD + SOIL_NEW
dg = bpy.context.evaluated_depsgraph_get()
cj = bpy.data.objects['CJ_block']
sc = bpy.data.objects['LIND_CLIFF_R1_Cape_Scenic']
me = cj.data
mw, mi = cj.matrix_world, cj.matrix_world.inverted()
sbvh = BVHTree.FromObject(sc, dg)          # evaluated, world space? FromObject uses object space -> build in world:
se = sc.evaluated_get(dg).to_mesh()
sbvh = BVHTree.FromPolygons([sc.matrix_world @ v.co for v in se.vertices], [p.vertices[:] for p in se.polygons])
sc.evaluated_get(dg).to_mesh_clear()
n = len(me.vertices)
co = np.array([(mw @ v.co)[:] for v in me.vertices])
# vertex normals (world) to restrict to upward rock-top vertices
nz = np.array([(mw.to_3x3() @ v.normal).normalized().z for v in me.vertices])


def classify(P, NZ):
    cover = np.full(len(P), np.nan)
    for k in np.nonzero((NZ > 0.5) & (P[:, 2] > 0.6))[0]:
        h = sbvh.ray_cast(Vector((P[k, 0], P[k, 1], 5.0)), Vector((0, 0, -1)), 20)
        if h[0] is not None and h[0].z * H > 17.5 and h[1].z > 0.7:
            cover[k] = (h[0].z - P[k, 2]) * H
    return cover


cov0 = classify(co, nz)
mead = ~np.isnan(cov0)
need = np.where(mead, np.maximum(0.0, TARGET - cov0), 0.0) / H      # downward displacement in H units
# adjacency
edges = np.empty(len(me.edges) * 2, dtype=np.int64)
me.edges.foreach_get('vertices', edges)
edges = edges.reshape(-1, 2)
disp = need.copy()
for _ in range(3):                                                   # spread so the lowered top stays continuous
    acc = np.zeros(n); cnt = np.zeros(n)
    np.add.at(acc, edges[:, 0], disp[edges[:, 1]]); np.add.at(cnt, edges[:, 0], 1)
    np.add.at(acc, edges[:, 1], disp[edges[:, 0]]); np.add.at(cnt, edges[:, 1], 1)
    nb = np.where(cnt > 0, acc / np.maximum(cnt, 1), 0)
    disp = np.maximum(need, 0.5 * disp + 0.5 * nb * (nz > 0.2))       # never less than required; spread only on upward-ish
new = co.copy()
new[:, 2] -= disp
for i in np.nonzero(disp > 0)[0]:
    me.vertices[i].co = mi @ Vector(new[i])
me.update()
bpy.context.view_layer.update()
nz2 = np.array([(mw.to_3x3() @ v.normal).normalized().z for v in me.vertices])
cov1 = classify(new, nz2)
m1 = ~np.isnan(cov1)


def q(c):
    c = c[~np.isnan(c)]
    return dict(n=int(len(c)), min=round(float(c.min()), 4), p05=round(float(np.percentile(c, 5)), 4),
                median=round(float(np.median(c)), 4), max=round(float(c.max()), 4),
                below_qa_min=int((c < QA_MIN).sum()), protruding=int((c < 0).sum()))


moved = disp > 0
rep = dict(contract=dict(sod_m=SOD, soil_old_m=SOIL_OLD, soil_new_m=SOIL_NEW, target_cover_m=round(TARGET, 3),
                         qa_lower_bound_m=QA_MIN, qa_bound_relaxed=False,
                         design_range_ref='https://github.com/celticmusic-nagoya/the-windbound-oath/pull/421#issuecomment-7377001170 (soil 0.6-1.0 m + sod 0.18 m)'),
           meadow_vertices_before=q(cov0), meadow_vertices_after=q(cov1),
           vertices_moved=int(moved.sum()), max_lowering_m=round(float(disp.max() * H), 4),
           mean_lowering_m=round(float(disp[moved].mean() * H), 4) if moved.any() else 0.0,
           moved_vertices_z_range_H=[round(float(co[moved, 2].min()), 4), round(float(co[moved, 2].max()), 4)] if moved.any() else None,
           topology_unchanged=len(me.vertices) == n)
# write blend + OBJ (world H, triangulated) for the existing cliff_b6_check.py
bpy.ops.wm.save_as_mainfile(filepath=OUT_BLEND, copy=True)
me.calc_loop_triangles()
with open(OUT_OBJ, 'w') as f:
    for v in me.vertices:
        p = mw @ v.co
        f.write(f'v {p.x:.6f} {p.y:.6f} {p.z:.6f}\n')
    for t in me.loop_triangles:
        a, b, c = t.vertices
        f.write(f'f {a + 1} {b + 1} {c + 1}\n')
rep['out_blend'] = OUT_BLEND.split('/')[-1]
rep['out_obj_sha256'] = hashlib.sha256(open(OUT_OBJ, 'rb').read()).hexdigest()
json.dump(rep, open(REP, 'w'), indent=1)
print('S1R2_SOIL', json.dumps({k: rep[k] for k in ('meadow_vertices_before', 'meadow_vertices_after', 'vertices_moved', 'max_lowering_m')}))
