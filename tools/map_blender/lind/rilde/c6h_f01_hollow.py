"""C6h F01 aftermath: burnt-out hollow shell (TWO-ENV-P9-R2, village #364). Isolated copy: opens C6g, writes a NEW file.
ChatGPT P9 QA: rafters improved but the aftermath twin still reads as a closed solid top. Cause (measured in C6g):
the twin's body is already a 0.59-0.63 m masonry ring, but a single lid face at the wall head (z 1.36) spans the whole
footprint, and a floating ridge slab (z 2.61-2.73) spans the full length between the gables.
Edits ONLY the aftermath twin mesh and adds new aftermath-only members:
 - remove the full-footprint lid and the floating ridge slab; close the wall heads with ring faces
 - broken wall crown: wall-head vertices lowered by a seeded profile, except under the C6g rafter stubs (kept seated)
 - inner wall faces sooted; interior floor ash layer; fallen slate/stone debris inside, door corridor kept clear
 - gable ends keep a charred, stepped broken top (no lid)
Outer outline at every height <= 1.36 and the plinth are unchanged -> collision footprint identical to C6g.
usage: blender -b C6g.blend --python c6h_f01_hollow.py -- OUT.blend REPORT.json"""
import bpy, bmesh, sys, json, math, random, hashlib
import numpy as np
from mathutils import Vector

OUT, REP = sys.argv[sys.argv.index('--') + 1:][:2]
random.seed(20261205 + 8)
A = bpy.data.objects['C6c F01 | cottage (stepped plinth) | aftermath']
P = bpy.data.objects['C6c F01 | cottage (stepped plinth)']
M = A.matrix_world
assert M == M.Identity(4), 'twin expected in world space'
soot = bpy.data.materials['C5 sooted rubble (aftermath)']
char = bpy.data.materials['C5 charred timber']
stone = bpy.data.materials['S7R reuse MAT_STONE_QUOIN_DRESSED_A']
slate = bpy.data.materials['MAT_SLATE_RIDGE_A.002']


def digest(o):
    h = hashlib.sha256()
    if o.type == 'MESH':
        h.update(np.array([(o.matrix_world @ v.co)[:] for v in o.data.vertices], dtype=np.float64).round(6).tobytes())
    h.update(np.array(o.matrix_world, dtype=np.float64).round(6).tobytes())
    return h.hexdigest()


others_before = {o.name: digest(o) for o in bpy.data.objects if o != A}
peace_before = digest(P)
Pv = np.array([v.co[:] for v in A.data.vertices])
top = Pv[Pv[:, 2] > -0.2]
cx, cy = top[:, 0].mean(), top[:, 1].mean()
ev, evec = np.linalg.eigh(np.cov((top[:, :2] - [cx, cy]).T))
ax, bx = evec[:, 1], evec[:, 0]


def st(p):
    q = np.array([p[0] - cx, p[1] - cy])
    return float(q @ ax), float(q @ bx)


def W(s, t, z):
    return Vector((cx + ax[0] * s + bx[0] * t, cy + ax[1] * s + bx[1] * t, z))


FLOOR = -0.81
CAP = max((p for p in A.data.polygons if p.normal.z > 0.9), key=lambda p: p.area).center.z  # measured wall head (1.3631)
OUT_S, OUT_T = (-2.16, 2.64), (-1.68, 2.91)       # measured outer ring
IN_S, IN_T = (-1.57, 2.05), (-1.05, 2.28)          # measured inner ring
CHIM_S, CHIM_T = (-1.88, -1.05), (-0.11, 0.83)


def outline_at(z):
    """Outer horizontal extent of the twin at height z (collision proxy)."""
    pts = [st(v) for v in Pv if abs(v[2] - z) < 0.02]
    s_, t_ = [p[0] for p in pts], [p[1] for p in pts]
    return [round(min(s_), 4), round(max(s_), 4), round(min(t_), 4), round(max(t_), 4)]


