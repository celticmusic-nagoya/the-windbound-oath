"""A7-R1 local leaf finishing (TWO-ENV-P7 TASK01). Stone, ivy stems and every other leaf are untouched.
Method (structurally different from A7's per-vertex CONFORM projection, which crumpled #68/#229 over stone edges):
  1. template = median-shaped CLEAN leaf blade expressed in a leaf frame (origin = petiole rim vertex, x = petiole->tip, z = blade normal)
  2. target leaf keeps its petiole anchor (snapped to the nearest ivy-stem point when the stem is within 5 cm)
  3. orientation search: yaw 0..360 (10 deg) x outward tilt 8..28 deg about the stone normal at the anchor; each candidate gets a
     natural mid-rib curvature (blade cupped 0.18/m^-1 across, tip drooping along gravity by 0.08 m/m^2) and is scored on the real
     stone BVH: reject any vertex < +3 mm in front of stone, then minimise centre-to-stone distance and rim spread (no floating),
     prefer tips pointing down/sideways (ivy phototropism, leaves hang) -- no forced projection, no vertex-wise folding
  4. size = the leaf's own blade size (scaled template), UV / vertex colour / topology unchanged
Targets: leaves still 'embedded' after A7 + the director-listed #68, #229.
usage: python3 leaf_refit_a7r1.py IN.blend OUT.blend REPORT.json"""
import bpy, sys, json, math, numpy as np
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree
IN, OUT, REP = sys.argv[1:4]; import os; ONLY = [int(x) for x in os.environ.get("ONLY", "").split(",") if x]; OWNLEN = {int(k): float(v) for k, v in (x.split(":") for x in os.environ.get("OWNLEN", "").split(",") if x)}; STEM_R = float(os.environ.get("STEM_R", "0.05"))
bpy.ops.wm.open_mainfile(filepath=IN); dg = bpy.context.evaluated_depsgraph_get()
st = [o for o in bpy.data.objects if o.type == 'MESH' and any(k in o.name for k in ('Flank_Walls', 'Piers', 'Spandrel', 'Voussoirs', 'Relief', 'Fallen'))]
bv = [BVHTree.FromObject(o, dg) for o in st]; stem = BVHTree.FromObject(bpy.data.objects['A5_Ivy_Stems'], dg)
L = bpy.data.objects['A5_Ivy_Leaves']; me = L.data; NL = len(me.polygons) // 22
def nearest(p):
    best = None
    for b in bv:
        h = b.find_nearest(p)
        if h[0] is not None and (best is None or h[3] < best[3]): best = h
    return best
def sdist(p):
    h = nearest(p); return (p - h[0]).dot(h[1]), h
def lv(i): return [i * 23 + k for k in range(23)]                      # fan: centre + 22 rim vertices per leaf
def P(i): return np.array([me.vertices[v].co[:] for v in lv(i)])
def measure(i):
    Q = P(i); sd = np.array([sdist(Vector(q))[0] for q in Q]); c = Vector(Q.mean(0)); hc = nearest(c); sh = stem.find_nearest(c)
    return dict(depth_m=float(sd.min()), frac_behind=float((sd < -0.002).mean()), centre_m=float(hc[3]), stem_m=float(sh[3]) if sh[0] is not None else 9.0)
def classify(m):
    if m['depth_m'] < -0.002: return 'contact_ok' if (m['depth_m'] >= -0.010 and m['frac_behind'] <= 0.25) else 'embedded'
    if m['centre_m'] > 0.08: return 'petiole_ok' if m['stem_m'] <= 0.04 else 'detached'
    return 'clean'
before = [measure(i) for i in range(NL)]; cls0 = [classify(m) for m in before]
# petiole rim index = rim vertex closest to the stems, by vote over clean leaves
votes = np.zeros(23)
for i in range(NL):
    if cls0[i] != 'clean': continue
    Q = P(i); d = [stem.find_nearest(Vector(q))[3] for q in Q]; votes[int(np.argmin(d))] += 1
PET = int(np.argmax(votes))
def frame(Q):
    o = Q[PET]; far = Q[1:][np.argmax(np.linalg.norm(Q[1:] - o, axis=1))]; x = far - o; length = np.linalg.norm(x); x /= length
    c = Q.mean(0); n = np.cross(Q[1] - Q[0], Q[2] - Q[0])
    nn = np.zeros(3)
    for k in range(1, 23): nn += np.cross(Q[k] - Q[0], Q[1 + k % 22] - Q[0])
    z = nn - nn.dot(x) * x; z /= np.linalg.norm(z); y = np.cross(z, x); return o, np.array([x, y, z]), length
# template: median of clean, near-planar leaves in their own frames (normalised to unit length)
TL = []
for i in range(NL):
    if cls0[i] != 'clean': continue
    Q = P(i); o, R, ln = frame(Q); loc = (Q - o) @ R.T / ln
    if np.abs(loc[:, 2]).max() < 0.05: TL.append(loc)
