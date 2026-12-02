"""TWO LIND-CLIFF  CR2 headland module (independent candidate, not A-R1 / not adopted).

Deterministic Blender 5.3.0 generator for a precision headland cliff module that
targets the independent G2 FAIL items on #421 (issuecomment-7350580911):
  * regular vertical bands / grid-like rock face  -> irregular buttresses, dipping
    strata with hard/soft ledges and undercuts, leaning joints, base notch, rounded crest
  * round repeated sea stacks                     -> layered angular stacks sharing the
    cliff bedding, fracture notches, tilt, reef blocks, talus
  * thin surf                                      -> foam ribbons from the measured waterline
  * saw-tooth far ridges                           -> domain-warped ridge silhouettes with
    aerial-perspective layers (render-only, light)
Provisional local coordinates: sea level z=0, crest ~H 19-26 m (A-R1 provisional H=25 m).
Native and game-LOD outputs are separated.  Usage:
  python3 build_cliff_module.py OUTDIR [--no-render] [--samples N] [--res W H]
"""
import sys, os, math, json, hashlib, random, argparse
import numpy as np
import bpy, bmesh
from mathutils import Vector, Matrix, noise
from scipy.spatial import cKDTree

SEED = 20261203
ap = argparse.ArgumentParser()
ap.add_argument("out")
ap.add_argument("--no-render", action="store_true")
ap.add_argument("--samples", type=int, default=24)
ap.add_argument("--res", type=int, nargs=2, default=[768, 432])
ap.add_argument("--only", default="")
A = ap.parse_args(sys.argv[1:] if "--" not in sys.argv else sys.argv[sys.argv.index("--") + 1:])
OUT = os.path.abspath(A.out)
os.makedirs(OUT, exist_ok=True)
rng = np.random.default_rng(SEED)
random.seed(SEED)

def fbm(p, oct=4, lac=2.0, gain=0.5):
    a, f, s = 1.0, 1.0, 0.0
    for _ in range(oct):
        s += a * noise.noise(Vector((p[0] * f, p[1] * f, p[2] * f)))
        a *= gain; f *= lac
    return s

def smooth(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3 - 2 * t)

# ---------------------------------------------------------------- scene reset
bpy.ops.wm.read_factory_settings(use_empty=True)
scn = bpy.context.scene
scn.unit_settings.system = 'METRIC'
def link(obj, coll=None):
    (coll or scn.collection).objects.link(obj)
    return obj
def new_coll(name):
    c = bpy.data.collections.new(name); scn.collection.children.link(c); return c
C_NATIVE = new_coll("CR2_native_hero")
C_SCENIC = new_coll("CR2_render_only_scenic")
C_PROXY = new_coll("CR2_context_proxy_NOT_A-R1")

def mesh_obj(name, verts, faces, coll, smooth_shade=True):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], [tuple(f) for f in faces])
    me.validate(clean_customdata=False); me.update()
    if smooth_shade:
        me.shade_smooth()
    ob = bpy.data.objects.new(name, me)
    return link(ob, coll)

# ---------------------------------------------------------------- strata (shared bedding)
# stratum coordinate q = z - DIP*x  (apparent dip ~6.8 deg rising toward west/land)
DIP = 0.12
th = rng.uniform(0.7, 3.2, 60)
bounds = np.concatenate([[-12.0], -12.0 + np.cumsum(th)])
hard = rng.uniform(-1.0, 1.0, 60)
hard = np.where(np.abs(hard) < 0.25, np.sign(hard) * 0.25, hard)
def strata_offset(q):
    q = np.asarray(q, float)
    i = np.clip(np.searchsorted(bounds, q) - 1, 0, len(th) - 1)
    f = (q - bounds[i]) / th[i]
    h = hard[i]
    base = 0.95 * h
    hp = np.maximum(h, 0)
    base = base - 0.5 * hp * (1 - smooth(0.0, 0.12, f))          # undercut below hard bed
    base = base - 0.2 * hp * smooth(0.93, 1.0, f)               # rounded shelf edge
    return base, i, f

# ---------------------------------------------------------------- crest outline
ctrl = np.array([(-62, -9), (-38, -12.5), (-14, -10), (8, -14.5), (28, -11.5), (46, -7),
                 (57, 1.5), (60, 11), (53, 19.5), (36, 24), (12, 26.5), (-18, 24.5), (-40, 23)], float)
def catmull(P, n_per=60):
    pts = []
    P = np.vstack([P[0] * 2 - P[1], P, P[-1] * 2 - P[-2]])
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
        for t in np.linspace(0, 1, n_per, endpoint=False):
            t2, t3 = t * t, t * t * t
            pts.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 + (-p0 + 3 * p1 - 3 * p2 + p3) * t3))
    pts.append(P[-2])
    return np.array(pts)
dense = catmull(ctrl, 200)
seg = np.linalg.norm(np.diff(dense, axis=0), axis=1)
cum = np.concatenate([[0], np.cumsum(seg)])
L = cum[-1]
DS = 0.28
S = np.arange(0, L, DS)
OX = np.interp(S, cum, dense[:, 0]); OY = np.interp(S, cum, dense[:, 1])
tx = np.gradient(OX); ty = np.gradient(OY); tn = np.hypot(tx, ty); tx /= tn; ty /= tn
NX, NY = ty, -tx  # outward (right-hand) normal; loop is counter-clockwise
# crest height t(s)
xn = (OX + 62) / 122.0
T = 26.0 - 6.5 * smooth(0.55, 0.98, xn) + np.array([2.6 * fbm((s / 30.0, 3.3, 0.0), 3) for s in S])
T = T - 4.5 * (1 - smooth(0, 14, S)) - 3.0 * (1 - smooth(0, 14, L - S))

# ---------------------------------------------------------------- buttresses & joints
butt = []
s = rng.uniform(0, 4)
while s < L:
    w = rng.gamma(3.0, 1.9) + 2.5
    butt.append(dict(c=s, w=w, a=rng.uniform(1.8, 6.5), zlo=rng.uniform(-3, 7),
                     zhi=rng.uniform(0.55, 1.0), lean=math.tan(math.radians(rng.uniform(-12, 12))), sharp=rng.uniform(0.35, 0.8)))
    s += w * rng.uniform(1.0, 1.9) + rng.gamma(2.0, 1.5)
joints = []
s = rng.uniform(0, 2)
while s < L:
    z0 = rng.uniform(-3, 12); z1 = z0 + rng.uniform(4, 26)
    big = rng.random() < 0.3
    joints.append(dict(c=s, w=rng.uniform(1.0, 2.6) if big else rng.uniform(0.3, 0.8), d=rng.uniform(1.8, 4.0) if big else rng.uniform(0.3, 1.0), z0=z0, z1=z1,
                       lean=math.tan(math.radians(rng.uniform(-9, 9)))))
    s += rng.gamma(1.6, 3.2) + 1.5
# put extra joints at buttress shoulders (fracture-controlled buttress edges)
for b in butt:
    if rng.random() < 0.55:
        side = rng.choice([-1, 1])
        joints.append(dict(c=b["c"] + side * b["w"] * 0.95, w=rng.uniform(0.6, 1.6), d=rng.uniform(1.2, 3.0),
                           z0=b["zlo"], z1=b["zlo"] + rng.uniform(8, 30), lean=b["lean"]))