outline_before = {z: outline_at(z) for z in (FLOOR, 0.62)}
bm = bmesh.new()
bm.from_mesh(A.data)
bm.faces.ensure_lookup_table()
removed = {"lid": 0, "ridge_slab": 0}
kill = []
for f in bm.faces:
    c = f.calc_center_median()
    zs = [v.co.z for v in f.verts]
    s0, t0 = st(c)
    if abs(min(zs) - CAP) < 1e-3 and abs(max(zs) - CAP) < 1e-3 and f.calc_area() > 10:
        kill.append(f); removed["lid"] += 1
    elif min(zs) > 2.55 and max(zs) < 2.8 and not (CHIM_S[0] - .05 < s0 < CHIM_S[1] + .05):
        kill.append(f); removed["ridge_slab"] += 1
assert removed["lid"] == 1 and removed["ridge_slab"] >= 4, removed
bmesh.ops.delete(bm, geom=kill, context='FACES')
# loose verts of the slab
bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
# ---- wall-head ring: fill the open boundary at CAP (outer + inner wall top edges; inner loop becomes the hole)
cap_edges = [e for e in bm.edges if e.is_boundary and all(abs(v.co.z - CAP) < 1e-3 for v in e.verts)]
print('CAP_EDGES', len(cap_edges), round(CAP, 4))
filled = bmesh.ops.triangle_fill(bm, use_beauty=True, use_dissolve=False, edges=cap_edges)
ring = [f for f in filled["geom"] if isinstance(f, bmesh.types.BMFace)]
# triangle_fill may also cover the hole: drop faces whose centre lies inside the inner rectangle
inner = [f for f in ring if IN_S[0] + .01 < st(f.calc_center_median())[0] < IN_S[1] - .01
         and IN_T[0] + .01 < st(f.calc_center_median())[1] < IN_T[1] - .01]
bmesh.ops.delete(bm, geom=inner, context='FACES')
for f in ring:
    if f.is_valid:
        f.material_index = A.data.materials.find(soot.name)
# gable tops opened by removing the ridge slab: close each open loop above the wall head
bmesh.ops.holes_fill(bm, edges=[e for e in bm.edges if e.is_boundary and min(v.co.z for v in e.verts) > CAP + 0.01], sides=0)
# (no global remove_doubles: the twin contains intentionally coincident box parts)
# ---- broken crown: lower wall-head vertices along the long walls, keep the back-wall rafter seats (C6g stubs)
door = [p for p in P.data.polygons if P.data.materials[p.material_index].name.startswith('MAT_TIMBER')]
dc = sum((P.matrix_world @ p.center for p in door), Vector()) / len(door)
door_s, door_t = st(dc)
back_t = OUT_T[1] if door_t < 0 else OUT_T[0]
stubs = [st(o.matrix_world.translation) for o in bpy.data.objects if o.name.startswith('F01 aftermath | rafter stub')]
bmesh.ops.subdivide_edges(bm, edges=[e for e in bm.edges if all(abs(v.co.z - CAP) < 1e-3 for v in e.verts)
                                     and (e.verts[0].co - e.verts[1].co).length > 0.45],
                          cuts=6, use_grid_fill=False)
lowered = 0
phase = random.uniform(0, 6.28)
for v in bm.verts:
    if abs(v.co.z - CAP) > 1e-3:
        continue
    s0, t0 = st(v.co)
    if any(abs(s0 - ss) < 0.55 and abs(t0 - back_t) < 0.8 for ss, _ in stubs):
        continue                                     # rafter stubs stay seated on the intact wall head
    if abs(t0 - back_t) < 0.7 and min(abs(s0 - OUT_S[0]), abs(s0 - OUT_S[1])) > 0.7:
        drop = 0.08 * (1 + math.sin(3.1 * s0 + phase))  # back wall: mild spalling only
    else:
        u = s0 + t0
        drop = 0.18 + 0.22 * (0.5 + 0.5 * math.sin(2.3 * u + phase)) + 0.12 * random.random()
        if door_s - 0.9 < s0 < door_s + 1.6 and abs(t0 - door_t) < 0.8:
            drop += 0.25                             # fire-gutted lintel zone above the burnt door
    v.co.z = CAP - min(drop, 0.62)                   # never below the sooted course base (0.62 m)
    lowered += 1