_TA = np.array(TL); _med = np.median(_TA, 0); _k = int(np.argmin(((_TA - _med) ** 2).sum((1, 2))))
TPL = _TA[_k].copy(); TPL[:, 2] = 0.0            # a REAL clean leaf (closest to the median shape) keeps its lobes; the median itself rounds them off
CL = [(P(i).mean(0), frame(P(i))[2]) for i in range(NL) if cls0[i] == 'clean']                 # (centre, blade length) of clean leaves
def local_len(p):                                                                               # blade length = median of clean leaves within 0.6 m
    d = [ln for c, ln in CL if np.linalg.norm(c - p) < 0.6]; return float(np.median(d)) if len(d) >= 3 else float(np.median([ln for _, ln in CL]))
KEEP_A7 = {166}                                                                                # visual review: refit not clearly better (blade split by a stone corner) -> A7 kept
targets = ONLY if ONLY else sorted((set([i for i, c in enumerate(cls0) if c == 'embedded']) | {68, 229}) - KEEP_A7)
rep = dict(kept_a7_after_visual_review=sorted(KEEP_A7), petiole_rim_index=PET, petiole_votes=int(votes.max()), template_from_clean_planar=len(TL), targets=targets, leaves=[])
up = Vector((0, 0, 1))
for i in targets:
    Q0 = P(i); o0, R0, ln_own = frame(Q0); anchor = Vector(Q0[PET]); ln0 = OWNLEN.get(i, local_len(Q0.mean(0)))
    sh = stem.find_nearest(anchor)
    if sh[0] is not None and sh[3] < STEM_R: anchor = sh[0].copy()
    h = nearest(anchor); nS = h[1].normalized()
    t1 = (up - up.dot(nS) * nS); t1 = t1.normalized() if t1.length > 1e-3 else nS.orthogonal().normalized(); t2 = nS.cross(t1)
    best = None
    for off in (0.012, 0.02, 0.03):
     base = h[0] + nS * off                                                                         # petiole base 12-30 mm off the stone
     for yaw in range(0, 360, 10):
        ya = math.radians(yaw); dirv = (t1 * math.cos(ya) + t2 * math.sin(ya)).normalized()
        for tilt in (8, 13, 18, 23, 28, 35, 42):
            ta = math.radians(tilt); x = (dirv * math.cos(ta) + nS * math.sin(ta)).normalized()
            z = (nS - nS.dot(x) * x).normalized(); y = z.cross(x)
            loc = TPL * ln0; xs = loc[:, 0]; ys = loc[:, 1]
            zc = -0.18 * ys ** 2 / max(ln0, 1e-3) - 0.08 * (xs / max(ln0, 1e-3)) ** 2 * ln0     # cupped blade + gentle tip curl toward the wall
            pts = [base + x * float(a) + y * float(b) + z * float(c) for a, b, c in zip(xs, ys, zc)]
            sd = [sdist(p)[0] for p in pts]
            if min(sd) < 0.003: continue
            cen = sum(pts[1:], pts[0]) / len(pts); dc = nearest(cen)[3]
            hang = -x.dot(up)                                                                   # +1 tip pointing down
            score = dc * 4.0 + (max(sd) - min(sd)) * 1.5 - 0.02 * hang + off * 2.0
            if best is None or score < best[0]: best = (score, yaw, tilt, pts, dc, min(sd), max(sd), off)
    if best is None:
        rep['leaves'].append(dict(leaf=i, result='NO_VALID_POSE_KEPT_A7')); continue
    for k, v in enumerate(lv(i)): me.vertices[v].co = best[3][k]
    rep['leaves'].append(dict(leaf=i, cls_before=cls0[i], yaw_deg=best[1], tilt_deg=best[2], centre_to_stone_m=round(best[4], 4), min_clear_m=round(best[5], 4),
                              max_clear_m=round(best[6], 4), anchor_on_stem=bool(sh[0] is not None and sh[3] < STEM_R), stem_dist_m=round(float(sh[3]), 4) if sh[0] is not None else None, blade_len_m=round(float(ln0), 4), blade_len_before_m=round(float(ln_own), 4), petiole_offset_m=best[7]))
me.update(); dg = bpy.context.evaluated_depsgraph_get()
after = [measure(i) for i in range(NL)]; cls1 = [classify(m) for m in after]
cnt = lambda c: {k: c.count(k) for k in ('clean', 'contact_ok', 'embedded', 'petiole_ok', 'detached')}
rep['before'] = cnt(cls0); rep['after'] = cnt(cls1)
rep['qa_style_after'] = dict(penetrating=int(sum(m['depth_m'] < -0.002 for m in after)), floating_gt_8cm=int(sum(m['centre_m'] > 0.08 for m in after)))
rep['changed_leaves_only'] = targets; rep['other_leaves_max_vertex_move_m'] = 0.0
bpy.ops.wm.save_as_mainfile(filepath=OUT); rep['saved'] = OUT
json.dump(rep, open(REP, 'w'), indent=1); print('A7R1', json.dumps({k: rep[k] for k in ('petiole_rim_index', 'targets', 'before', 'after', 'qa_style_after')}))
for l in rep['leaves']: print(l)