ZB = -3.0
NV = 160
vv = np.linspace(0, 1, NV)
SS, VV = np.meshgrid(S, vv, indexing="ij")         # (ns, nv)
ZZ = ZB + VV * (T[:, None] - ZB)
D = np.zeros_like(ZZ)
# low-frequency regional bulging (breaks straight extrusion)
for i, s_ in enumerate(S):
    for j in range(0, NV, 6):
        D[i, j] = 7.0 * fbm((s_ / 34.0, ZZ[i, j] / 60.0, 7.1), 2) + 2.2 * fbm((s_ / 11.0, ZZ[i, j] / 14.0, 3.3), 2)
# interpolate the subsampled regional field along v
for i in range(len(S)):
    idx = np.arange(0, NV, 6)
    D[i] = np.interp(np.arange(NV), idx, D[i, idx])
D -= 3.0  # recess baseline between buttresses
ztop_ = T[:, None]
for b in butt:
    c = b["c"] + b["lean"] * ZZ
    u = np.abs(SS - c) / b["w"]
    prof = 1 - smooth(b["sharp"], 1.0, u)
    vmask = smooth(b["zlo"] - 3.5, b["zlo"] + 2.0, ZZ) * (1 - 0.6 * smooth(b["zhi"] * ztop_, ztop_ + 0.1, ZZ))
    D += b["a"] * prof * vmask
QQ = ZZ - DIP * OX[:, None] + 0.7 * np.array([[fbm((s_ / 30.0, 0.5, 1.7), 2)] for s_ in S])
so, si, sf = strata_offset(QQ)
D += so
for jt in joints:
    c = jt["c"] + jt["lean"] * ZZ
    zm = smooth(jt["z0"] - 1.0, jt["z0"] + 0.5, ZZ) * (1 - smooth(jt["z1"] - 0.5, jt["z1"] + 1.0, ZZ))
    D -= jt["d"] * np.maximum(0, 1 - np.abs(SS - c) / jt["w"]) * zm
# base wave-cut notch, crest rounding
notch_var = np.array([0.6 + 0.4 * fbm((s_ / 9.0, 2.2, 0.3), 2) for s_ in S])[:, None]
D -= 1.7 * (1 - smooth(0.3, 3.4, ZZ)) * notch_var
ztop = T[:, None]
D -= 4.5 * smooth(ztop - 5.0, ztop, ZZ) ** 2
# small-scale breakup (3D value noise), anisotropic: stretched along bedding
P = np.stack([OX[:, None] + NX[:, None] * D, OY[:, None] + NY[:, None] * D, ZZ], -1)
small = np.zeros_like(D)
for i in range(P.shape[0]):
    for j in range(P.shape[1]):
        x, y, z = P[i, j]
        small[i, j] = 0.55 * fbm((x / 3.2, y / 3.2, (z - DIP * x) / 1.1), 3) + 0.15 * fbm((x / 0.9, y / 0.9, z / 0.9), 2)
D += small
# vertical component jitter so bedding shelves are not perfectly level
ZZj = ZZ + 0.07 * np.array([[fbm((s_ / 6.0, z_ / 4.0, 9.9), 2) for z_ in row] for s_, row in zip(S, ZZ)])
ZZj[:, 0] = ZB
FX = OX[:, None] + NX[:, None] * D
FY = OY[:, None] + NY[:, None] * D
ns, nv = FX.shape
verts = np.stack([FX, FY, ZZj], -1).reshape(-1, 3)
faces = []
for i in range(ns - 1):
    for j in range(nv - 1):
        a = i * nv + j; b = (i + 1) * nv + j
        faces.append((a, b, b + 1, a + 1))
cliff = mesh_obj("CR2_Cliff_Face", verts, faces, C_NATIVE)
_cw = smooth(T[:, None] - 5.5, T[:, None] - 0.5, ZZ).reshape(-1)
_at = cliff.data.attributes.new("crest_w", 'FLOAT', 'POINT'); _at.data.foreach_set("value", _cw.astype(np.float32))
crest_ring = np.stack([FX[:, -1], FY[:, -1], ZZj[:, -1]], -1)
# waterline curve (row closest to z=0) for surf
jw = np.argmin(np.abs(ZZ - 0.0), axis=1)
water_line = np.stack([FX[np.arange(ns), jw], FY[np.arange(ns), jw]], -1)

# ---------------------------------------------------------------- turf cap with overhanging lip
closure = np.array([(-40, 23), (-120, 26), (-120, -12), (-62, -9)], float)
poly = np.vstack([np.stack([OX, OY], -1), closure])
def inside(px, py, poly):
    n = len(poly); res = np.zeros(px.shape, bool)
    xj, yj = poly[-1]
    for k in range(n):
        xi, yi = poly[k]
        cond = ((yi > py) != (yj > py)) & (px < (xj - xi) * (py - yi) / (yj - yi + 1e-12) + xi)
        res ^= cond; xj, yj = xi, yi
    return res
crest_tree = cKDTree(crest_ring[:, :2])
gx = np.arange(-120, 63, 0.5); gy = np.arange(-17, 31, 0.5)
GX, GY = np.meshgrid(gx, gy, indexing="ij")
inn = inside(GX, GY, poly)
dist, near = crest_tree.query(np.stack([GX.ravel(), GY.ravel()], -1))
dist = dist.reshape(GX.shape); near = near.reshape(GX.shape)
LIP = 0.4
keep = inn | ((dist < LIP) & (GX > -60))
Hc = crest_ring[near, 2]
Hgrid = np.where(inn, Hc + np.minimum(dist, 6) * 0.06, Hc - 1.6 * (dist / LIP) ** 1.2)
for i in range(GX.shape[0]):
    for j in range(GX.shape[1]):
        if keep[i, j]:
            Hgrid[i, j] += 0.7 * fbm((GX[i, j] / 18.0, GY[i, j] / 18.0, 4.4), 3) * smooth(0, 5, dist[i, j])
# inland: gently descend to west
Hgrid -= 0.04 * np.maximum(0, -60 - GX)
vid = -np.ones(GX.shape, int); vl = []
for i in range(GX.shape[0]):
    for j in range(GX.shape[1]):
        if keep[i, j]:
            vid[i, j] = len(vl); vl.append((GX[i, j], GY[i, j], Hgrid[i, j]))
fl = []
for i in range(GX.shape[0] - 1):
    for j in range(GX.shape[1] - 1):
        q = (vid[i, j], vid[i + 1, j], vid[i + 1, j + 1], vid[i, j + 1])
        if min(q) >= 0:
            fl.append(q)
cap = mesh_obj("CR2_Turf_Cap", vl, fl, C_NATIVE)