bm.normal_update()
bm.to_mesh(A.data)
bm.free()
# ---- sooted inner wall faces
for p in A.data.polygons:
    c = p.center
    s0, t0 = st(c)
    inside = IN_S[0] - .01 <= s0 <= IN_S[1] + .01 and IN_T[0] - .01 <= t0 <= IN_T[1] + .01
    if inside and abs(p.normal.z) < 0.3 and FLOOR - .01 < c.z < CAP + .01:
        p.material_index = A.data.materials.find(soot.name)
A.data.update()


def add(name, verts, faces, mat):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    me.materials.append(mat)
    me.update()
    o = bpy.data.objects.new(name, me)
    for c in A.users_collection:
        c.objects.link(o)
    o.parent = A
    o.matrix_parent_inverse = A.matrix_world.inverted()
    o.hide_render, o.hide_viewport = A.hide_render, A.hide_viewport
    return o


made = []
# ash floor: gently undulating layer 2-7 cm above the floor, inset 2 cm from the inner faces
n_s, n_t = 14, 12
vs, fs = [], []
for i in range(n_s + 1):
    for j in range(n_t + 1):
        s0 = IN_S[0] + 0.02 + (IN_S[1] - IN_S[0] - .04) * i / n_s
        t0 = IN_T[0] + 0.02 + (IN_T[1] - IN_T[0] - .04) * j / n_t
        z = FLOOR + 0.02 + 0.05 * random.random() * (0.3 if abs(s0 - door_s) < 0.6 and t0 < IN_T[0] + 1.0 else 1)
        vs.append(W(s0, t0, z))
for i in range(n_s):
    for j in range(n_t):
        a = i * (n_t + 1) + j
        fs.append([a, a + n_t + 1, a + n_t + 2, a + 1])
made.append(add('F01 aftermath | ash floor', vs, fs, soot))


def block(name, s0, t0, L, Wd, Ht, yaw, tilt, mat):
    hx, hy, hz = L / 2, Wd / 2, Ht / 2
    loc = [Vector((x, y, z)) for x in (-hx, hx) for y in (-hy, hy) for z in (-hz, hz)]
    cy_, sy_ = math.cos(yaw), math.sin(yaw)
    ct, s_t = math.cos(tilt), math.sin(tilt)
    out = []
    for p in loc:
        p = Vector((p.x, p.y * ct - p.z * s_t, p.y * s_t + p.z * ct))
        p = Vector((p.x * cy_ - p.y * sy_, p.x * sy_ + p.y * cy_, p.z))
        out.append(p)
    zmin = min(p.z for p in out)
    base = W(s0, t0, FLOOR + 0.04 - zmin)
    faces = [[0, 1, 3, 2], [4, 6, 7, 5], [0, 2, 6, 4], [1, 5, 7, 3], [0, 4, 5, 1], [2, 3, 7, 6]]
    return add(name, [base + p for p in out], faces, mat)


placed, rejected = 0, 0
for k in range(40):
    if placed >= 18:
        break
    s0 = random.uniform(IN_S[0] + 0.35, IN_S[1] - 0.35)
    t0 = random.uniform(IN_T[0] + 0.35, IN_T[1] - 0.35)
    if abs(s0 - door_s) < 0.75 and t0 < IN_T[0] + 1.3:     # keep the burnt doorway sightline/corridor clear
        rejected += 1; continue
    if CHIM_S[0] - 0.2 < s0 < CHIM_S[1] + 0.2 and CHIM_T[0] - 0.2 < t0 < CHIM_T[1] + 0.2:
        rejected += 1; continue
    if k % 3 == 0:
        o = block(f'F01 aftermath | fallen slate {placed}', s0, t0, random.uniform(.35, .6), random.uniform(.22, .35),
                  0.025, random.uniform(0, 6.28), random.uniform(-.35, .35), slate)
    else:
        sz = random.uniform(.18, .34)
        o = block(f'F01 aftermath | wall stone {placed}', s0, t0, sz * 1.4, sz, sz * .8, random.uniform(0, 6.28),
                  random.uniform(-.2, .2), stone)
    made.append(o); placed += 1