# ---------------------------------------------------------------- sea stacks, reef, talus (shared bedding)
def stack_mesh(name, cx, cy, R, top, nth=15, tilt=(0, 0), coll=C_NATIVE, seed=0):
    r = np.random.default_rng(seed)
    th_ = np.linspace(0, 2 * math.pi, nth, endpoint=False) + r.uniform(0, 0.4)
    base_shape = 1 + 0.28 * r.standard_normal(nth)
    base_shape = np.clip(base_shape, 0.6, 1.5)
    notches = [(r.uniform(0, 2 * math.pi), r.uniform(0.35, 0.6)) for _ in range(r.integers(1, 3))]
    zs = [ZB]
    q0 = ZB - DIP * cx
    for k in range(len(bounds)):
        zb_ = bounds[k] + DIP * cx
        if ZB < zb_ < top - 0.4:
            zs.append(zb_)
    zs.append(top)
    rings = []
    for k, z in enumerate(zs):
        q = z - DIP * cx
        o, i_, _ = strata_offset(q)
        taper = 1 - 0.45 * smooth(ZB, top, z) ** 1.6
        for dz, extra in ((0.0, 0.0), (0.12, 0.0)) if 0 < k < len(zs) - 1 else ((0.0, 0.0),):
            zz = z + dz
            hk = hard[min(len(hard) - 1, max(0, np.searchsorted(bounds, zz - DIP * cx) - 1))]
            rad = R * taper * base_shape * (1 + 0.16 * hk)
            for (na, nw) in notches:
                dth = np.angle(np.exp(1j * (th_ - na)))
                rad = rad * (1 - nw * np.maximum(0, 1 - np.abs(dth) / 0.45))
            rad = rad * (1 - 0.35 * (1 - smooth(0.2, 2.8, zz)))  # wave notch
            ring = []
            for t_, rr in zip(th_, rad):
                jit = 0.12 * R * noise.noise(Vector((math.cos(t_) * 3 + seed, math.sin(t_) * 3, zz / 1.3)))
                ring.append((cx + (rr + jit) * math.cos(t_), cy + (rr + jit) * math.sin(t_), zz))
            rings.append(ring)
    V = [p for ring in rings for p in ring]
    F = []
    for k in range(len(rings) - 1):
        for t in range(nth):
            a = k * nth + t; b = k * nth + (t + 1) % nth
            F.append((a, b, b + nth, a + nth))
    # jagged summit
    top_ring = len(rings) - 1
    peak = len(V); V.append((cx + r.uniform(-0.3, 0.3) * R, cy + r.uniform(-0.3, 0.3) * R, top + r.uniform(0.3, 1.2) * R * 0.5))
    for t in range(nth):
        F.append((top_ring * nth + t, top_ring * nth + (t + 1) % nth, peak))
    bottom = len(V); V.append((cx, cy, ZB - 0.2))
    for t in range(nth):
        F.append(((t + 1) % nth, t, bottom))
    ob = mesh_obj(name, V, F, coll, smooth_shade=False)
    ob.data.polygons.foreach_set("use_smooth", [False] * len(ob.data.polygons))
    if tilt != (0, 0):
        piv = Vector((cx, cy, 0))
        M = Matrix.Translation(piv) @ Matrix.Rotation(math.radians(tilt[0]), 4, 'X') @ Matrix.Rotation(math.radians(tilt[1]), 4, 'Y') @ Matrix.Translation(-piv)
        ob.data.transform(M)
    # subdivide once for breakup then displace with bedding-aware noise
    bm = bmesh.new(); bm.from_mesh(ob.data)
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=2, use_grid_fill=True)
    for v in bm.verts:
        p = v.co
        n_ = 0.10 * R * fbm((p.x / 1.4, p.y / 1.4, (p.z - DIP * p.x) / 0.6), 3)
        d = Vector((p.x - cx, p.y - cy, 0.0))
        if d.length > 1e-3:
            v.co += d.normalized() * n_
    bm.to_mesh(ob.data); bm.free()
    return ob
stack_defs = [  # (x, y, R, top, tilt)
    (68, -6, 5.0, 17.5, (3, -6)), (76, 7, 3.4, 12.0, (-5, 4)), (66, 27, 4.0, 14.5, (2, 8)),
    (83, -15, 2.6, 7.5, (6, 2)), (88, 2, 1.9, 4.6, (-8, -3)), (60, -17, 3.1, 10.0, (0, -4)),
    (80, 22, 1.6, 3.4, (5, 5)),
]
stacks = []
for k, (x, y, R, top, tilt) in enumerate(stack_defs):
    stacks.append(stack_mesh(f"CR2_SeaStack_{k:02d}", x, y, R, top, nth=int(13 + k % 4), tilt=tilt, seed=SEED + 17 * k))
# reef & talus blocks: near cliff base and around stacks
blocks = []
wl_tree = cKDTree(water_line)
cand = water_line[(water_line[:, 0] > -20)]
for k in range(46):
    p = cand[rng.integers(len(cand))]
    i_ = wl_tree.query(p)[1]
    out = rng.uniform(0.5, 9.0)
    x = p[0] + NX[i_] * out + rng.uniform(-1, 1); y = p[1] + NY[i_] * out + rng.uniform(-1, 1)
    R = rng.uniform(0.35, 1.6) * (1.3 if out < 3 else 1.0)
    top = rng.uniform(-0.6, 1.8) + (0.8 if out < 3 else 0)
    blocks.append(stack_mesh(f"CR2_Reef_{k:02d}", x, y, R, max(top, 0.2), nth=9, tilt=(rng.uniform(-14, 14), rng.uniform(-14, 14)), seed=SEED + 1000 + k))
for (x0, y0, R0, *_r) in stack_defs[:4]:
    for k in range(5):
        a = rng.uniform(0, 2 * math.pi); d = R0 + rng.uniform(1, 5)
        blocks.append(stack_mesh(f"CR2_StackReef_{len(blocks):02d}", x0 + d * math.cos(a), y0 + d * math.sin(a), rng.uniform(0.3, 1.1), rng.uniform(-0.3, 1.2) + 0.4, nth=8, tilt=(rng.uniform(-20, 20), rng.uniform(-20, 20)), seed=SEED + 2000 + len(blocks)))

# ---------------------------------------------------------------- surf foam ribbons (render-only)
def ribbon(name, line, normals, w_in=0.6, w_out=7.0, n_across=10, closed=False):
    V, F, W = [], [], []
    m = len(line)
    for i in range(m):
        for k in range(n_across + 1):
            t = k / n_across
            o = -w_in + t * (w_in + w_out)
            V.append((line[i][0] + normals[i][0] * o, line[i][1] + normals[i][1] * o, 0.035 + 0.02 * (1 - t)))
            W.append(t)
    rng_m = m if closed else m - 1
    for i in range(rng_m):
        i2 = (i + 1) % m
        for k in range(n_across):
            a = i * (n_across + 1) + k; b = i2 * (n_across + 1) + k
            F.append((a, b, b + 1, a + 1))
    ob = mesh_obj(name, V, F, C_SCENIC)
    at = ob.data.attributes.new("foam_w", 'FLOAT', 'POINT'); at.data.foreach_set("value", W)
    return ob
sel = water_line[:, 0] > -45
idxs = np.where(sel)[0][::2]
foam_objs = [ribbon("CR2_Surf_Cliff", water_line[idxs], np.stack([NX[idxs], NY[idxs]], -1))]
for ob in stacks + blocks:
    vs = np.array([v.co[:] for v in ob.data.vertices])
    near0 = vs[np.abs(vs[:, 2]) < 0.6]
    if len(near0) < 3:
        continue
    c = near0[:, :2].mean(0)
    ang = np.arctan2(near0[:, 1] - c[1], near0[:, 0] - c[0])
    rad = np.hypot(near0[:, 0] - c[0], near0[:, 1] - c[1])
    th_ = np.linspace(-math.pi, math.pi, 28, endpoint=False)
    rr = np.array([rad[np.abs(np.angle(np.exp(1j * (ang - t)))) < 0.5].max() if np.any(np.abs(np.angle(np.exp(1j * (ang - t)))) < 0.5) else rad.mean() for t in th_])
    line = np.stack([c[0] + rr * np.cos(th_), c[1] + rr * np.sin(th_)], -1)
    nrm = np.stack([np.cos(th_), np.sin(th_)], -1)
    foam_objs.append(ribbon(f"CR2_Surf_{ob.name[4:]}", line, nrm, 0.3, min(4.5, 1.5 + rr.mean() * 1.2), 6, closed=True))

# ---------------------------------------------------------------- sea, far ridges, context proxy meadow
def grid(name, x0, x1, y0, y1, nx, ny, hfun, coll):
    xs = np.linspace(x0, x1, nx); ys = np.linspace(y0, y1, ny)
    V = [(x, y, hfun(x, y)) for x in xs for y in ys]
    F = [(i * ny + j, (i + 1) * ny + j, (i + 1) * ny + j + 1, i * ny + j + 1) for i in range(nx - 1) for j in range(ny - 1)]
    return mesh_obj(name, V, F, coll)
sea = grid("CR2_Sea", -3000, 6000, -4000, 6000, 40, 40, lambda x, y: 0.0, C_SCENIC)
def ridge_layer(name, dist, width, base, amp, seedk, nx=520):
    xs = np.linspace(-width / 2, width / 2, nx)
    hs = []
    for x in xs:
        w = 0.35 * fbm((x / 1800.0, seedk, 0.0), 2)
        r = 0.0; a = 1.0; f = 1.0
        for _ in range(5):
            n_ = 1 - abs(noise.noise(Vector(((x / 2600.0 + w) * f, seedk * 3.1, 0.0))))
            r += a * n_ * n_; a *= 0.48; f *= 2.05
        hs.append(base + amp * r)
    hs = np.array(hs)
    k = np.ones(9) / 9; hs = np.convolve(np.pad(hs, 4, mode="edge"), k, mode="valid")  # erosion-like smoothing of peaks
    V, F = [], []
    for i, (x, h) in enumerate(zip(xs, hs)):
        V += [(x, 0.0, -5.0), (x, 0.0, h), (x, -h * 1.4, -5.0)]
    for i in range(nx - 1):
        a = 3 * i; b = 3 * (i + 1)
        F += [(a, b, b + 1, a + 1), (a + 1, b + 1, b + 2, a + 2)]
    ob = mesh_obj(name, V, F, C_SCENIC)
    return ob, dist
ridges = []
for k, (dist, width, base, amp) in enumerate([(2600, 9000, 20, 210), (4300, 14000, 40, 380), (6200, 18000, 60, 560)]):
    ob, d = ridge_layer(f"CR2_FarRidge_{k}", dist, width, base, amp, 1.7 + k)
    ridges.append((ob, dist, k))
meadow = grid("PROXY_Meadow_NOT_AR1", -170, 20, -165, -42, 150, 100,
              lambda x, y: max(-4.0, 28.5 - 0.20 * max(0, x + 80) - 0.07 * (y + 100) - 0.004 * (x + 80) ** 2 * (x > -80) + 0.6 * fbm((x / 25, y / 25, 1.0), 2)), C_PROXY)

# ---------------------------------------------------------------- materials
def mat(name):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    return m, nt, out
def N(nt, t, **kw):
    n = nt.nodes.new(t)
    for k, v in kw.items():
        setattr(n, k, v)
    return n
def ramp(nt, stops):
    r = nt.nodes.new("ShaderNodeValToRGB"); el = r.color_ramp.elements
    el[0].position, el[0].color = stops[0][0], stops[0][1]
    el[1].position, el[1].color = stops[-1][0], stops[-1][1]
    for p, c in stops[1:-1]:
        e = el.new(p); e.color = c
    return r
def mix_rgb(nt, a, b, fac, blend='MIX'):
    m = nt.nodes.new("ShaderNodeMix"); m.data_type = 'RGBA'; m.blend_type = blend
    L_ = nt.links
    L_.new(fac, m.inputs[0]); L_.new(a, m.inputs[6]) if not isinstance(a, tuple) else None
    if isinstance(a, tuple): m.inputs[6].default_value = a
    if isinstance(b, tuple): m.inputs[7].default_value = b
    else: L_.new(b, m.inputs[7])
    return m.outputs[2]
def math_node(nt, op, a, b=None, clamp=False):
    m = nt.nodes.new("ShaderNodeMath"); m.operation = op; m.use_clamp = clamp
    for k, x in enumerate((a, b)):
        if x is None: continue
        if isinstance(x, (int, float)): m.inputs[k].default_value = x
        else: nt.links.new(x, m.inputs[k])
    return m.outputs[0]