bpy.context.view_layer.update()
# ---- checks
Pv2 = np.array([v.co[:] for v in A.data.vertices])
Pv = Pv2
outline_after = {z: outline_at(z) for z in (FLOOR, 0.62)}
cap_pts = [st(v) for v in Pv2 if v[2] > 0.62 + 1e-3 and v[2] < CAP + 1e-3]
inside_after = all(OUT_S[0] - 1e-3 <= s <= OUT_S[1] + 1e-3 and OUT_T[0] - 1e-3 <= t <= OUT_T[1] + 1e-3 for s, t in cap_pts)
lid_left = [p for p in A.data.polygons if p.normal.z > 0.9 and p.area > 10]
bm = bmesh.new(); bm.from_mesh(A.data)
nonman = sum(1 for e in bm.edges if not e.is_manifold); bm.free()
# hollow probe: vertical rays from above into the interior must hit floor-level geometry, not a lid
from mathutils.bvhtree import BVHTree
bvh = BVHTree.FromObject(A, bpy.context.evaluated_depsgraph_get())
hits = []
for i in range(5):
    for j in range(5):
        s0 = IN_S[0] + (IN_S[1] - IN_S[0]) * (i + .5) / 5
        t0 = IN_T[0] + (IN_T[1] - IN_T[0]) * (j + .5) / 5
        if CHIM_S[0] - .05 < s0 < CHIM_S[1] + .05 and CHIM_T[0] - .05 < t0 < CHIM_T[1] + .05:
            continue
        loc, *_ = bvh.ray_cast(W(s0, t0, 5.0), Vector((0, 0, -1)))
        hits.append(round(loc.z, 3) if loc else None)
others_after = {o.name: digest(o) for o in bpy.data.objects if o.name in others_before}
changed = [n for n in others_before if others_after.get(n) != others_before[n]]
rep = dict(ring_faces=len([f for f in ring if f.is_valid]) if False else None, source='Rilde_C6g.blend', twin=A.name, removed=removed, wall_head_vertices_lowered=lowered,
           crown_min_z=round(float(Pv2[(Pv2[:, 2] > 0.62) & (Pv2[:, 2] < 1.37)][:, 2].min()), 3),
           added=[o.name for o in made], debris_placed=placed, debris_rejected_clearance=rejected,
           door_frame_st=[round(door_s, 3), round(door_t, 3)],
           outline_before={str(k): v for k, v in outline_before.items()},
           outline_after={str(k): v for k, v in outline_after.items()},
           wall_head_within_outer_outline=inside_after, lid_faces_remaining=len(lid_left),
           twin_nonmanifold_edges=nonman, interior_vertical_probe_hit_z=hits,
           interior_probe_floor_hits=sum(1 for h in hits if h is not None and h < FLOOR + 0.1),
           peaceful_twin_unchanged=digest(P) == peace_before, other_objects_changed=changed,
           hidden_like_twin=all(o.hide_render == A.hide_render for o in made))
assert rep['peaceful_twin_unchanged'] and not changed and not lid_left and inside_after
assert outline_after[str(FLOOR) if False else FLOOR] == outline_before[FLOOR]
bpy.ops.wm.save_as_mainfile(filepath=OUT)
rep['saved'] = OUT
open(REP, 'w').write(json.dumps(rep, indent=1))
print('C6H_DONE', json.dumps({k: rep[k] for k in ('removed', 'lid_faces_remaining', 'interior_probe_floor_hits',
                                                    'twin_nonmanifold_edges', 'debris_placed')}))