def rock_material(name, moss=0.6):
    m, nt, out = mat(name); Lk = nt.links
    bsdf = N(nt, "ShaderNodeBsdfPrincipled")
    tc = N(nt, "ShaderNodeTexCoord"); sep = N(nt, "ShaderNodeSeparateXYZ")
    Lk.new(tc.outputs["Object"], sep.inputs[0])
    # stratum coordinate q = z - DIP*x, perturbed
    nz = N(nt, "ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 0.08; nz.inputs["Detail"].default_value = 3
    Lk.new(tc.outputs["Object"], nz.inputs["Vector"])
    q = math_node(nt, 'SUBTRACT', sep.outputs[2], math_node(nt, 'MULTIPLY', sep.outputs[0], DIP))
    q = math_node(nt, 'ADD', q, math_node(nt, 'MULTIPLY', nz.outputs["Fac"], 1.6))
    band = math_node(nt, 'FRACT', math_node(nt, 'MULTIPLY', q, 0.37))
    strat = ramp(nt, [(0.0, (0.15, 0.145, 0.135, 1)), (0.22, (0.25, 0.235, 0.21, 1)), (0.45, (0.19, 0.185, 0.175, 1)),
                      (0.63, (0.29, 0.27, 0.24, 1)), (0.8, (0.17, 0.17, 0.165, 1)), (1.0, (0.15, 0.145, 0.135, 1))])
    Lk.new(band, strat.inputs[0])
    # lichen / iron stains
    vor = N(nt, "ShaderNodeTexVoronoi"); vor.inputs["Scale"].default_value = 0.55
    Lk.new(tc.outputs["Object"], vor.inputs["Vector"])
    smap = N(nt, "ShaderNodeMapping"); smap.inputs["Scale"].default_value = (1.0, 1.0, 0.18)  # vertical runoff streaks
    Lk.new(tc.outputs["Object"], smap.inputs[0])
    stain_n = N(nt, "ShaderNodeTexNoise"); stain_n.inputs["Scale"].default_value = 0.7; stain_n.inputs["Detail"].default_value = 6
    Lk.new(smap.outputs[0], stain_n.inputs["Vector"])
    stain = ramp_val(nt, stain_n.outputs["Fac"], 0.5, 0.72)
    col = mix_rgb(nt, strat.outputs[0], (0.36, 0.31, 0.22, 1), math_node(nt, 'MULTIPLY', stain, 0.5))
    streak = ramp_val(nt, stain_n.outputs["Fac"], 0.42, 0.25)
    col = mix_rgb(nt, col, (0.07, 0.07, 0.07, 1), math_node(nt, 'MULTIPLY', streak, 0.45))
    lnz = N(nt, "ShaderNodeTexNoise"); lnz.inputs["Scale"].default_value = 3.0; lnz.inputs["Detail"].default_value = 10; lnz.inputs["Roughness"].default_value = 0.7
    Lk.new(tc.outputs["Object"], lnz.inputs["Vector"])
    lich = ramp_val(nt, lnz.outputs["Fac"], 0.56, 0.66)
    col = mix_rgb(nt, col, (0.50, 0.49, 0.42, 1), math_node(nt, 'MULTIPLY', lich, 0.3))
    # cavity dirt / edge wear from pointiness
    geo = N(nt, "ShaderNodeNewGeometry")
    pr = ramp(nt, [(0.42, (0.35, 0.35, 0.35, 1)), (0.5, (1, 1, 1, 1)), (0.6, (1.25, 1.22, 1.15, 1))])
    Lk.new(geo.outputs["Pointiness"], pr.inputs[0])
    col = mix_rgb(nt, col, pr.outputs[0], (1.0,), 'MULTIPLY') if False else col
    mm = N(nt, "ShaderNodeMix"); mm.data_type = 'RGBA'; mm.blend_type = 'MULTIPLY'; mm.inputs[0].default_value = 0.85
    Lk.new(col.node.outputs[2] if hasattr(col, 'node') else col, mm.inputs[6]); Lk.new(pr.outputs[0], mm.inputs[7])
    col = mm.outputs[2]
    # moss/grass on up-facing ledges
    sepn = N(nt, "ShaderNodeSeparateXYZ"); Lk.new(geo.outputs["Normal"], sepn.inputs[0])
    mn = N(nt, "ShaderNodeTexNoise"); mn.inputs["Scale"].default_value = 1.7; mn.inputs["Detail"].default_value = 5
    Lk.new(tc.outputs["Object"], mn.inputs["Vector"])
    up = math_node(nt, 'ADD', sepn.outputs[2], math_node(nt, 'MULTIPLY', mn.outputs["Fac"], 0.5))
    mossf = math_node(nt, 'MULTIPLY', ramp_val(nt, up, 0.78, 0.98), moss)
    # suppress moss in splash zone
    mossf = math_node(nt, 'MULTIPLY', mossf, ramp_val(nt, sep.outputs[2], 1.8, 3.5))
    mosscol = ramp(nt, [(0.0, (0.16, 0.20, 0.06, 1)), (0.5, (0.33, 0.37, 0.10, 1)), (1.0, (0.50, 0.47, 0.18, 1))])
    Lk.new(mn.outputs["Fac"], mosscol.inputs[0])
    col = mix_rgb(nt, col, mosscol.outputs[0], mossf)
    # wet / splash band
    wet = math_node(nt, 'SUBTRACT', 1.0, ramp_val(nt, sep.outputs[2], 0.2, 2.2))
    col2 = mix_rgb(nt, col, (0.08, 0.08, 0.08, 1), math_node(nt, 'MULTIPLY', wet, 0.55), 'MULTIPLY')
    col2 = mix_rgb(nt, col, (0.10, 0.10, 0.095, 1), math_node(nt, 'MULTIPLY', wet, 0.6))
    # algae line
    alg = math_node(nt, 'MULTIPLY', ramp_val(nt, sep.outputs[2], -0.4, 0.2), math_node(nt, 'SUBTRACT', 1.0, ramp_val(nt, sep.outputs[2], 0.4, 0.9)))
    col2 = mix_rgb(nt, col2, (0.05, 0.07, 0.04, 1), math_node(nt, 'MULTIPLY', alg, 0.7))
    cw = N(nt, "ShaderNodeAttribute"); cw.attribute_name = "crest_w"
    turf_on = math_node(nt, 'MULTIPLY', cw.outputs["Fac"], ramp_val(nt, math_node(nt, 'ADD', sepn.outputs[2], math_node(nt, 'MULTIPLY', mn.outputs["Fac"], 0.6)), 0.55, 0.8))
    col2 = mix_rgb(nt, col2, mosscol.outputs[0], turf_on)
    Lk.new(col2, bsdf.inputs["Base Color"])
    rough = math_node(nt, 'SUBTRACT', 0.88, math_node(nt, 'MULTIPLY', wet, 0.5))
    Lk.new(rough, bsdf.inputs["Roughness"])
    # bump: bedding-aligned + cracks + grain
    bump = N(nt, "ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.7; bump.inputs["Distance"].default_value = 0.08
    fmap = N(nt, "ShaderNodeMapping"); fmap.inputs["Scale"].default_value = (2.2, 2.2, 0.35)
    Lk.new(tc.outputs["Object"], fmap.inputs[0])
    vc = N(nt, "ShaderNodeTexNoise"); vc.inputs["Scale"].default_value = 0.9; vc.inputs["Detail"].default_value = 4
    Lk.new(fmap.outputs[0], vc.inputs["Vector"])
    grain = N(nt, "ShaderNodeTexNoise"); grain.inputs["Scale"].default_value = 9.0; grain.inputs["Detail"].default_value = 8
    Lk.new(tc.outputs["Object"], grain.inputs["Vector"])
    crack = ramp_val(nt, math_node(nt, 'ABSOLUTE', math_node(nt, 'SUBTRACT', vc.outputs["Fac"], 0.5)), 0.0, 0.025)
    h = math_node(nt, 'ADD', math_node(nt, 'MULTIPLY', crack, 0.5), math_node(nt, 'MULTIPLY', grain.outputs["Fac"], 0.35))
    bed = math_node(nt, 'FRACT', math_node(nt, 'MULTIPLY', q, 2.6))
    h = math_node(nt, 'ADD', h, math_node(nt, 'MULTIPLY', ramp_val(nt, bed, 0.82, 0.9), -0.35))
    h = math_node(nt, 'ADD', h, math_node(nt, 'MULTIPLY', bed, 0.18))
    Lk.new(h, bump.inputs["Height"])
    Lk.new(bump.outputs[0], bsdf.inputs["Normal"])
    Lk.new(bsdf.outputs[0], out.inputs[0])
    return m
def ramp_val(nt, x, e0, e1):
    mr = nt.nodes.new("ShaderNodeMapRange"); mr.interpolation_type = 'SMOOTHSTEP'
    mr.inputs[1].default_value = e0; mr.inputs[2].default_value = e1
    nt.links.new(x, mr.inputs[0]); return mr.outputs[0]

def turf_material():
    m, nt, out = mat("CR2_Turf"); Lk = nt.links
    b = N(nt, "ShaderNodeBsdfPrincipled"); tc = N(nt, "ShaderNodeTexCoord")
    n1 = N(nt, "ShaderNodeTexNoise"); n1.inputs["Scale"].default_value = 0.12; n1.inputs["Detail"].default_value = 5
    n2 = N(nt, "ShaderNodeTexNoise"); n2.inputs["Scale"].default_value = 2.5; n2.inputs["Detail"].default_value = 8
    Lk.new(tc.outputs["Object"], n1.inputs["Vector"]); Lk.new(tc.outputs["Object"], n2.inputs["Vector"])
    r = ramp(nt, [(0.3, (0.13, 0.20, 0.04, 1)), (0.5, (0.27, 0.33, 0.07, 1)), (0.65, (0.42, 0.40, 0.11, 1)), (0.8, (0.36, 0.30, 0.12, 1))])
    Lk.new(math_node(nt, 'ADD', math_node(nt, 'MULTIPLY', n1.outputs["Fac"], 0.7), math_node(nt, 'MULTIPLY', n2.outputs["Fac"], 0.3)), r.inputs[0])
    geo = N(nt, "ShaderNodeNewGeometry"); sp = N(nt, "ShaderNodeSeparateXYZ"); Lk.new(geo.outputs["Normal"], sp.inputs[0])
    soil = math_node(nt, 'SUBTRACT', 1.0, ramp_val(nt, sp.outputs[2], 0.15, 0.55))  # lip underside shows soil/roots
    col = mix_rgb(nt, r.outputs[0], (0.14, 0.10, 0.06, 1), soil)
    Lk.new(col, b.inputs["Base Color"]); b.inputs["Roughness"].default_value = 0.9
    sh = N(nt, "ShaderNodeBump"); sh.inputs["Strength"].default_value = 0.4; Lk.new(n2.outputs["Fac"], sh.inputs["Height"]); Lk.new(sh.outputs[0], b.inputs["Normal"])
    Lk.new(b.outputs[0], out.inputs[0]); return m
def blade_material():
    m, nt, out = mat("CR2_GrassBlade"); Lk = nt.links
    b = N(nt, "ShaderNodeBsdfPrincipled"); tc = N(nt, "ShaderNodeTexCoord")
    oi = N(nt, "ShaderNodeObjectInfo")
    r = ramp(nt, [(0.0, (0.18, 0.26, 0.05, 1)), (0.45, (0.38, 0.42, 0.09, 1)), (0.8, (0.58, 0.52, 0.17, 1)), (1.0, (0.50, 0.40, 0.18, 1))])
    Lk.new(oi.outputs["Random"], r.inputs[0])
    sep = N(nt, "ShaderNodeSeparateXYZ"); Lk.new(tc.outputs["Generated"], sep.inputs[0])
    col = mix_rgb(nt, r.outputs[0], (0.08, 0.10, 0.03, 1), math_node(nt, 'SUBTRACT', 1.0, ramp_val(nt, sep.outputs[2], 0.0, 0.7)))
    Lk.new(col, b.inputs["Base Color"]); b.inputs["Roughness"].default_value = 0.65
    try:
        b.inputs["Subsurface Weight"].default_value = 0.15
    except KeyError:
        pass
    Lk.new(b.outputs[0], out.inputs[0]); return m
def foam_material():
    m, nt, out = mat("CR2_Surf"); Lk = nt.links
    at = N(nt, "ShaderNodeAttribute"); at.attribute_name = "foam_w"
    tc = N(nt, "ShaderNodeTexCoord")
    n1 = N(nt, "ShaderNodeTexNoise"); n1.inputs["Scale"].default_value = 0.6; n1.inputs["Detail"].default_value = 10; n1.inputs["Roughness"].default_value = 0.65
    Lk.new(tc.outputs["Object"], n1.inputs["Vector"])
    vor = N(nt, "ShaderNodeTexVoronoi"); vor.feature = 'DISTANCE_TO_EDGE'; vor.inputs["Scale"].default_value = 0.9
    Lk.new(tc.outputs["Object"], vor.inputs["Vector"])
    # dense white at rock, streaky lace further out
    core = math_node(nt, 'SUBTRACT', 1.0, ramp_val(nt, at.outputs["Fac"], 0.05, 0.4))
    lace = math_node(nt, 'MULTIPLY', math_node(nt, 'SUBTRACT', 1.0, ramp_val(nt, vor.outputs["Distance"], 0.0, 0.08)), math_node(nt, 'SUBTRACT', 1.0, ramp_val(nt, at.outputs["Fac"], 0.25, 1.0)))
    f = math_node(nt, 'MAXIMUM', core, math_node(nt, 'MULTIPLY', lace, 0.9))
    f = math_node(nt, 'MULTIPLY', f, ramp_val(nt, n1.outputs["Fac"], 0.18, 0.42))
    tr = N(nt, "ShaderNodeBsdfTransparent")
    b = N(nt, "ShaderNodeBsdfPrincipled"); b.inputs["Base Color"].default_value = (0.92, 0.93, 0.92, 1); b.inputs["Roughness"].default_value = 0.55
    mx = N(nt, "ShaderNodeMixShader"); Lk.new(f, mx.inputs[0]); Lk.new(tr.outputs[0], mx.inputs[1]); Lk.new(b.outputs[0], mx.inputs[2])
    Lk.new(mx.outputs[0], out.inputs[0])
    m.blend_method = 'HASHED' if hasattr(m, "blend_method") else None
    return m
def sea_material():
    m, nt, out = mat("CR2_Sea"); Lk = nt.links
    b = N(nt, "ShaderNodeBsdfPrincipled"); b.inputs["Base Color"].default_value = (0.012, 0.035, 0.065, 1)
    b.inputs["Roughness"].default_value = 0.07
    tc = N(nt, "ShaderNodeTexCoord"); mp = N(nt, "ShaderNodeMapping"); mp.inputs["Scale"].default_value = (1.0, 3.0, 1.0)
    Lk.new(tc.outputs["Object"], mp.inputs[0])
    w1 = N(nt, "ShaderNodeTexWave"); w1.inputs["Scale"].default_value = 0.035; w1.inputs["Distortion"].default_value = 6; w1.inputs["Detail"].default_value = 6
    n1 = N(nt, "ShaderNodeTexNoise"); n1.inputs["Scale"].default_value = 0.3; n1.inputs["Detail"].default_value = 8
    Lk.new(mp.outputs[0], w1.inputs["Vector"]); Lk.new(tc.outputs["Object"], n1.inputs["Vector"])
    bp = N(nt, "ShaderNodeBump"); bp.inputs["Strength"].default_value = 0.25; bp.inputs["Distance"].default_value = 0.4
    Lk.new(math_node(nt, 'ADD', math_node(nt, 'MULTIPLY', w1.outputs["Fac"], 0.6), math_node(nt, 'MULTIPLY', n1.outputs["Fac"], 0.4)), bp.inputs["Height"])
    Lk.new(bp.outputs[0], b.inputs["Normal"]); Lk.new(b.outputs[0], out.inputs[0]); return m
def ridge_material(k, haze):
    m, nt, out = mat(f"CR2_FarRidge_{k}"); Lk = nt.links
    b = N(nt, "ShaderNodeBsdfPrincipled"); tc = N(nt, "ShaderNodeTexCoord"); sp = N(nt, "ShaderNodeSeparateXYZ")
    Lk.new(tc.outputs["Object"], sp.inputs[0])
    land = (0.10, 0.14, 0.09, 1)
    f = 0.45 + 0.17 * k
    col = mix_rgb(nt, land, haze, (f,) and math_node(nt, 'ADD', f, math_node(nt, 'MULTIPLY', ramp_val(nt, sp.outputs[2], 0, 300), -0.15)))
    Lk.new(col, b.inputs["Base Color"]); b.inputs["Roughness"].default_value = 1.0
    try:
        Lk.new(col, b.inputs["Emission Color"]); b.inputs["Emission Strength"].default_value = 0.35 * f
    except KeyError:
        pass
    Lk.new(b.outputs[0], out.inputs[0]); return m

M_ROCK = rock_material("CR2_Rock_Bedded", 0.7)
M_STACK = rock_material("CR2_Rock_Stack", 0.35)
M_TURF = turf_material(); M_BLADE = blade_material(); M_FOAM = foam_material(); M_SEA = sea_material()
cliff.data.materials.append(M_ROCK); cap.data.materials.append(M_TURF); meadow.data.materials.append(M_TURF)
for ob in stacks + blocks: ob.data.materials.append(M_STACK)
for ob in foam_objs: ob.data.materials.append(M_FOAM)
sea.data.materials.append(M_SEA)
for ob, d, k in ridges:
    ob.data.materials.append(ridge_material(k, (0.55, 0.42, 0.50, 1)))

# ---------------------------------------------------------------- grass instancing (Geometry Nodes, editable)
def make_blade_clump():
    V, F = [], []
    r = np.random.default_rng(7)
    for b in range(7):
        a = r.uniform(0, 2 * math.pi); h = r.uniform(0.22, 0.48); lean = r.uniform(0.05, 0.22); w = r.uniform(0.012, 0.022)
        bx, by = 0.05 * math.cos(a), 0.05 * math.sin(a)
        dx, dy = math.cos(a), math.sin(a); px, py = -dy, dx
        base = len(V)
        V += [(bx - px * w, by - py * w, 0), (bx + px * w, by + py * w, 0),
              (bx + dx * lean * 0.5 - px * w * 0.6, by + dy * lean * 0.5 - py * w * 0.6, h * 0.55),
              (bx + dx * lean * 0.5 + px * w * 0.6, by + dy * lean * 0.5 + py * w * 0.6, h * 0.55),
              (bx + dx * lean, by + dy * lean, h)]
        F += [(base, base + 1, base + 3, base + 2), (base + 2, base + 3, base + 4)]
    ob = mesh_obj("CR2_GrassClump_src", V, F, C_PROXY)
    ob.data.materials.append(M_BLADE); ob.hide_render = True; ob.hide_viewport = True
    return ob
clump = make_blade_clump()
def add_scatter(target, density, name):
    ng = bpy.data.node_groups.new(name, 'GeometryNodeTree')
    ng.interface.new_socket("Geometry", in_out='INPUT', socket_type='NodeSocketGeometry')
    ng.interface.new_socket("Geometry", in_out='OUTPUT', socket_type='NodeSocketGeometry')
    n = ng.nodes; Lk = ng.links
    gi = n.new("NodeGroupInput"); go = n.new("NodeGroupOutput")
    dist = n.new("GeometryNodeDistributePointsOnFaces"); dist.inputs["Density"].default_value = density
    dist.inputs["Seed"].default_value = 11
    nrm = n.new("GeometryNodeInputNormal"); sep = n.new("ShaderNodeSeparateXYZ"); cmp_ = n.new("FunctionNodeCompare")
    cmp_.data_type = 'FLOAT'; cmp_.operation = 'GREATER_THAN'; cmp_.inputs[1].default_value = 0.55
    Lk.new(nrm.outputs[0], sep.inputs[0]); Lk.new(sep.outputs[2], cmp_.inputs[0])
    Lk.new(gi.outputs[0], dist.inputs["Mesh"]); Lk.new(cmp_.outputs[0], dist.inputs["Selection"])
    oi = n.new("GeometryNodeObjectInfo"); oi.inputs[0].default_value = clump
    inst = n.new("GeometryNodeInstanceOnPoints")
    rv = n.new("FunctionNodeRandomValue"); rv.data_type = 'FLOAT_VECTOR'
    rv.inputs["Min"].default_value = (0.7, 0.7, 0.6); rv.inputs["Max"].default_value = (1.4, 1.4, 1.5)
    rr = n.new("FunctionNodeRandomValue"); rr.data_type = 'FLOAT_VECTOR'
    rr.inputs["Min"].default_value = (-0.15, -0.15, 0); rr.inputs["Max"].default_value = (0.15, 0.15, 6.28)
    rr.inputs["Seed"].default_value = 3
    Lk.new(dist.outputs["Points"], inst.inputs["Points"]); Lk.new(oi.outputs["Geometry"], inst.inputs["Instance"])
    Lk.new(rv.outputs[0], inst.inputs["Scale"]); Lk.new(rr.outputs[0], inst.inputs["Rotation"])
    j = n.new("GeometryNodeJoinGeometry"); Lk.new(gi.outputs[0], j.inputs[0]); Lk.new(inst.outputs[0], j.inputs[0])
    Lk.new(j.outputs[0], go.inputs[0])
    md = target.modifiers.new(name, 'NODES'); md.node_group = ng
add_scatter(cap, 9.0, "CR2_TurfGrass")
add_scatter(meadow, 5.0, "PROXY_MeadowGrass")

# ---------------------------------------------------------------- world / sun
world = bpy.data.worlds.new("CR2_World"); scn.world = world; world.use_nodes = True
wn = world.node_tree; wn.nodes.clear()
sky = wn.nodes.new("ShaderNodeTexSky")
sky_types = [e.identifier for e in sky.bl_rna.properties["sky_type"].enum_items]
for cand_t in ("MULTIPLE_SCATTERING", "NISHITA", "SINGLE_SCATTERING", "HOSEK_WILKIE"):
    if cand_t in sky_types:
        sky.sky_type = cand_t; break
SUN_ELEV = math.radians(2.4)
# event camera
CAM_EV = Vector((-74.0, -104.0, 31.5)); TGT_EV = Vector((22.0, 2.0, 19.0))
yaw = math.atan2(TGT_EV.y - CAM_EV.y, TGT_EV.x - CAM_EV.x)
SUN_AZ = yaw - math.radians(25.0)  # sun to the right of the event view (CG u~0.835)
sun_dir = Vector((math.cos(SUN_AZ) * math.cos(SUN_ELEV), math.sin(SUN_AZ) * math.cos(SUN_ELEV), math.sin(SUN_ELEV)))
for attr, val in (("sun_elevation", SUN_ELEV), ("sun_rotation", (math.pi / 2 - SUN_AZ) % (2 * math.pi)), ("altitude", 30.0),
                  ("air_density", 1.0), ("aerosol_density", 1.2), ("ozone_density", 1.0), ("sun_intensity", 1.0), ("sun_size", math.radians(1.2))):
    if hasattr(sky, attr):
        try: setattr(sky, attr, val)
        except Exception: pass
bg = wn.nodes.new("ShaderNodeBackground"); bg.inputs[1].default_value = 0.3
wo = wn.nodes.new("ShaderNodeOutputWorld")
wn.links.new(sky.outputs[0], bg.inputs[0]); wn.links.new(bg.outputs[0], wo.inputs[0])
sun_d = bpy.data.lights.new("CR2_Sun", 'SUN'); sun_d.energy = 13.0; sun_d.angle = math.radians(0.6)
sun_d.color = (1.0, 0.55, 0.28)
sun = link(bpy.data.objects.new("CR2_Sun", sun_d))
sun.rotation_euler = (-sun_dir).to_track_quat('-Z', 'Y').to_euler()
# anti-solar sunset sky glow (pink/warm) from the SW, travelling down toward NE; cool zenith fill
fill_d = bpy.data.lights.new("CR2_AntiSolarGlow", 'SUN'); fill_d.energy = 1.6; fill_d.color = (1.0, 0.62, 0.62); fill_d.angle = math.radians(35)
fill = link(bpy.data.objects.new("CR2_AntiSolarGlow", fill_d))
fill.rotation_euler = Vector((-sun_dir.x, -sun_dir.y, -0.55)).normalized().to_track_quat('-Z', 'Y').to_euler()
zen_d = bpy.data.lights.new("CR2_ZenithFill", 'SUN'); zen_d.energy = 0.5; zen_d.color = (0.55, 0.62, 1.0); zen_d.angle = math.radians(60)
zen = link(bpy.data.objects.new("CR2_ZenithFill", zen_d))
zen.rotation_euler = Vector((0.1, 0.2, -1)).normalized().to_track_quat('-Z', 'Y').to_euler()
for ob, dist, k in ridges:  # place ridge layers behind the headland, perpendicular to the event view
    fwd = Vector((math.cos(yaw), math.sin(yaw), 0))
    side_a = yaw - math.radians(55)
    c = CAM_EV + fwd * dist
    c = Vector((c.x - 900 + 500 * k, c.y + 400, 0))
    ob.location = c
    ob.rotation_euler = (0, 0, yaw - math.pi / 2 - math.radians(10))

# ---------------------------------------------------------------- cameras
def cam(name, loc, tgt, lens=26.0, pitch_bias=0.0):
    cd = bpy.data.cameras.new(name); cd.lens = lens; cd.sensor_width = 36; cd.clip_start = 0.1; cd.clip_end = 20000
    co = link(bpy.data.objects.new(name, cd)); co.location = loc
    d = (Vector(tgt) - Vector(loc)).normalized()
    eul = d.to_track_quat('-Z', 'Y').to_euler()
    eul.x += math.radians(pitch_bias)
    co.rotation_euler = eul
    return co
cams = {
    "event": cam("CAM_event_CGframe", CAM_EV, (TGT_EV.x, TGT_EV.y, CAM_EV.z), 24.0, -2.2),
    "player": cam("CAM_player_eye", (-48.0, -78.0, 0.0), (30.0, -6.0, 12.0), 30.0),
    "side": cam("CAM_side_face", (8.0, -118.0, 9.0), (8.0, -10.0, 12.0), 35.0),
    "overview": cam("CAM_overview", (-60.0, -170.0, 120.0), (15.0, 5.0, 5.0), 30.0),
    "low": cam("CAM_low_nose", (92.0, -40.0, 2.2), (55.0, 3.0, 12.0), 24.0),
    "close": cam("CAM_close_face", (4.0, -40.0, 12.0), (4.0, -10.0, 11.0), 35.0),
}
# player eye: 1.65 m above proxy meadow
pl = cams["player"]; mx_, my_ = pl.location.x, pl.location.y
ground = max(-4.0, 28.5 - 0.20 * max(0, mx_ + 80) - 0.07 * (my_ + 100) - 0.004 * (mx_ + 80) ** 2 * (mx_ > -80) + 0.6 * fbm((mx_ / 25, my_ / 25, 1.0), 2))
pl.location.z = ground + 1.65
d = (Vector((30.0, -6.0, 12.0)) - pl.location).normalized(); pl.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()

# ---------------------------------------------------------------- QA measurements (geometry)
def tri_count(ob):
    dg = bpy.context.evaluated_depsgraph_get(); ev = ob.evaluated_get(dg); me = ev.to_mesh()
    me.calc_loop_triangles(); n = len(me.loop_triangles); ev.to_mesh_clear(); return n
def face_metrics():
    me = cliff.data
    nrm = np.zeros(len(me.polygons) * 3); me.polygons.foreach_get("normal", nrm); nrm = nrm.reshape(-1, 3)
    area = np.zeros(len(me.polygons)); me.polygons.foreach_get("area", area)
    over = area[nrm[:, 2] < -0.2].sum() / area.sum()
    over_strong = float(area[nrm[:, 2] < -0.5].sum() / area.sum())
    shelf = area[nrm[:, 2] > 0.6].sum() / area.sum()
    # horizontal profiles at fixed heights: regularity via autocorrelation of D along s
    res = {}
    for zt in (4.0, 10.0, 16.0):
        j = np.argmin(np.abs(ZZ - zt), axis=1)
        prof = D[np.arange(ns), j]
        prof = prof - np.convolve(prof, np.ones(81) / 81, mode="same")
        prof = prof[100:-100]
        ac = np.correlate(prof, prof, mode="full")[len(prof) - 1:]; ac /= ac[0]
        lag = np.arange(len(ac)) * DS
        z0 = np.argmax(ac < 0.0); win = (np.arange(len(ac)) > z0) & (lag < 40.0)
        res[f"z{int(zt)}_max_autocorr_2_40m"] = float(ac[win].max())
        res[f"z{int(zt)}_lag_of_max_m"] = float(lag[win][np.argmax(ac[win])])
    # regular-banding reference: sinusoid with 3.5 m period -> autocorr ~1
    ref = np.sin(2 * math.pi * np.arange(2000) * DS / 3.5)
    ac = np.correlate(ref, ref, 'full')[1999:]; ac /= ac[0]; lag = np.arange(len(ac)) * DS
    z0 = np.argmax(ac < 0.0); res["reference_regular_band_autocorr"] = float(ac[(np.arange(len(ac)) > z0) & (lag < 40)].max())
    spac = np.diff([b["c"] for b in butt])
    # ledges: count strata boundaries with |offset step| > 0.3 m crossing the face
    steps = np.abs(np.diff(hard)) * 0.55
    vis = (bounds[1:-1] > -3) & (bounds[1:-1] < 30)
    return dict(overhang_area_frac=float(over), overhang_strong_frac=over_strong, shelf_area_frac=float(shelf),
                buttress_count=len(butt), buttress_spacing_cv=float(np.std(spac) / np.mean(spac)),
                joint_count=len(joints), ledges_gt_0p3m=int((steps[vis[:len(steps)]] > 0.3).sum()),
                face_D_range_m=[float(D.min()), float(D.max())], **res)
metrics = dict(face=face_metrics(), crest_height_m=[float(T.min()), float(T.max())], face_length_m=float(L))
metrics["tris"] = {ob.name: tri_count(ob) for ob in [cliff, cap] + stacks[:3]}
metrics["stack_count"] = len(stacks); metrics["reef_block_count"] = len(blocks); metrics["surf_ribbons"] = len(foam_objs)
metrics["sky_type"] = sky.sky_type
# deterministic geometry digest
hgeo = hashlib.sha256()
for ob in [cliff, cap] + stacks + blocks:
    co = np.zeros(len(ob.data.vertices) * 3, dtype=np.float64); ob.data.vertices.foreach_get("co", co)
    hgeo.update(np.round(co, 4).astype(np.float32).tobytes())
metrics["geometry_digest"] = hgeo.hexdigest()

# ---------------------------------------------------------------- render setup
scn.render.engine = 'CYCLES'
scn.cycles.device = 'CPU'; scn.cycles.samples = A.samples; scn.cycles.use_adaptive_sampling = True
scn.cycles.max_bounces = 4; scn.cycles.transparent_max_bounces = 8
try:
    scn.cycles.use_denoising = True; scn.cycles.denoiser = 'OPENIMAGEDENOISE'
except Exception:
    pass
scn.render.resolution_x, scn.render.resolution_y = A.res
scn.render.image_settings.file_format = 'PNG'
scn.view_settings.view_transform = 'AgX'
try: scn.view_settings.look = 'AgX - Medium High Contrast'
except Exception: pass
scn.view_settings.exposure = 0.5

blend_path = os.path.join(OUT, "TWO-cliff-CR2.blend")
bpy.ops.wm.save_as_mainfile(filepath=blend_path, compress=False)
def sha(p):
    h = hashlib.sha256(); h.update(open(p, "rb").read()); return h.hexdigest()
metrics["native_blend_sha256"] = sha(blend_path)

renders = {}
if not A.no_render:
    for k, co in cams.items():
        if A.only and k not in A.only.split(","): continue
        scn.camera = co
        p = os.path.join(OUT, f"CR2_{k}.png"); scn.render.filepath = p
        bpy.ops.render.render(write_still=True)
        renders[k] = sha(p)
metrics["renders"] = renders
metrics["render"] = dict(engine="CYCLES", samples=A.samples, res=A.res, blender=bpy.app.version_string, build=bpy.app.build_hash.decode())
json.dump(metrics, open(os.path.join(OUT, "CR2_metrics.json"), "w"), indent=1)
print("CR2_DONE", json.dumps(metrics["face"]))
